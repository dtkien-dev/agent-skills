#!/usr/bin/env python3
"""Mode guard hooks for the Claude Code discuss, plan, and execute skills.

Claude Code port of the Kiro mode guard. One script serves four Claude Code
hooks; it dispatches on the ``hook_event_name`` field of the hook event read
from stdin, and keys its state on the event's ``session_id``:

- ``Stop``: reads the last assistant reply from ``transcript_path`` and its
  trailing ``Mode: /<mode> · <tracker> · Next: ...`` line (``$<mode>`` is also
  accepted), and records the active mode for this session.
  ``Mode: /<mode> exited`` clears it. A reply that drops the line while a mode
  is active is flagged as drift.
- ``UserPromptSubmit``: while a mode is active, prints a reminder that Claude
  Code adds to the agent's context, with extra routing for Git/PR/merge wording
  and a stronger warning after drift.
- ``PostToolUse`` (``Write|Edit|MultiEdit|Bash|PowerShell|Read|Skill``): a
  ``Skill`` call for discuss, plan, or execute activates the mode, as does
  typing ``/<mode>``, so the guard does not depend on the agent printing the
  mode line. Notes writes inside a ``discussion/<name>/`` or ``plans/<name>/``
  bundle, so the pre-tool gate knows the turn recorded state; other file
  writes, Git/PR work, test runs, and shell commands that write a bundle
  (bundles are written with file tools) are noted as work the bundle must
  record. Complete reads of the mode's ``SKILL.md`` and the bundle's
  ``index.md`` clear the recovery gate below.
- ``Stop`` also blocks once (``decision: block``) a reply that ends a turn
  whose work was not followed by a bundle write. While the user has handed
  bundle writes to another session (observer), it only reminds, and the
  prompt reminder asks the agent to take the writer role back once that
  session is idle or done.
- ``PreToolUse`` (``Write|Edit|MultiEdit|Bash|PowerShell``): blocks commit,
  push, merge, PR/MR creation or merge, and worktree removal (exit 2) until
  this turn has written the bundle; an execute-mode merge also needs
  ``references/post-merge-cleanup.md`` listed in the bundle's ``index.md``.
  After a ``compact_boundary`` entry appears in ``transcript_path`` while a
  mode is active, it also blocks file writes and mutating shell commands until
  the mode's ``SKILL.md`` and the bundle's ``index.md`` are read in full.
- Phase completion gate: a write that leaves ``phases/P<NN>-*.md`` at
  ``Status: Completed`` while its ``## Tasks`` still hold ``[ ]`` or ``[~]``
  items, or a newly completed phase not followed by a write of the bundle's
  ``index.md``, blocks file writes outside the bundle and mutating shell
  commands (``PreToolUse``) and the end of the reply (``Stop``, once) until
  the bundle agrees. Observer sessions are only reminded. A phase's status is
  read before each write so only a real transition counts; binding a bundle
  scans its phases for one an earlier session left inconsistent; open gates are
  rechecked from disk, so a fix made by another session lifts them. A bundle
  without phase files is gated the same way while its ``index.md`` is at
  ``Status: Implemented`` and ``plan.md`` or ``verification.md`` still holds
  ``[ ]`` or ``[~]`` items.

Any unexpected error exits 0, so a broken guard never breaks a session.

Install with ``install.sh`` (``install.ps1`` on Windows) next to this file, or directly::

    python3 mode_guard.py install [--settings ~/.claude/settings.json]

This copies the script to ``~/.claude/mode-guard/`` and adds its four
hook entries to the settings file without touching its other hooks.
See ``README.md`` in this directory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

GUARD_HOME = Path(os.environ.get("CLAUDE_MODE_GUARD_HOME", str(Path.home() / ".claude" / "mode-guard")))
STATE_DIR = GUARD_HOME / "state"
STATE_MAX_AGE_SECS = 14 * 24 * 3600

MODE_LINE_RE = re.compile(r"^[ \t>*_`]*Mode:\s*[$/](discuss|plan|execute)\b(?P<rest>[^\n]*)$", re.MULTILINE)
MODE_PROMPT_RE = re.compile(r"^\s*/(discuss|plan|execute)\b")
SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")
BUNDLE_RE = re.compile(r"^(?P<root>.*/(?:discussion|plans)/[^/]+)/")

GIT_WORDS_RE = re.compile(
    r"\b(commit|push|pull request|PR|MR|merge|rebase|worktree|branch|mirror|cleanup|dọn|xoá|xóa)\b",
    re.IGNORECASE,
)
GUARDED_OP_RE = re.compile(
    r"\bgit(?:\s+-[Cc]\s+\S+)*\s+(?:commit|push|merge|worktree\s+remove)\b"
    r"|\b(?:gh|glab|gt)\s+(?:pr|mr)\s+(?:create|merge)\b"
    r"|\btea\s+(?:pr|prs|pulls?)\s+(?:create|merge)\b"
    r"|/pulls/\d+/merge\b|/merge_requests/\d+/merge\b"
)
WORK_OP_RE = re.compile(
    r"\bgit(?:\s+-[Cc]\s+\S+)*\s+(?:commit|push|merge|rebase|cherry-pick|tag|worktree\s+(?:add|remove))\b"
    r"|\b(?:gh|glab|gt)\s+(?:pr|mr)\s+(?:create|merge|ready|edit|close|reopen)\b"
    r"|\btea\s+(?:pr|prs|pulls?)\s+(?:create|merge|close)\b"
    r"|/pulls/\d+/merge\b|/merge_requests/\d+/merge\b"
    r"|\b(?:pytest|unittest|vitest|jest|playwright|mvn|gradlew?)\b"
    r"|\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(?:test|e2e|build)\b"
    r"|\b(?:go|cargo)\s+test\b"
)
BASH_BUNDLE_RE = re.compile(r"(?:^|[/\s'\"=])(?:discussion|plans)/[\w.-]+(?=[/\s'\"]|$)")
BASH_WRITE_RE = re.compile(
    r"\bpython3?\b|\bperl\b|\bsed\s+-i|\btee\b|\bmv\b|\bcp\b|(?<![<>&0-9])>(?!&)|write_text|\.write\("
)
OBSERVER_ON_RE = re.compile(
    r"(?:không|ko|đừng|chưa)\s+(?:cần\s+)?(?:ghi|cập nhật|update)\s+(?:vào\s+|trong\s+)?bundle"
    r"|\b(?:do\s+not|don't|dont|stop)\s+(?:writ(?:e|ing)|updat(?:e|ing))\s+(?:to\s+|in\s+)?(?:the\s+)?bundle",
    re.IGNORECASE,
)
OBSERVER_OFF_RE = re.compile(
    r"(?<!không )(?<!đừng )(?:ghi|cập nhật)\s+(?:lại\s+)?(?:\S+\s+){0,3}(?:vào|trong)\s+bundle"
    r"|(?<!not )(?<!n't )\b(?:write|update)\s+(?:to\s+|in\s+)?(?:the\s+)?bundle",
    re.IGNORECASE,
)
SHELL_MUTATION_RE = re.compile(
    r"\b(?:rm|mkdir|touch|Remove-Item|Set-Content|Add-Content|Out-File|New-Item|Move-Item|Copy-Item)\b", re.IGNORECASE
)
FULL_READ_RE = re.compile(
    r"(?:^|[;&|(]\s*)(?:cat|type|Get-Content|gc)\s+(?P<args>[^|;&<>\n]+)", re.IGNORECASE | re.MULTILINE
)
PARTIAL_READ_RE = re.compile(r"^-(?:TotalCount|Tail|Head|First)\b", re.IGNORECASE)
IDLE_NOTICE_RE = re.compile(r"Cross-session idle notice|is idle now", re.IGNORECASE)
MERGE_OP_RE = re.compile(
    r"\bgit(?:\s+-[Cc]\s+\S+)*\s+merge\b"
    r"|\b(?:gh|glab|gt)\s+(?:pr|mr)\s+merge\b"
    r"|\btea\s+(?:pr|prs|pulls?)\s+merge\b"
    r"|/pulls/\d+/merge\b|/merge_requests/\d+/merge\b"
)
PHASE_FILE_RE = re.compile(r"/phases/(?P<id>P\d+)[^/]*\.md$")
PHASE_STATUS_RE = re.compile(r"^Status:[ \t]*(?P<status>\S[^\n]*)$", re.MULTILINE)
TASKS_HEADING_RE = re.compile(r"^##[ \t]+Tasks[ \t]*$", re.MULTILINE)
NEXT_HEADING_RE = re.compile(r"^##[ \t]", re.MULTILINE)
OPEN_TASK_RE = re.compile(r"^[ \t]*(?:[-*+]|\d+\.)[ \t]+\[[ ~]\]", re.MULTILINE)
LINEAR_GATE = "plan"  # phase_gate key of a bundle without phase files
LINEAR_FILES = ("index.md", "plan.md", "verification.md")

ROUTING = {
    "execute": "pass it through `Clarification and Direction Changes` and `Amendment and Evidence Gate` "
    "(references/implementation.md), record any amendment that supersedes an earlier mutation boundary, "
    "and read references/completion.md (PR/MR, merge) and references/post-merge-cleanup.md (merge, cleanup) first",
    "discuss": "route it through `Scoped Action Authorization` or `Source-Code Approval and Execute Handoff` "
    "(references/actions.md) before any mutation",
    "plan": "check it against `Plan-First Boundary`; implementation and Git work belong to /execute after a durable handoff",
}

# (Claude Code event, tool matcher or None)
HOOKS = (
    ("UserPromptSubmit", None),
    ("Stop", None),
    ("PostToolUse", "Write|Edit|MultiEdit|Bash|PowerShell|Read|Skill"),
    ("PreToolUse", "Write|Edit|MultiEdit|Bash|PowerShell"),
)

SESSION_ID = ""


# ---------------------------------------------------------------- state


def _state_path() -> Path | None:
    sid = SESSION_ID
    if not SESSION_ID_RE.match(sid):
        return None
    return STATE_DIR / f"{sid}.json"


def load_state() -> dict | None:
    path = _state_path()
    if path is None or not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) and state.get("mode") else None


def save_state(state: dict) -> None:
    path = _state_path()
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = time.time()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def clear_state() -> None:
    path = _state_path()
    if path is not None and path.exists():
        path.unlink()


def prune_stale_states() -> None:
    cutoff = time.time() - STATE_MAX_AGE_SECS
    try:
        for entry in STATE_DIR.glob("*.json"):
            if entry.stat().st_mtime < cutoff:
                entry.unlink()
    except OSError:
        pass


# ---------------------------------------------------------------- parsing


def parse_mode_line(text: str) -> dict | None:
    """Return the last mode line of a reply as a dict, or None."""
    matches = list(MODE_LINE_RE.finditer(text or ""))
    if not matches:
        return None
    last = matches[-1]
    rest = last.group("rest").strip().strip("`*_ ")
    parts = [p.strip() for p in rest.split("·")]
    exited = parts[0].lower().startswith("exited") if parts else False
    tracker = ""
    next_action = ""
    for part in parts[1:]:
        if part.lower().startswith("next:"):
            next_action = part[5:].strip()
        elif not tracker:
            tracker = part
    return {"mode": last.group(1), "tracker": tracker, "next": next_action, "exited": exited}


def bundle_root(path: str) -> str | None:
    # Claude Code on Windows hands hooks backslash paths; the bundle regex is slash-based.
    match = BUNDLE_RE.match((path or "").replace("\\", "/"))
    return match.group("root") if match else None


def full_read_paths(tool_name: str, tool_input: dict) -> list[str]:
    """Return the files a tool call read completely, with forward slashes."""
    if tool_name == "Read":
        if tool_input.get("offset") or tool_input.get("limit"):
            return []
        paths = [str(tool_input.get("file_path") or "")]
    else:
        command = str(tool_input.get("command") or "")
        paths = []
        for match in FULL_READ_RE.finditer(command):
            rest = command[match.end():].lstrip()
            if rest.startswith("|") and not rest.startswith("||"):
                continue  # cat file | head reads only part of the file
            tokens = re.findall(r"\"[^\"]+\"|'[^']+'|\S+", match.group("args"))
            if not any(PARTIAL_READ_RE.match(token) for token in tokens):
                paths += [token.strip("\"'") for token in tokens if not token.startswith("-")]
    return [path.replace("\\", "/") for path in paths]


# ---------------------------------------------------------------- phase completion gate


def open_task_count(text: str) -> int:
    """Count `[ ]` and `[~]` items under a phase file's `## Tasks` heading."""
    heading = TASKS_HEADING_RE.search(text)
    if heading is None:
        return 0
    rest = text[heading.end():]
    following = NEXT_HEADING_RE.search(rest)
    return len(OPEN_TASK_RE.findall(rest[: following.start()] if following else rest))


