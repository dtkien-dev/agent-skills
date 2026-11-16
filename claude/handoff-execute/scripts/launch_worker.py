#!/usr/bin/env python3
"""Launch an independent Claude Code CLI worker for an accepted execution record."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
import tomllib
import uuid


SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = SKILL_ROOT / "config" / "worker.toml"
RECEIPT_SCHEMA = SKILL_ROOT / "references" / "worker-receipt.schema.json"
ALLOWED_EFFORTS = {"low", "medium", "high", "xhigh", "max"}
ALLOWED_PERMISSION_MODES = {"acceptEdits", "auto", "dontAsk", "manual"}
RECEIPT_STATUSES = {"implemented", "blocked", "incomplete", "failed"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Launch a Claude Code worker for one exact bundle.")
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--tracker-id", required=True)
    parser.add_argument("--worktree", required=True, type=Path)
    parser.add_argument("--extra-worktree", action="append", default=[], type=Path)
    parser.add_argument("--runtime-dir", required=True, type=Path)
    parser.add_argument("--constraints-file", type=Path)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--model")
    parser.add_argument("--reasoning-effort")
    parser.add_argument("--claude-bin", default="claude")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def existing_directory(path: Path, label: str) -> Path:
    resolved = path.expanduser().resolve()
    if not resolved.is_dir():
        raise ValueError(f"{label} is not a readable directory: {resolved}")
    return resolved


def load_settings(config_path: Path, model: str | None, effort: str | None) -> dict:
    with config_path.expanduser().resolve().open("rb") as handle:
        data = tomllib.load(handle)
    settings = {
        "model": model or data.get("model"),
        "effort": effort or data.get("model_reasoning_effort"),
        "permission_mode": data.get("permission_mode", "acceptEdits"),
        "timeout_minutes": data.get("timeout_minutes", 240),
    }
    if not isinstance(settings["model"], str) or not settings["model"].strip():
        raise ValueError("worker model is missing or invalid")
    if settings["effort"] not in ALLOWED_EFFORTS:
        raise ValueError(f"unsupported reasoning effort: {settings['effort']!r}")
    if settings["permission_mode"] not in ALLOWED_PERMISSION_MODES:
        raise ValueError(f"unsupported permission mode: {settings['permission_mode']!r}")
    timeout = settings["timeout_minutes"]
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        raise ValueError(f"timeout_minutes must be a positive integer: {timeout!r}")
    return settings


def validate_runtime(runtime_dir: Path, protected: list[Path]) -> None:
    for path in protected:
        if runtime_dir == path or runtime_dir.is_relative_to(path) or path.is_relative_to(runtime_dir):
            raise ValueError(f"runtime directory must be separate from protected path: {path}")


def constraints_text(path: Path | None) -> str:
    if path is None:
        return "No additional READY_WITH_CONSTRAINTS items were supplied."
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise ValueError(f"constraints file is not readable: {resolved}")
    return resolved.read_text(encoding="utf-8")


def worker_prompt(bundle: Path, tracker_id: str, worktrees: list[Path], constraints: str) -> str:
    worktree_lines = "\n".join(f"- Dedicated implementation worktree: {path}" for path in worktrees)
    return f"""Invoke the `execute` skill (/execute), not `handoff-execute`.

Adopt and execute only this exact workflow-record version 4 bundle:
- Canonical bundle root: {bundle}
- Tracker ID: {tracker_id}
{worktree_lines}

You are the sole writer of the execution bundle and implementation worktrees for this bounded worker interval. Read the complete execute skill, every required reference, every manifest file, repository instructions, and the full accepted record before mutation. Implement the entire authorized scope, update the original bundle transactionally, create only authorized local incremental commits, and run required verification. Reuse the recorded dedicated worktrees; do not create worktrees elsewhere or edit the user's existing checkout.

Do not invoke handoff-execute, spawn subagents, or delegate implementation to another agent or session; execute every phase sequentially yourself. Do not create another plan or execution bundle. Do not push, deploy, merge, rewrite history, perform destructive or external mutations, broaden scope, or modify unrelated user work unless the record and current authorization explicitly permit the exact action. This session is non-interactive: if a required approval or user decision is unavailable, stop affected work, record it, and report it in the receipt.

Before handoff, complete the full execute quality workflow, including its required `simplify` pass. Apply and commit verified simplify fixes when authorized, run the affected checks again, and record the simplify results and residual risks in the execution bundle. The controlling parent session will independently reconcile your work and run a second `simplify` acceptance pass; do not defer your own quality gate to it.

Additional parent constraints:
{constraints}

