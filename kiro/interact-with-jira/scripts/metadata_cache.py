#!/usr/bin/env python3
"""Resolve and validate the per-machine Jira site metadata cache (never stored in a repository)."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
TOP_LEVEL = ("site", "retrievedAt", "issueTypes", "statuses", "projects", "boards", "issueLinkTypes")


def cache_root() -> Path:
    return Path(os.environ.get("JIRA_METADATA_DIR") or Path.home() / ".jira-metadata").expanduser()


def site_dir(host: str) -> Path:
    host = host.strip().lower().removeprefix("https://").rstrip("/")
    if not HOST_RE.match(host):
        raise ValueError(f"invalid site host: {host!r}")
    return cache_root() / host


def validate(path: Path, host: str) -> list[str]:
    if not path.is_file():
        return [f"missing snapshot: {path}"]
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        return [f"unreadable snapshot: {error}"]
    errors = [f"missing key: {key}" for key in TOP_LEVEL if key not in data]
    if errors:
        return errors
    if data["site"].rstrip("/") != f"https://{host}":
        errors.append(f"site {data['site']!r} does not match {host!r}")
    issue_types, statuses = data["issueTypes"], data["statuses"]
    for project in data["projects"]:
        key = project.get("key", "?")
        for type_id, status_ids in project.get("workTypes", {}).items():
            if type_id not in issue_types:
                errors.append(f"project {key}: unknown issue type {type_id}")
            errors.extend(
                f"project {key}: unknown status {status_id}"
                for status_id in status_ids
                if status_id not in statuses
            )
    project_keys = {project.get("key") for project in data["projects"]}
    errors.extend(
        f"board {board.get('id')}: unknown project {board['projectKey']}"
        for board in data["boards"]
        if board.get("projectKey") and board["projectKey"] not in project_keys
    )
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("path", "validate"):
        print("usage: metadata_cache.py path|validate <site-host>", file=sys.stderr)
        return 2
    try:
        directory = site_dir(argv[2])
    except ValueError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    if argv[1] == "path":
        print(directory)
        return 0
    errors = validate(directory / "metadata.json", directory.name)
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if not errors:
        print(f"Valid snapshot: {directory / 'metadata.json'}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