def read_phase(path: str) -> tuple[bool | None, int, float]:
    """Return (completed, open task count, mtime) of a phase file; completed is None when unreadable."""
    try:
        text = Path(path).read_text(encoding="utf-8")
        mtime = os.path.getmtime(path)
    except OSError:
        return None, 0, 0.0
    status = PHASE_STATUS_RE.search(text)
    done = bool(status and status.group("status").lower().startswith("completed"))
    return done, open_task_count(text) if done else 0, mtime


def read_linear_plan(root: str) -> tuple[bool | None, int]:
    """Return (implemented, open checklist items) of a bundle without phase files; implemented is None otherwise."""
    if any(Path(root, "phases").glob("P*.md")):
        return None, 0
    try:
        status = PHASE_STATUS_RE.search(Path(root, "index.md").read_text(encoding="utf-8"))
    except OSError:
        return None, 0
    if not (status and status.group("status").lower().startswith("implemented")):
        return False, 0
    open_items = 0
    for name in ("plan.md", "verification.md"):
        try:
            open_items += len(OPEN_TASK_RE.findall(Path(root, name).read_text(encoding="utf-8")))
        except OSError:
            pass
    return True, open_items


def check_linear_plan(gates: dict, root: str) -> None:
    """Gate a phase-less bundle at `Status: Implemented` while plan.md or verification.md has open items."""
    done, open_items = read_linear_plan(root)
    if done and open_items:
        gates[LINEAR_GATE] = {"issue": "linear", "open": open_items, "file": f"{root}/index.md"}
    else:
        gates.pop(LINEAR_GATE, None)