Before returning, reconcile all workflow-action markers and return exactly one structured receipt matching the supplied JSON schema. Report actual incomplete work, blockers, failed checks, and risks; do not claim completion from process success alone.
"""


def build_command(claude_bin: str, settings: dict, session_id: str, add_dirs: list[Path]) -> list[str]:
    command = [
        claude_bin,
        "-p",
        "--model",
        settings["model"],
        "--effort",
        settings["effort"],
        "--permission-mode",
        settings["permission_mode"],
        "--session-id",
        session_id,
        "--disallowedTools",
        "Agent",
        "--output-format",
        "stream-json",
        "--verbose",
        "--json-schema",
        RECEIPT_SCHEMA.read_text(encoding="utf-8"),
    ]
    for path in add_dirs:
        command += ["--add-dir", os.fspath(path)]
    return command


def validate_receipt(receipt: object) -> list[str]:
    """Return schema violations for the fields the parent relies on."""
    if not isinstance(receipt, dict):
        return ["receipt is not a JSON object"]
    schema = json.loads(RECEIPT_SCHEMA.read_text(encoding="utf-8"))
    problems = [f"missing field: {key}" for key in schema["required"] if key not in receipt]
    problems += [f"unexpected field: {key}" for key in receipt if key not in schema["properties"]]
    if receipt.get("status") not in RECEIPT_STATUSES:
        problems.append(f"invalid status: {receipt.get('status')!r}")
    return problems


def extract_receipt(result_event: dict) -> object:
    structured = result_event.get("structured_output")
    if structured is not None:
        return structured
    text = result_event.get("result")
    if isinstance(text, str):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None
    return None


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        bundle = existing_directory(args.bundle, "bundle")
        worktrees = [existing_directory(args.worktree, "worktree")]
        worktrees += [existing_directory(path, "extra worktree") for path in args.extra_worktree]
        if not (bundle / "index.md").is_file():
            raise ValueError(f"bundle does not contain index.md: {bundle}")
        runtime_dir = args.runtime_dir.expanduser().resolve()
        validate_runtime(runtime_dir, [bundle, *worktrees])
        settings = load_settings(args.config, args.model, args.reasoning_effort)
        prompt = worker_prompt(bundle, args.tracker_id, worktrees, constraints_text(args.constraints_file))
    except (OSError, ValueError, tomllib.TOMLDecodeError) as error:
        print(f"handoff-execute: {error}", file=sys.stderr)
        return 2

    session_id = str(uuid.uuid4())
    add_dirs = [bundle, *worktrees[1:]]
    command = build_command(args.claude_bin, settings, session_id, add_dirs)
    log_path = runtime_dir / "worker.log"
    receipt_path = runtime_dir / "worker-receipt.json"
    state_path = runtime_dir / "worker-state.json"
    state = {
        "bundle": os.fspath(bundle),
        "tracker_id": args.tracker_id,
        "worktrees": [os.fspath(path) for path in worktrees],
        "runtime_dir": os.fspath(runtime_dir),
        "log": os.fspath(log_path),
        "receipt": os.fspath(receipt_path),
        "model": settings["model"],
        "model_reasoning_effort": settings["effort"],
        "permission_mode": settings["permission_mode"],
        "timeout_minutes": settings["timeout_minutes"],
        "session_id": session_id,
        "pid": None,
        "status": "dry-run" if args.dry_run else "launching",
        "command": [os.fspath(RECEIPT_SCHEMA) if part.startswith("{") else part for part in command],
    }
    print(json.dumps(state, indent=2))
    if args.dry_run:
        return 0

    runtime_dir.mkdir(parents=True, exist_ok=True)
    write_json(state_path, state)
    result_event: dict | None = None
    try:
        with log_path.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                command,
                cwd=worktrees[0],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                start_new_session=True,
            )
            state.update(pid=process.pid, status="running", started_at=time.time())
            write_json(state_path, state)

            def stop_worker(signum: int, _frame: object) -> None:
                os.killpg(process.pid, signal.SIGTERM)
                state.update(status=f"terminated-by-signal-{signum}")
                write_json(state_path, state)

            signal.signal(signal.SIGTERM, stop_worker)
            signal.signal(signal.SIGINT, stop_worker)

            def enforce_timeout() -> None:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    state.update(status="timed-out")
                    write_json(state_path, state)

            timer = threading.Timer(settings["timeout_minutes"] * 60, enforce_timeout)
            timer.daemon = True
            timer.start()

            if process.stdin is None or process.stdout is None:
                raise RuntimeError("failed to open Claude process pipes")
            process.stdin.write(prompt)
            process.stdin.close()
            for line in process.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                log.write(line)
                log.flush()
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    event = None
                if isinstance(event, dict) and event.get("type") == "result":
                    result_event = event
            exit_code = process.wait()
            timer.cancel()
    except (OSError, RuntimeError) as error:
        state.update(status="launch-failed", error=str(error))
        write_json(state_path, state)
        print(f"handoff-execute: failed to launch worker: {error}", file=sys.stderr)
        return 2

    receipt = extract_receipt(result_event) if result_event else None
    problems = ["no result event in worker output"] if result_event is None else validate_receipt(receipt)
    if receipt is not None:
        write_json(receipt_path, receipt)
    if state["status"] == "running":
        state["status"] = "exited"
    state.update(exit_code=exit_code, finished_at=time.time(), receipt_problems=problems)
    write_json(state_path, state)
    if problems:
        print(f"handoff-execute: receipt invalid: {'; '.join(problems)}", file=sys.stderr)
        return exit_code or 3
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
