#!/usr/bin/env python3
"""Mode guard hooks for the Kiro discuss, plan, and execute skills.

One script serves four kiro-cli agent hooks; it dispatches on the
``hook_event_name`` field of the hook event read from stdin:

- ``stop``: reads the reply's trailing ``Mode: $<mode> · <tracker> · Next: ...``
  line and records the active mode for this session (``KIRO_SESSION_ID``).
  ``Mode: $<mode> exited`` clears it. A reply that drops the line while a mode
  is active is flagged as drift.
- ``userPromptSubmit``: while a mode is active, prints a reminder that kiro-cli
  adds to the agent's context, with extra routing for Git/PR/merge wording and
  a stronger warning after drift.
- ``postToolUse`` (``fs_write`` and ``execute_bash``): notes writes inside a
  ``discussion/<name>/`` or ``plans/<name>/`` bundle, so the pre-tool gate
  knows the turn recorded state; other file writes, Git/PR work, test runs,
  and shell commands that write a bundle (bundles are written with file tools)
  are noted as work the bundle must record. A turn whose work was not followed by a bundle
  write gets a warning on the next prompt.
- While the user has handed bundle writes to another session (observer), the
  prompt reminder asks the agent to take the writer role back once that
  session is idle or done.
- ``preToolUse`` (shell): blocks commit, push, merge, PR/MR creation or merge,
  and worktree removal (exit 2) until this turn has written the bundle; an
  execute-mode merge also needs ``references/post-merge-cleanup.md`` listed in
  the bundle's ``index.md``.
- Phase completion gate: an ``fs_write`` that leaves ``phases/P<NN>-*.md`` at
  ``Status: Completed`` while its ``## Tasks`` still hold ``[ ]`` or ``[~]``
  items, or a newly completed phase not followed by a write of the bundle's
  ``index.md``, blocks test, Git/PR, and file-writing shell commands
  (``preToolUse``) and adds a warning to the next prompt until the bundle
  agrees. The pre-tool hook covers shell commands only, so ``fs_write`` edits
  outside the bundle are not blocked. Observer sessions are only reminded.
  Binding a bundle scans its phases for one an earlier session left
  inconsistent; open gates are rechecked from disk, so a fix made by another
  session lifts them. A bundle without phase files is gated the same way while
  its ``index.md`` is at ``Status: Implemented`` and ``plan.md`` or
  ``verification.md`` still holds ``[ ]`` or ``[~]`` items.

Any unexpected error exits 0, so a broken guard never breaks a session.

Install with ``install.sh`` (``install.ps1`` on Windows) next to this file, or directly::

    python3 mode_guard.py install --agent ~/.kiro/agents/default.json

This copies the script to ``~/.kiro/hooks/mode-guard/``, writes one
``~/.kiro/hooks/mode-guard-<event>.sh`` wrapper per hook (``.cmd`` on Windows;
Kiro Crew auto-imports the ``.sh`` wrappers into its managed agent on its next
agent rebuild), and adds the wrappers to each named agent file, and to
``agent.kiro_hooks`` of each ``--crew-config`` file, without touching their
other hooks. See ``README.md`` in this directory.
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

GUARD_HOME = Path(os.environ.get("KIRO_MODE_GUARD_HOME", str(Path.home() / ".kiro" / "mode-guard")))
STATE_DIR = GUARD_HOME / "state"
STATE_MAX_AGE_SECS = 14 * 24 * 3600

MODE_LINE_RE = re.compile(r"^[ \t>*_`]*Mode:\s*\$(discuss|plan|execute)\b(?P<rest>[^\n]*)$", re.MULTILINE)
SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")
BUNDLE_RE = re.compile(r"^(?P<root>.*/(?:discussion|plans)/[^/]+)/")

GIT_WORDS_RE = re.compile(
    r"\b(commit|push|pull request|PR|MR|merge|rebase|worktree|branch|mirror|cleanup|dọn|xoá|xóa)\b",
    re.IGNORECASE,
)
# ``(?:\.exe)?`` also catches Windows invocations such as ``git.exe push``.
GUARDED_OP_RE = re.compile(
    r"\bgit(?:\.exe)?(?:\s+-[Cc]\s+\S+)*\s+(?:commit|push|merge|worktree\s+remove)\b"
    r"|\b(?:gh|glab)(?:\.exe)?\s+(?:pr|mr)\s+(?:create|merge)\b"
    r"|\btea(?:\.exe)?\s+(?:pr|prs|pulls?)\s+(?:create|merge)\b"
    r"|/pulls/\d+/merge\b|/merge_requests/\d+/merge\b"
)
WORK_OP_RE = re.compile(
    r"\bgit(?:\.exe)?(?:\s+-[Cc]\s+\S+)*\s+(?:commit|push|merge|rebase|cherry-pick|tag|worktree\s+(?:add|remove))\b"
    r"|\b(?:gh|glab)(?:\.exe)?\s+(?:pr|mr)\s+(?:create|merge|ready|edit|close|reopen)\b"
    r"|\btea(?:\.exe)?\s+(?:pr|prs|pulls?)\s+(?:create|merge|close)\b"
    r"|/pulls/\d+/merge\b|/merge_requests/\d+/merge\b"
    r"|\b(?:pytest|unittest|vitest|jest|playwright|mvn|gradlew?)\b"
    r"|\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(?:test|e2e|build)\b"
    r"|\b(?:go|cargo)\s+test\b"
)
# Kiro Crew's ACP PostToolUse payload has no ``tool_input``; the edited path only
# appears in ``tool_response`` text such as "Replaced text in /abs/path".
RESPONSE_PATH_RE = re.compile(r"(?<![\w.])(/[^\s\"'`\\]+)")
SHELL_TOOLS = ("execute_bash", "shell")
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
IDLE_NOTICE_RE = re.compile(r"Cross-session idle notice|is idle now", re.IGNORECASE)
MERGE_OP_RE = re.compile(
    r"\bgit(?:\.exe)?(?:\s+-[Cc]\s+\S+)*\s+merge\b"
    r"|\b(?:gh|glab)(?:\.exe)?\s+(?:pr|mr)\s+merge\b"
    r"|\btea(?:\.exe)?\s+(?:pr|prs|pulls?)\s+merge\b"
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
    "plan": "check it against `Plan-First Boundary`; implementation and Git work belong to $execute after a durable handoff",
}

# (wrapper suffix, kiro-cli event, tool matcher or None)
HOOKS = (
    ("prompt", "userPromptSubmit", None),
    ("stop", "stop", None),
    ("post", "postToolUse", "fs_write"),
    ("post-shell", "postToolUse", "execute_bash"),
    ("pre", "preToolUse", "execute_bash"),
)


# ---------------------------------------------------------------- state


def _state_path() -> Path | None:
    sid = os.environ.get("KIRO_SESSION_ID", "")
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
    # Windows tools report ``C:\repo\discussion\x\index.md``; match on ``/``.
    match = BUNDLE_RE.match((path or "").replace("\\", "/"))
    return match.group("root") if match else None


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


def adopt_bundle(state: dict, root: str, skip: str = "") -> None:
    """Bind the bundle; on a new bundle, gate phases another session left inconsistent."""
    if state.get("bundle") == root:
        return
    state.pop("phase_gate", None)
    state.pop("completed_phases", None)
    state["bundle"] = root
    gates: dict = {}
    completed: list = []
    for entry in sorted(Path(root, "phases").glob("P*.md")):
        path = entry.as_posix()
        match = PHASE_FILE_RE.search(path)
        if match is None or path == skip:
            continue
        done, open_tasks, _ = read_phase(path)
        if done and open_tasks:
            gates[match.group("id")] = {"issue": "checklist", "open": open_tasks, "file": path}
        elif done:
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


def note_phase_write(state: dict, path: str, root: str) -> None:
    """Gate a phase marked Completed until its checklist and index.md agree with it."""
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
            # Without a pre-write hook for fs_write, a phase not yet seen as completed counts as new.
            if phase not in completed or gates.get(phase, {}).get("issue") == "checklist":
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


# ---------------------------------------------------------------- handlers


def unrecorded_work(state: dict) -> bool:
    """Whether this turn did work after its last bundle write."""
    return state.get("work_at", 0) > max(state.get("bundle_written_at", 0), state.get("prompt_at", 0))


def on_stop(event: dict) -> int:
    text = event.get("assistant_response") or event.get("assistant_text") or ""
    parsed = parse_mode_line(text)
    state = load_state()
    if parsed is None:
        if state is not None:
            state["drift"] = True
            save_state(state)
        return 0
    if parsed["exited"]:
        clear_state()
        return 0
    state = state or {}
    if state.get("mode") != parsed["mode"] or state.get("tracker") != parsed["tracker"]:
        for key in ("bundle", "phase_gate", "completed_phases"):
            state.pop(key, None)
    if unrecorded_work(state):
        state["unrecorded"] = True
    state.update(mode=parsed["mode"], tracker=parsed["tracker"], next=parsed["next"], drift=False)
    save_state(state)
    prune_stale_states()
    return 0


def on_prompt(event: dict) -> int:
    state = load_state()
    if state is None:
        return 0
    prompt = event.get("prompt") or ""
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
    tracker = state.get("tracker") or "unknown tracker"
    lines = [
        f"[MODE GUARD] ${mode} is active ({tracker}). This reminder comes from the user's own mode-guard hook. "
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
            f"WARNING: {phase_gate_problems(state)}. Update the bundle before starting the next phase; "
            "mutating shell commands stay blocked until then."
        )
    if GIT_WORDS_RE.search(prompt):
        lines.append(f"This request touches Git, PR/MR, merge, or cleanup work: {ROUTING[mode]}.")
    if state.get("drift"):
        lines.append(
            f"WARNING: your previous reply dropped the `Mode: ${mode} · {tracker} · Next: ...` line. "
            "You may have left the workflow; recover the bundle and resume the mode before anything else."
        )
    lines.append(f"End the reply with `Mode: ${mode} · {tracker} · Next: <next safe action>`.")
    print("\n".join(lines))
    return 0


def response_path(response) -> str:
    """First absolute path in a file tool's response, for payloads without ``tool_input``."""
    text = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)
    match = RESPONSE_PATH_RE.search(text or "")
    return match.group(1).rstrip(".,;:") if match else ""