def _store_phase_state(state: dict, gates: dict, completed: list) -> None:
    for key, value in (("phase_gate", gates), ("completed_phases", completed)):
        if value:
            state[key] = value
        else:
            state.pop(key, None)


def adopt_bundle(state: dict, root: str, skip: str = "", rescan: bool = False) -> None:
    """Bind the bundle; on a new bundle (or rescan) gate phases another session left inconsistent."""
    if state.get("bundle") != root:
        state.pop("phase_gate", None)
        state.pop("completed_phases", None)
        rescan = True
    state["bundle"] = root
    if not rescan:
        return
    gates = state.get("phase_gate") or {}
    completed = state.get("completed_phases") or []
    for entry in sorted(Path(root, "phases").glob("P*.md")):
        path = entry.as_posix()
        match = PHASE_FILE_RE.search(path)
        if match is None or path == skip:
            continue
        done, open_tasks, _ = read_phase(path)
        if done and open_tasks:
            gates[match.group("id")] = {"issue": "checklist", "open": open_tasks, "file": path}
        elif done and match.group("id") not in completed:
            completed.append(match.group("id"))  # completed earlier: a later edit is not a new completion
    check_linear_plan(gates, root)
    _store_phase_state(state, gates, completed)


def refresh_phase_gate(state: dict) -> None:
    """Re-check open gates against the files on disk, which another session may have fixed."""
    gates = state.get("phase_gate") or {}
    completed = state.get("completed_phases") or []
    try:
        index_mtime = os.path.getmtime(Path(state.get("bundle") or "", "index.md"))
    except OSError:
        index_mtime = 0.0
    for phase, gate in list(gates.items()):
        if phase == LINEAR_GATE:
            check_linear_plan(gates, gate["file"].rsplit("/", 1)[0])
            continue
        done, open_tasks, mtime = read_phase(gate.get("file") or "")
        if not done:
            del gates[phase]
            if phase in completed:
                completed.remove(phase)
        elif open_tasks:
            gates[phase] = {"issue": "checklist", "open": open_tasks, "file": gate["file"]}
        else:
            since = mtime if gate["issue"] == "checklist" else gate.get("since", mtime)
            if phase not in completed:
                completed.append(phase)
            if index_mtime >= since:
                del gates[phase]
            else:
                gates[phase] = {"issue": "index", "since": since, "file": gate["file"]}
    _store_phase_state(state, gates, completed)


