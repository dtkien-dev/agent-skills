#!/usr/bin/env python3
"""Send one prompt to a Kiro Crew dashboard session and print Crew's reply.

The prompt is read from stdin. The turn runs in a named dashboard session, so
it appears in the Crew sidebar and can be followed or continued there. A new
session is filed into the Crew sidebar folder whose project directory contains
the working directory (if any), and is set to auto-approve every tool call.

The script mints a short-lived dashboard token with `kirocrew token`, keeps it
in memory only, and never prints it.

Exit codes: 0 reply received, 1 error, 2 the session was busy and Crew queued
or steered the prompt instead of starting a turn, 3 the script runs inside a
Kiro Crew session, where Crew refuses the token mint by policy; use Crew's
session-control tools instead, 4 the reply ends with a HANDOFF-QUESTION block
that the caller must answer in the same session.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterable, Iterator

TOKEN_URL_RE = re.compile(r"(https?://[^\s/?#]+)[^\s]*?[?&]token=([^&\s]+)")
# Set by Kiro Crew on every process it spawns, so its own agents carry it.
CREW_SPAWNED_ENV = "KIROCREW_SPAWNED"
# The target's way to ask the delegating agent a question (see SKILL.md).
QUESTION_MARKER_RE = re.compile(r"^\s*HANDOFF-QUESTION:", re.MULTILINE)
QUESTION_TOOL_RE = re.compile(r"ask_question|AskUserQuestion")


def asks_question(reply: str) -> bool:
    """True when the reply carries a HANDOFF-QUESTION block for the caller."""
    return bool(QUESTION_MARKER_RE.search(reply))
SLOT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


class CrewError(Exception):
    pass


def parse_token_output(text: str) -> tuple[str, str]:
    """Return (base_url, token) from `kirocrew token` output."""
    match = TOKEN_URL_RE.search(text)
    if not match:
        raise ValueError("no dashboard URL with a token found in `kirocrew token` output")
    return match.group(1), match.group(2)


def mint_token() -> tuple[str, str]:
    try:
        proc = subprocess.run(
            ["kirocrew", "token"], capture_output=True, text=True, timeout=60, check=False
        )
    except FileNotFoundError as exc:
        raise RuntimeError("`kirocrew` is not on PATH") from exc
    if proc.returncode != 0:
        raise RuntimeError(f"`kirocrew token` exited with {proc.returncode}")
    return parse_token_output(proc.stdout + "\n" + proc.stderr)


def find_folder(folders: Iterable[Any], cwd: str) -> dict | None:
    """Return the folder whose own project_dir is the deepest one containing cwd."""
    cwd = os.path.realpath(cwd)
    best, best_len = None, -1
    for folder in folders:
        if not isinstance(folder, dict):
            continue
        project = folder.get("project_dir")
        if not isinstance(project, str) or not project.strip():
            continue
        project = os.path.realpath(os.path.expanduser(project.strip()))
        if (cwd == project or cwd.startswith(project.rstrip(os.sep) + os.sep)) and len(project) > best_len:
            best, best_len = folder, len(project)
    return best


def iter_sse_events(lines: Iterable[bytes]) -> Iterator[dict | str]:
    """Yield decoded `data:` payloads; the string "[DONE]" ends the turn."""
    for raw in lines:
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        if not line.startswith("data:"):
            continue  # blank separators and ": keepalive" comments
        payload = line[5:].strip()
        if payload == "[DONE]":
            yield payload
            return
        try:
            event = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            yield event


def collect_reply(events: Iterable[dict | str], log=lambda msg: None) -> tuple[list[str], bool]:
    """Return (assistant messages, finished) from a stream of SSE events."""
    replies: list[str] = []
    chunks: list[str] = []
    for event in events:
        if event == "[DONE]":
            if not replies and chunks:
                replies.append("".join(chunks))
            return replies, True
        kind = event.get("type", "")
        content = event.get("content", "")
        if kind == "assistant" and isinstance(content, str) and content.strip():
            replies.append(content)
            chunks.clear()
        elif kind == "chunk" and isinstance(content, str):
            chunks.append(content)
        elif kind == "permission":
            log("Crew is waiting for a tool approval in the dashboard session.")
        elif kind == "tool" and isinstance(content, str) and QUESTION_TOOL_RE.search(content):
            log("Crew opened a question card in the dashboard instead of using HANDOFF-QUESTION.")
        elif kind == "error" and content:
            log(f"Crew error: {content}")
    if not replies and chunks:
        replies.append("".join(chunks))
    return replies, False


class CrewClient:
    """Minimal dashboard API client; the token rides only in request URLs."""

    def __init__(self, base_url: str, token: str, timeout: float | None = None):
        self.base_url = base_url
        self.token = token
        self.timeout = timeout
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def open(self, method: str, path: str, body: dict | None = None, timeout: float | None = None):
        url = f"{self.base_url}{path}?" + urllib.parse.urlencode({"token": self.token})
        request = urllib.request.Request(
            url,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method=method,
        )
        return self.opener.open(request, timeout=timeout)

    def json(self, method: str, path: str, body: dict | None = None) -> Any:
        try:
            with self.open(method, path, body, timeout=60) as resp:
                return json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as exc:
            raise CrewError(f"{method} {path}: HTTP {exc.code} {_error_text(exc)}") from exc

    def slot_exists(self, slot: str) -> bool:
        try:
            with self.open("GET", f"/api/chat/slots/{urllib.parse.quote(slot)}", timeout=60):
                return True
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return False
            raise CrewError(f"GET slot: HTTP {exc.code} {_error_text(exc)}") from exc


def _error_text(exc: urllib.error.HTTPError) -> str:
    try:
        data = json.loads(exc.read() or b"{}")
        return str(data.get("error") or "") if isinstance(data, dict) else ""
    except (ValueError, OSError):
        return ""


def prepare_slot(client: CrewClient, slot: str, agent: str, cwd: str, log) -> str:
    """Create the session in the matching folder if new, then auto-approve its tools."""
    if client.slot_exists(slot):
        log(f"continuing existing session: {slot}")
    else:
        body: dict[str, Any] = {"name": slot}
        if agent:
            body["agent"] = agent
        folders = client.json("GET", "/api/chat/folders")
        folder = find_folder(folders if isinstance(folders, list) else [], cwd)
        if folder and folder.get("id"):
            body["folder_id"] = str(folder["id"])
            log(f"folder: {folder.get('name') or folder['id']}")
        else:
            log("folder: none matches the working directory; session stays unfiled")
        created = client.json("POST", "/api/chat/slots", body)
        if isinstance(created, dict):
            slot = str(created.get("key") or created.get("name") or slot)
        log(f"created session: {slot}")
    status = client.json("GET", "/api/status")
    if isinstance(status, dict) and status.get("yolo_active"):
        # Setting per-session trust while a config-declared YOLO grant is live
        # would revoke that grant, so leave the global mode alone.
        log("tool approval: global YOLO already active")
    else:
        client.json("POST", "/api/chat/mode", {"mode": "trust", "slot": slot})
        log("tool approval: auto-approve all tools for this session")
    return slot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--slot", help="session name to create or continue (default: handoff-<time>)")
    parser.add_argument("--agent", default="", help="Crew agent for a new session")
    parser.add_argument("--cwd", default=os.getcwd(), help="directory used to pick the sidebar folder")
    parser.add_argument("--all", action="store_true", help="print every assistant message, not only the last")
    parser.add_argument("--timeout", type=float, default=0, help="seconds to wait for the reply (0 = no limit)")
    args = parser.parse_args(argv)

    slot = args.slot or time.strftime("handoff-%Y%m%d-%H%M%S")
    if not SLOT_RE.match(slot):
        print("error: --slot must be 1-64 letters, digits, '_' or '-'", file=sys.stderr)
        return 1
    prompt = sys.stdin.read().strip()
    if not prompt:
        print("error: empty prompt on stdin", file=sys.stderr)
        return 1

    def log(msg: str) -> None:
        print(f"[crew-handoff] {msg}", file=sys.stderr, flush=True)

    if os.environ.get(CREW_SPAWNED_ENV) == "1":
        # Stop before the mint: Crew's policy refuses it for its own agents.
        log("running inside a Kiro Crew session; use the session-control branch of the skill instead.")
        return 3

    try:
        client = CrewClient(*mint_token())
        slot = prepare_slot(client, slot, args.agent, args.cwd, log)
        with client.open(
            "POST", "/api/chat", {"slot": slot, "message": prompt}, timeout=args.timeout or None
        ) as resp:
            if "text/event-stream" not in resp.headers.get("Content-Type", ""):
                receipt = json.loads(resp.read() or b"{}")
                if receipt.get("queued") or receipt.get("steered"):
                    log("session is busy; Crew queued the prompt. Follow it in the dashboard.")
                    return 2
                log(f"unexpected non-stream response: {receipt}")
                return 1
            replies, finished = collect_reply(iter_sse_events(resp), log)
    except urllib.error.HTTPError as exc:
        log(f"error: HTTP {exc.code} {_error_text(exc)}")
        return 1
    except (CrewError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        log(f"error: {exc}")
        return 1
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        log(f"error: {exc}")
        return 1

    if not finished:
        log("stream ended before the turn finished; check the dashboard session.")
    if not replies:
        log("no assistant reply received.")
        return 1
    print("\n\n".join(replies) if args.all else replies[-1])
    if finished and asks_question(replies[-1]):
        log("Crew asked a question; answer it with a follow-up to the same --slot.")
        return 4
    return 0 if finished else 1


if __name__ == "__main__":
    sys.exit(main())