def on_post_tool(event: dict) -> int:
    state = load_state()
    if state is None:
        return 0
    tool_input = event.get("tool_input") or {}
    if not tool_input and event.get("tool_name") not in SHELL_TOOLS:
        path = response_path(event.get("tool_response"))
        tool_input = {"path": path} if path else {}
    now = time.time()
    # fs_write also carries ``command`` (its edit kind), so a ``path`` decides.
    if "path" not in tool_input:
        command = str(tool_input.get("command") or "").replace("\\", "/")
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
    path = str(tool_input.get("path") or "")
    root = bundle_root(path)
    if root is None:
        if path:
            state["work_at"] = now
            save_state(state)
        return 0
    note_phase_write(state, path.replace("\\", "/"), root)
    state["bundle"] = root
    state["bundle_written_at"] = now
    save_state(state)
    return 0


def on_pre_tool(event: dict) -> int:
    state = load_state()
    if state is None:
        return 0
    tool_input = event.get("tool_input") or {}
    command = str(tool_input.get("command") or "")
    if state.get("phase_gate"):
        refresh_phase_gate(state)
        save_state(state)
    if (
        state.get("phase_gate")
        and not state.get("observer")
        and any(regex.search(command) for regex in (WORK_OP_RE, GUARDED_OP_RE, BASH_WRITE_RE))
    ):
        sys.stderr.write(
            f"[MODE GUARD] Blocked: ${state['mode']} ({state.get('tracker') or 'unknown tracker'}): "
            f"{phase_gate_problems(state)}. Update the bundle with file tools first, then continue "
            "with the next phase.\n"
        )
        return 2
    if not GUARDED_OP_RE.search(command):
        return 0
    mode = state["mode"]
    tracker = state.get("tracker") or "unknown tracker"
    if state.get("bundle_written_at", 0) <= state.get("prompt_at", 0):
        sys.stderr.write(
            f"[MODE GUARD] Blocked: ${mode} ({tracker}) is active and this turn has not written the bound bundle. "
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
                f"[MODE GUARD] Blocked: merge in $execute ({tracker}) requires references/post-merge-cleanup.md "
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
        # Hook I/O is UTF-8 JSON and text; a Windows console code page such as
        # cp1252 would garble the `·` of a mode line or fail to print the reminder.
        for stream in (sys.stdout, sys.stderr):
            stream.reconfigure(encoding="utf-8")
        event = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") or "{}")
        handler = HANDLERS.get(str(event.get("hook_event_name", "")).lower())
        return handler(event) if handler else 0
    except Exception:  # never break the session over a guard failure
        return 0


# ---------------------------------------------------------------- install


def _python(windows: bool) -> str:
    if windows:
        return sys.executable
    return "/usr/bin/python3" if os.access("/usr/bin/python3", os.X_OK) else sys.executable


def _write_wrapper(path: Path, trigger: str, matcher: str | None, script: Path, windows: bool) -> None:
    if windows:
        # cmd.exe runs hook commands on Windows and cannot run a `.sh` file. The
        # batch file inherits the hook's stdin and returns python's exit code, so
        # exit 2 still blocks the tool call.
        header = f"rem event: {trigger}\n" + (f"rem matcher: {matcher}\n" if matcher else "")
        body = f'@echo off\n{header}"{_python(windows)}" "{script}"\nexit /b %ERRORLEVEL%\n'
        path.write_bytes(body.replace("\n", "\r\n").encode("utf-8"))
        return
    header = f"# event: {trigger}\n" + (f"# matcher: {matcher}\n" if matcher else "")
    path.write_text(f'#!/bin/sh\n{header}exec {_python(windows)} "{script}"\n', encoding="utf-8")
    path.chmod(0o755)


def _add_hooks(hooks: dict, wrappers: list[tuple[str, str | None, str]]) -> int:
    added = 0
    for trigger, matcher, command in wrappers:
        entries = hooks.setdefault(trigger, [])
        if any(e.get("command") == command for e in entries if isinstance(e, dict)):
            continue
        entry = {"command": command}
        if matcher:
            entry["matcher"] = matcher
        entries.append(entry)
        added += 1
    return added


def _update_json(path: Path, hooks_of, wrappers: list[tuple[str, str | None, str]]) -> None:
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    hooks = hooks_of(config)
    if not isinstance(hooks, dict):
        print(f"skipped {path}: hooks is not the object format")
        return
    added = _add_hooks(hooks, wrappers)
    try:
        path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"could not update {path} ({exc.strerror}); add the wrappers above to its hooks by hand")
        return
    print(f"updated {path}: {added} hook(s) added")