def note_phase_write(state: dict, path: str, root: str, before: bool | None = None) -> None:
    """Gate a phase marked Completed until its checklist and index.md agree with it.

    ``before`` is the phase's completed status read just before the write, when known.
    """
    adopt_bundle(state, root, skip=path)
    if path == f"{root}/index.md":  # a direct write clears too, whatever the filesystem's mtime resolution
        gates = state.get("phase_gate") or {}
        for phase in [p for p, gate in gates.items() if gate["issue"] == "index"]:
            del gates[phase]
        _store_phase_state(state, gates, state.get("completed_phases") or [])
    if path in [f"{root}/{name}" for name in LINEAR_FILES]:
        gates = state.get("phase_gate") or {}
        check_linear_plan(gates, root)
        _store_phase_state(state, gates, state.get("completed_phases") or [])
    match = PHASE_FILE_RE.search(path)
    if match is not None:
        phase = match.group("id")
        gates = state.get("phase_gate") or {}
        completed = state.get("completed_phases") or []
        done, open_tasks, mtime = read_phase(path)
        if done and open_tasks:
            gates[phase] = {"issue": "checklist", "open": open_tasks, "file": path}
            if phase in completed:
                completed.remove(phase)
        elif done:
            newly = not before if before is not None else phase not in completed
            if newly or gates.get(phase, {}).get("issue") == "checklist":
                gates[phase] = {"issue": "index", "since": mtime, "file": path}
            if phase not in completed:
                completed.append(phase)
        elif done is not None:
            gates.pop(phase, None)
            if phase in completed:
                completed.remove(phase)
        _store_phase_state(state, gates, completed)
    refresh_phase_gate(state)


