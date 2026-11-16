#!/usr/bin/env python3
"""Launch an independent kiro-cli worker (Auto model) for an accepted execution record."""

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


SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = SKILL_ROOT / "config" / "worker.toml"
RECEIPT_SCHEMA = SKILL_ROOT / "references" / "worker-receipt.schema.json"
REQUIRED_MODEL = "auto"
RECEIPT_STATUSES = {"implemented", "blocked", "incomplete", "failed"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Launch a kiro-cli worker for one exact bundle.")
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--tracker-id", required=True)
    parser.add_argument("--worktree", required=True, type=Path)
    parser.add_argument("--extra-worktree", action="append", default=[], type=Path)
    parser.add_argument("--runtime-dir", required=True, type=Path)
    parser.add_argument("--execute-skill", required=True, type=Path)
    parser.add_argument("--constraints-file", type=Path)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--kiro-bin", default="kiro-cli")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def existing_directory(path: Path, label: str) -> Path:
    resolved = path.expanduser().resolve()
    if not resolved.is_dir():
        raise ValueError(f"{label} is not a readable directory: {resolved}")
    return resolved


def existing_file(path: Path, label: str) -> Path:
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise ValueError(f"{label} is not a readable file: {resolved}")
    return resolved


def load_settings(config_path: Path) -> dict:
    with config_path.expanduser().resolve().open("rb") as handle:
        data = tomllib.load(handle)
    settings = {
        "model": data.get("model"),
        "trusted_tools": data.get("trusted_tools"),
        "timeout_minutes": data.get("timeout_minutes", 240),
    }
    if settings["model"] != REQUIRED_MODEL:
        raise ValueError(f"worker model must be {REQUIRED_MODEL!r}, got {settings['model']!r}")
    tools = settings["trusted_tools"]
    if not isinstance(tools, list) or not tools or not all(isinstance(t, str) and t for t in tools):
        raise ValueError(f"trusted_tools must be a non-empty list of tool names: {tools!r}")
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
    return existing_file(path, "constraints file").read_text(encoding="utf-8")


def worker_prompt(bundle: Path, tracker_id: str, worktrees: list[Path], execute_skill: Path, constraints: str) -> str:
    worktree_lines = "\n".join(f"- Dedicated implementation worktree: {path}" for path in worktrees)
    schema = RECEIPT_SCHEMA.read_text(encoding="utf-8")
    return f"""Invoke $kiro-execute, not $kiro-handoff-execute. Its entrypoint is {execute_skill}; read it and every reference it requires.

Adopt and execute only this exact workflow-record version 4 bundle:
- Canonical bundle root: {bundle}
- Tracker ID: {tracker_id}
{worktree_lines}

You are the sole writer of the execution bundle and implementation worktrees for this bounded worker interval. Read the complete kiro-execute skill, every required reference, every manifest file, repository instructions, and the full accepted record before mutation. Implement the entire authorized scope, update the original bundle transactionally, create only authorized local incremental commits, and run required verification. Reuse the recorded dedicated worktrees; do not create worktrees elsewhere or edit the user's existing checkout.

Do not invoke $kiro-handoff-execute, use spawn_run, spawn_sub_agents, or any other subagent or delegation tool; execute every phase sequentially yourself. Do not create another plan or execution bundle. Do not push, deploy, merge, rewrite history, perform destructive or external mutations, broaden scope, or modify unrelated user work unless the record and current authorization explicitly permit the exact action. This session is non-interactive: if a required approval, tool, or user decision is unavailable, stop affected work, record it, and report it in the receipt.

Before handoff, complete the full kiro-execute quality workflow, including its required $kiro-simplify pass. Apply and commit verified simplify fixes when authorized, run the affected checks again, and record the simplify results and residual risks in the execution bundle. The controlling parent session will independently reconcile your work and run a second $kiro-simplify acceptance pass; do not defer your own quality gate to it.

Additional parent constraints:
{constraints}

Before returning, reconcile all workflow-action markers. Your final message must be exactly one JSON object matching this schema, with no prose or code fence:
{schema}
Report actual incomplete work, blockers, failed checks, and risks; do not claim completion from process success alone.
"""


def build_command(kiro_bin: str, settings: dict) -> list[str]:
    return [
        kiro_bin,
        "chat",
        "--no-interactive",
        "--model",
        settings["model"],
        f"--trust-tools={','.join(settings['trusted_tools'])}",
        "--output-format",
        "stream-json",
    ]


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


def extract_receipt(finished: dict) -> tuple[object, list[str]]:
    """Parse the receipt from a runFinished event's data.

    finalText holds all assistant text of the run, so the receipt is the JSON
    object that ends the text (optionally inside a closing code fence).
    """
    problems = []
    if finished.get("finalTextTruncated"):
        problems.append("final text was truncated")
    text = (finished.get("finalText") or "").rstrip().removesuffix("```").rstrip()
    decoder = json.JSONDecoder()
    start = text.rfind("{")
    while start != -1:
        try:
            receipt, end = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            pass
        else:
            if end == len(text):
                return receipt, problems
        start = text.rfind("{", 0, start)
    return None, problems + ["final text does not end with a JSON object"]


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
        execute_skill = existing_file(args.execute_skill, "kiro-execute SKILL.md")
        runtime_dir = args.runtime_dir.expanduser().resolve()
        validate_runtime(runtime_dir, [bundle, *worktrees])
        settings = load_settings(args.config)
        prompt = worker_prompt(
            bundle, args.tracker_id, worktrees, execute_skill, constraints_text(args.constraints_file)
        )
    except (OSError, ValueError, tomllib.TOMLDecodeError) as error:
        print(f"kiro-handoff-execute: {error}", file=sys.stderr)
        return 2

    command = build_command(args.kiro_bin, settings)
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
        "resolved_model": "auto (unresolved)",
        "trusted_tools": settings["trusted_tools"],
        "timeout_minutes": settings["timeout_minutes"],
        "session_id": None,
        "pid": None,
        "status": "dry-run" if args.dry_run else "launching",
        "command": command + ["<prompt>"],
    }
    print(json.dumps(state, indent=2))
    if args.dry_run:
        return 0

    runtime_dir.mkdir(parents=True, exist_ok=True)
    write_json(state_path, state)
    finished: dict | None = None
    try:
        with log_path.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                command + [prompt],
                cwd=worktrees[0],
                stdin=subprocess.DEVNULL,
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

            def enforce_timeout() -> None:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    state.update(status="timed-out")
                    write_json(state_path, state)

            signal.signal(signal.SIGTERM, stop_worker)
            signal.signal(signal.SIGINT, stop_worker)
            timer = threading.Timer(settings["timeout_minutes"] * 60, enforce_timeout)
            timer.daemon = True
            timer.start()
            if process.stdout is None:
                raise RuntimeError("failed to open kiro-cli output pipe")
            for line in process.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                log.write(line)
                log.flush()
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(event, dict) or not isinstance(event.get("data"), dict):
                    continue
                session_id = event["data"].get("sessionId")
                if session_id and state["session_id"] is None:
                    state["session_id"] = session_id
                    write_json(state_path, state)
                if event.get("type") == "runFinished":
                    finished = event["data"]
            exit_code = process.wait()
            timer.cancel()
    except (OSError, RuntimeError) as error:
        state.update(status="launch-failed", error=str(error))
        write_json(state_path, state)
        print(f"kiro-handoff-execute: failed to launch worker: {error}", file=sys.stderr)
        return 2

    receipt, problems = (None, ["no runFinished event in worker output"])
    if finished is not None:
        receipt, problems = extract_receipt(finished)
        if finished.get("status") != "success":
            problems.append(f"run status: {finished.get('status')!r}")
        if receipt is not None:
            problems += validate_receipt(receipt)
            write_json(receipt_path, receipt)
    if state["status"] == "running":
        state["status"] = "exited"
    state.update(exit_code=exit_code, finished_at=time.time(), receipt_problems=problems)
    write_json(state_path, state)
    if problems:
        print(f"kiro-handoff-execute: receipt invalid: {'; '.join(problems)}", file=sys.stderr)
        return exit_code or 3
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
