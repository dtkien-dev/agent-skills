#!/usr/bin/env python3
"""Print only the key names of a dotenv or JSON secrets file; never print values."""

import json
import sys
from pathlib import Path


def dotenv_keys(text):
    keys = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name = line.split("=", 1)[0].strip()
        if name.startswith("export "):
            name = name[len("export "):].strip()
        if name:
            keys.append(name)
    return keys


def main():
    if len(sys.argv) != 2:
        print("usage: list_secret_keys.py <absolute-secrets-file>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"missing: {path}", file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    keys = sorted(data) if isinstance(data, dict) else dotenv_keys(text)
    for key in keys:
        print(key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