def phase_gate_problems(state: dict) -> str:
    problems = []
    for phase, gate in sorted((state.get("phase_gate") or {}).items()):
        if gate["issue"] == "linear":
            problems.append(
                f"index.md is `Status: Implemented` but {gate['open']} checklist item(s) in plan.md or "
                "verification.md are still `[ ]` or `[~]`: tick each finished item `[x]` (or `[!]` with its "
                "blocker), or set the status back"
            )
        elif gate["issue"] == "checklist":
            problems.append(
                f"{phase} is `Status: Completed` but {gate['open']} task item(s) under `## Tasks` are still "
                "`[ ]` or `[~]`: tick each finished item `[x]` (or `[!]` with its blocker), or set the status back"
            )
        else:
            problems.append(
                f"{phase} was marked Completed but the bundle's index.md (Active Snapshot and Resume Checkpoint) "
                "has not been updated since"
            )
    return "; ".join(problems)


# ---------------------------------------------------------------- activation and compaction


def activate_mode(state: dict | None, mode: str) -> dict:
    """Enter a mode without a mode line; the next line fills in the tracker."""
    state = state or {}
    if state.get("mode") != mode:
        for key in ("tracker", "next", "drift", "recovery", "phase_gate", "completed_phases", "phase_before"):
            state.pop(key, None)
    state["mode"] = mode
    return state


def sync_compaction(state: dict, event: dict) -> None:
    """Open the recovery gate for compact_boundary entries new since the last call."""
    try:
        with open(str(event.get("transcript_path") or ""), "rb") as fh:
            pos = state.get("transcript_pos")
            size = fh.seek(0, os.SEEK_END)
            if pos is None or pos > size:
                state["transcript_pos"] = size  # boundaries before activation do not count
                return
            fh.seek(pos)
            chunk = fh.read()
    except OSError:
        return
    complete = chunk[: chunk.rfind(b"\n") + 1]
    state["transcript_pos"] = pos + len(complete)
    for line in complete.splitlines():
        if b'"compact_boundary"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("type") == "system" and entry.get("subtype") == "compact_boundary":
            state["recovery"] = ["skill", "bundle"] if state.get("bundle") else ["skill"]


def note_recovery_reads(state: dict, tool_name: str, tool_input: dict) -> None:
    pending = state.get("recovery")
    if not pending:
        return
    for path in full_read_paths(tool_name, tool_input):
        if path.endswith(f"/{state['mode']}/SKILL.md") and "skill" in pending:
            pending.remove("skill")
        root = bundle_root(path)
        if root and path == f"{root}/index.md" and "bundle" in pending:
            pending.remove("bundle")
            adopt_bundle(state, root, rescan=True)  # the bundle may have moved since the last write
    if not pending:
        del state["recovery"]


def recovery_targets(state: dict) -> str:
    targets = []
    if "skill" in state["recovery"]:
        targets.append(f"the complete ~/.claude/skills/{state['mode']}/SKILL.md, through the Skill tool or a Read")
    if "bundle" in state["recovery"]:
        targets.append(f"the complete {state.get('bundle')}/index.md, or the same file at the bundle's new path")
    return " and ".join(targets)


# ---------------------------------------------------------------- handlers