def _agent_hooks(config: dict):
    return config.setdefault("hooks", {})


def _crew_hooks(config: dict):
    agent = config.setdefault("agent", {})
    return agent.setdefault("kiro_hooks", {}) if isinstance(agent, dict) else None


def install(hooks_dir: Path, agents: list[Path], crew_configs: list[Path] = (), windows: bool = os.name == "nt") -> None:
    target_dir = hooks_dir / "mode-guard"
    target_dir.mkdir(parents=True, exist_ok=True)
    script = target_dir / "mode_guard.py"
    shutil.copyfile(Path(__file__).resolve(), script)
    ext = ".cmd" if windows else ".sh"
    wrappers = []
    for suffix, trigger, matcher in HOOKS:
        wrapper = hooks_dir / f"mode-guard-{suffix}{ext}"
        _write_wrapper(wrapper, trigger, matcher, script, windows)
        wrappers.append((trigger, matcher, str(wrapper)))
        print(f"wrote {wrapper}")
    if windows and not (str(script) + _python(windows)).isascii():
        print("warning: cmd.exe may misread the non-ASCII paths in the .cmd wrappers; "
              "install Python and the hooks under ASCII-only paths if a hook fails to start")
    # cmd.exe needs quotes around a wrapper path with spaces; Kiro Crew's
    # agent.kiro_hooks takes a bare absolute path, so it is never quoted.
    quoted = [(t, m, f'"{c}"' if windows and " " in c else c) for t, m, c in wrappers]
    for agent_path in agents:
        _update_json(agent_path, _agent_hooks, quoted)
    for crew_path in crew_configs:
        _update_json(crew_path, _crew_hooks, wrappers)


def main(argv: list[str]) -> int:
    if not argv:
        return run_hook()
    parser = argparse.ArgumentParser(description="Install the Kiro mode guard hooks.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    inst = sub.add_parser("install")
    inst.add_argument("--hooks-dir", type=Path, default=Path.home() / ".kiro" / "hooks")
    inst.add_argument("--agent", type=Path, action="append", default=[])
    inst.add_argument("--crew-config", type=Path, action="append", default=[],
                      help="add the wrappers to agent.kiro_hooks of this Kiro Crew config.json")
    args = parser.parse_args(argv)
    install(args.hooks_dir.expanduser(), [a.expanduser() for a in args.agent],
            [c.expanduser() for c in args.crew_config])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
