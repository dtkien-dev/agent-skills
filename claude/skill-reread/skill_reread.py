#!/usr/bin/env python3
"""UserPromptSubmit hook: after a compaction, remind the agent to re-read the
skills that were active before it, since compaction may drop their SKILL.md text.
Reminds once per compaction boundary."""
import json
import os
import re
import sys

STATE_DIR = os.path.expanduser("~/.claude/hooks/skill-reread/state")
COMMAND_RE = re.compile(r"<command-name>/([\w.-]+)</command-name>")
# A complete shell read; grep, sed, and a cat piped into head do not load the skill.
SHELL_READ_RE = re.compile(
    r"(?:^|[;&|(]\s*)(?:cat|type|Get-Content|gc)\s+[^|;&<>\n]*?([\w.-]+)[/\\]SKILL\.md[\"']?(?!\s*\|(?!\|))",
    re.IGNORECASE | re.MULTILINE,
)


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return
    path = payload.get("transcript_path")
    session = payload.get("session_id", "unknown")
    if not path or not os.path.isfile(path):
        return

    records = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                records.append(json.loads(line))
            except Exception:
                continue

    boundary = None
    for i, rec in enumerate(records):
        if rec.get("type") == "system" and rec.get("subtype") == "compact_boundary":
            boundary = i
    if boundary is None:
        return
    boundary_id = records[boundary].get("uuid", str(boundary))

    state_file = os.path.join(STATE_DIR, f"{session}.json")
    try:
        with open(state_file, encoding="utf-8") as fh:
            if json.load(fh).get("boundary") == boundary_id:
                return
    except Exception:
        pass

    skill_roots = [os.path.expanduser("~/.claude/skills")]
    if payload.get("cwd"):
        skill_roots.append(os.path.join(payload["cwd"], ".claude", "skills"))

    def is_skill(name):
        return any(os.path.isfile(os.path.join(r, name, "SKILL.md")) for r in skill_roots)

    def skill_uses(recs):
        names = []
        for rec in recs:
            if rec.get("type") == "user":
                # A user-typed /<skill> command is recorded as text, not a Skill call;
                # built-in commands such as /model are filtered out by is_skill.
                content = (rec.get("message") or {}).get("content")
                if isinstance(content, list):
                    content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
                if isinstance(content, str):
                    names.extend(n for n in COMMAND_RE.findall(content) if is_skill(n))
                continue
            if rec.get("type") != "assistant":
                continue
            for block in (rec.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    inp = block.get("input") or {}
                    if block.get("name") == "Skill" and inp.get("skill"):
                        names.append(inp["skill"])
                    elif block.get("name") == "Read":
                        # Claude Code on Windows hands over backslash paths.
                        fp = inp.get("file_path", "").replace("\\", "/")
                        if fp.endswith("/SKILL.md"):
                            names.append(fp.split("/")[-2])
                    elif block.get("name") in ("Bash", "PowerShell"):
                        names.extend(SHELL_READ_RE.findall(inp.get("command", "")))
        return names

    before = []
    for name in skill_uses(records[:boundary]):
        if name not in before:
            before.append(name)
    # Records kept by the compactor are re-appended after the boundary with their
    # original timestamps; only records newer than the boundary count as reloads.
    cutoff = records[boundary].get("timestamp", "")
    reloaded = set(skill_uses(r for r in records[boundary + 1:] if r.get("timestamp", "") >= cutoff))
    pending = [n for n in before if n not in reloaded]

    os.makedirs(STATE_DIR, exist_ok=True)
    with open(state_file, "w", encoding="utf-8") as fh:
        json.dump({"boundary": boundary_id}, fh)

    if not pending:
        return
    listing = ", ".join(f"/{n}" for n in pending)
    context = (
        "The conversation was compacted and the full text of previously loaded skills "
        f"may have been dropped: {listing}. Before any substantive tool call or answer, "
        "re-read each one's complete SKILL.md (and the references it marks as required "
        "after compaction) from ~/.claude/skills/<name>/, plus the active workflow bundle "
        "if one is in use. Do not rely on memory of their rules."
    )
    print(json.dumps({
        "systemMessage": f"Compaction detected: reminding the agent to re-read {listing}",
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": context,
        },
    }))


if __name__ == "__main__":
    main()