def last_assistant_text(event: dict) -> str:
    """Return the text of the last assistant message in the transcript."""
    text = event.get("last_assistant_message")
    if isinstance(text, str) and text:
        return text
    try:
        lines = Path(str(event.get("transcript_path") or "")).read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        message = entry.get("message") if isinstance(entry, dict) else None
        if entry.get("type") != "assistant" or not isinstance(message, dict):
            continue
        content = message.get("content")
        if isinstance(content, str):
            return content
        texts = [c.get("text", "") for c in content or [] if isinstance(c, dict) and c.get("type") == "text"]
        if texts:
            return "\n".join(texts)
    return ""


def unrecorded_work(state: dict) -> bool:
    """Whether this turn did work after its last bundle write."""
    return state.get("work_at", 0) > max(state.get("bundle_written_at", 0), state.get("prompt_at", 0))


def on_stop(event: dict) -> int:
    text = last_assistant_text(event)
    parsed = parse_mode_line(text)
    state = load_state()
    if state is not None and state.get("phase_gate"):
        refresh_phase_gate(state)
        save_state(state)
    if (
        state is not None
        and parsed is not None
        and not parsed["exited"]
        and unrecorded_work(state)
        and not state.get("observer")
        and not event.get("stop_hook_active")
    ):
        state["unrecorded"] = True
        save_state(state)
        print(json.dumps({
            "decision": "block",
            "reason": f"[MODE GUARD] /{state['mode']} ({state.get('tracker') or 'unknown tracker'}): this turn ran "
            "tests, Git/PR, deployment, or file changes after its last bundle write. Record the results, "
            "authorizations, and effects in the bound bundle (evidence, verification, Active Snapshot, "
            "Resume Checkpoint) with the Write or Edit tool before ending the reply; if nothing material changed, say so in the reply."
            + (" A Bash command wrote to the bundle: bundle files are written with Write or Edit, not shell scripts."
               if state.get("shell_bundle_write") else ""),
        }))
        return 0
    if (
        state is not None
        and parsed is not None
        and not parsed["exited"]
        and state.get("phase_gate")
        and not state.get("observer")
        and not event.get("stop_hook_active")
    ):
        print(json.dumps({
            "decision": "block",
            "reason": f"[MODE GUARD] /{state['mode']} ({state.get('tracker') or 'unknown tracker'}): "
            f"{phase_gate_problems(state)}. Update the bundle with the Write or Edit tool before ending the reply "
            "or starting the next phase.",
        }))
        return 0
    if parsed is None:
        if state is not None:
            state["drift"] = True
            save_state(state)
        return 0
    if parsed["exited"]:
        clear_state()
        return 0
    state = state or {}
    known_tracker = state.get("tracker")  # empty right after activate_mode: same bundle, tracker just learned
    if state.get("mode") != parsed["mode"] or (known_tracker and known_tracker != parsed["tracker"]):
        for key in ("bundle", "phase_gate", "completed_phases"):
            state.pop(key, None)
    if unrecorded_work(state):
        state["unrecorded"] = True
    state.update(mode=parsed["mode"], tracker=parsed["tracker"], next=parsed["next"], drift=False)
    sync_compaction(state, event)
    save_state(state)
    prune_stale_states()
    return 0


def on_prompt(event: dict) -> int:
    state = load_state()
    prompt = event.get("prompt") or ""
    typed_mode = MODE_PROMPT_RE.match(prompt)
    if typed_mode:
        state = activate_mode(state, typed_mode.group(1))
    if state is None:
        return 0
    sync_compaction(state, event)
    refresh_phase_gate(state)
    state["prompt_at"] = time.time()
    if OBSERVER_ON_RE.search(prompt):
        state["observer"] = True
    elif OBSERVER_OFF_RE.search(prompt):
        state["observer"] = False
    unrecorded = state.pop("unrecorded", False)
    shell_write = state.pop("shell_bundle_write", False)
    save_state(state)
    mode = state["mode"]
    tracker = state.get("tracker") or "<tracker ID>"
    lines = [
        f"[MODE GUARD] /{mode} is active ({tracker}). This reminder comes from the user's own mode-guard hook. "
        "This request belongs to that mode: "
        "reread the bound bundle's Active Snapshot before acting, and do not treat Git or platform work "
        "as outside the mode. Only an explicit user exit ends it.",
    ]
    if state.get("bundle"):
        lines.append(f"Bundle: {state['bundle']}")
    if state.get("next"):
        lines.append(f"Recorded next step: {state['next']}")
    if state.get("observer"):
        lines.append(
            "Observer: the user handed bundle writes to another session. Do not write the bundle while that "
            "writer is active, but check that it recorded what you sent it. The restriction ends when the writer "
            "is idle or done, or when the user gives you work on the bundle (tests, fixes, PR/MR, merge, deploy): "
            "then take the writer role back, reread and reconcile the complete bundle, and record the role change "
            "(execute `Writer and Observer Roles`)."
        )
        if IDLE_NOTICE_RE.search(prompt):
            lines.append("A session just went idle: if it is the writer and its work is done, take the writer role back now.")
    if unrecorded:
        lines.append(
            "WARNING: your previous turn did work (tests, Git/PR, deployment, or file changes) after its last "
            "bundle write. Reconcile the bundle with that work before anything else."
        )
    if shell_write:
        lines.append("A shell command wrote to the bundle last turn: write bundle files with file tools, not shell scripts.")
    if state.get("phase_gate") and not state.get("observer"):
        lines.append(
            f"WARNING: {phase_gate_problems(state)}. File writes outside the bundle and mutating shell commands "
            "stay blocked until the bundle is updated."
        )
    if GIT_WORDS_RE.search(prompt):
        lines.append(f"This request touches Git, PR/MR, merge, or cleanup work: {ROUTING[mode]}.")
    if state.get("drift"):
        lines.append(
            f"WARNING: your previous reply dropped the `Mode: /{mode} · {tracker} · Next: ...` line. "
            "You may have left the workflow; recover the bundle and resume the mode before anything else."
        )
    if state.get("recovery"):
        lines.append(
            f"WARNING: the conversation was compacted and /{mode} is not recovered. File writes and mutating "
            f"shell commands stay blocked until you read {recovery_targets(state)}, plus every reference the "
            "skill requires after compaction."
        )
    lines.append(f"End the reply with `Mode: /{mode} · {tracker} · Next: <next safe action>`.")
    print("\n".join(lines))
    return 0


def on_post_tool(event: dict) -> int:
    state = load_state()
    tool_name = str(event.get("tool_name") or "")
    tool_input = event.get("tool_input") or {}
    if tool_name == "Skill":
        name = str(tool_input.get("skill") or "").rsplit(":", 1)[-1]
        if name not in ("discuss", "plan", "execute"):
            return 0
        state = activate_mode(state, name)
        sync_compaction(state, event)
        if "skill" in state.get("recovery", []):
            state["recovery"].remove("skill")
            if not state["recovery"]:
                del state["recovery"]
        save_state(state)
        return 0
    if state is None:
        return 0
    sync_compaction(state, event)
    note_recovery_reads(state, tool_name, tool_input)
    save_state(state)
    if tool_name == "Read":
        return 0
    now = time.time()
    if "command" in tool_input:
        command = str(tool_input.get("command") or "")
        if BASH_BUNDLE_RE.search(command) and BASH_WRITE_RE.search(command):
            # Bundles are written with file tools; a shell write is unrecorded work.
            state["shell_bundle_write"] = True
            state["work_at"] = now
        elif WORK_OP_RE.search(command):
            state["work_at"] = now
        else:
            return 0
        save_state(state)
        return 0
    path = str(tool_input.get("file_path") or "")
    root = bundle_root(path)
    if root is None:
        if path:
            state["work_at"] = now
            save_state(state)
        return 0
    path = path.replace("\\", "/")
    note_phase_write(state, path, root, (state.get("phase_before") or {}).pop(path, None))
    if not state.get("phase_before"):
        state.pop("phase_before", None)
    state["bundle_written_at"] = now
    save_state(state)
    return 0


def on_pre_tool(event: dict) -> int:
    state = load_state()
    if state is None:
        return 0
    sync_compaction(state, event)
    tool_input = event.get("tool_input") or {}
    target = str(tool_input.get("file_path") or "")
    if PHASE_FILE_RE.search(target.replace("\\", "/")):
        # Remember whether the phase was already completed, so the write after it can tell a real transition.
        state.setdefault("phase_before", {})[target.replace("\\", "/")] = bool(read_phase(target)[0])
    refresh_phase_gate(state)
    save_state(state)
    command = str(tool_input.get("command") or "")
    mutating = "command" not in tool_input or any(
        regex.search(command) for regex in (WORK_OP_RE, GUARDED_OP_RE, BASH_WRITE_RE, SHELL_MUTATION_RE)
    )
    if state.get("recovery") and mutating:
        sys.stderr.write(
            f"[MODE GUARD] Blocked: the conversation was compacted and /{state['mode']} is not recovered. "
            f"Read {recovery_targets(state)} first, by literal path and not through grep, sed, head, or a partial "
            "read, then retry. If the user explicitly exited the mode, end this reply with the exit line.\n"
        )
        return 2
    if state.get("phase_gate") and not state.get("observer") and mutating and not (target and bundle_root(target)):
        sys.stderr.write(
            f"[MODE GUARD] Blocked: /{state['mode']} ({state.get('tracker') or 'unknown tracker'}): "
            f"{phase_gate_problems(state)}. Update the bundle with the Write or Edit tool first, then continue "
            "with the next phase.\n"
        )
        return 2
    if not GUARDED_OP_RE.search(command):
        return 0
    mode = state["mode"]
    tracker = state.get("tracker") or "unknown tracker"
    if state.get("bundle_written_at", 0) <= state.get("prompt_at", 0):
        sys.stderr.write(
            f"[MODE GUARD] Blocked: /{mode} ({tracker}) is active and this turn has not written the bound bundle. "
            f"Before running commit, push, PR/MR, merge, or worktree cleanup, {ROUTING[mode]}; "
            "record the authorization or amendment in the bundle, then retry. "
            "If the user explicitly exited the mode, end this reply with the exit line and retry next turn.\n"
        )
        return 2
    if mode == "execute" and MERGE_OP_RE.search(command):
        index = Path(state.get("bundle") or "") / "index.md"
        try:
            listed = "post-merge-cleanup.md" in index.read_text(encoding="utf-8")
        except OSError:
            listed = False
        if not listed:
            sys.stderr.write(
                f"[MODE GUARD] Blocked: merge in /execute ({tracker}) requires references/post-merge-cleanup.md "
                f"under `Required references` in {index}. Add and read it, then retry; after a successful merge, "
                "clean up the execution worktree as that reference directs.\n"
            )
            return 2
    return 0


HANDLERS = {
    "stop": on_stop,
    "userpromptsubmit": on_prompt,
    "posttooluse": on_post_tool,
    "pretooluse": on_pre_tool,
}


def run_hook() -> int:
    try:
        global SESSION_ID
        event = json.loads(sys.stdin.read() or "{}")
        SESSION_ID = str(event.get("session_id") or "")
        handler = HANDLERS.get(str(event.get("hook_event_name", "")).lower())
        return handler(event) if handler else 0
    except Exception:  # never break the session over a guard failure
        return 0


# ---------------------------------------------------------------- install


def _python() -> str:
    if os.name == "nt":  # quoted forward slashes survive Git Bash as well as cmd
        return f'"{Path(sys.executable).as_posix()}"'
    return "/usr/bin/python3" if os.access("/usr/bin/python3", os.X_OK) else sys.executable


def install(hooks_dir: Path, settings_path: Path) -> None:
    target_dir = hooks_dir / "mode-guard"
    target_dir.mkdir(parents=True, exist_ok=True)
    script = target_dir / "mode_guard.py"
    shutil.copyfile(Path(__file__).resolve(), script)
    print(f"wrote {script}")
    command = f'{_python()} "{script}"'
    config = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.is_file() else {}
    hooks = config.setdefault("hooks", {})
    added = 0
    for event, matcher in HOOKS:
        groups = hooks.setdefault(event, [])
        existing = [g for g in groups if any(h.get("command") == command for h in g.get("hooks", []))]
        if existing:
            for g in existing:  # an older install may carry a narrower matcher
                if matcher and g.get("matcher") != matcher:
                    g["matcher"] = matcher
            continue
        group: dict = {"hooks": [{"type": "command", "command": command}]}
        if matcher:
            group["matcher"] = matcher
        groups.append(group)
        added += 1
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print(f"updated {settings_path}: {added} hook(s) added")


def main(argv: list[str]) -> int:
    if not argv:
        return run_hook()
    parser = argparse.ArgumentParser(description="Install the Claude Code mode guard hooks.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    inst = sub.add_parser("install")
    inst.add_argument("--hooks-dir", type=Path, default=Path.home() / ".claude" / "hooks")
    inst.add_argument("--settings", type=Path, default=Path.home() / ".claude" / "settings.json")
    args = parser.parse_args(argv)
    install(args.hooks_dir.expanduser(), args.settings.expanduser())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
