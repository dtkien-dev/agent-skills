#!/usr/bin/env python3
"""Run a Maestro flow with secrets from a dotenv file, never exposing their values.

Usage: run_maestro_flow.py <secrets.env> <KEY[,KEY...]> <flow.yaml> [maestro args...]

The named keys are passed to `maestro test` only through the child environment.
Every occurrence of a loaded value in Maestro's output is replaced with
<redacted:KEY> before the output is printed. Maestro writes typed values in clear
text to its debug output, so that output goes to a temporary directory that is
deleted when the run ends.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def load(path, wanted):
    found = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name.startswith("export "):
            name = name[len("export "):].strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if name in wanted:
            found[name] = value
    return found


def main(argv):
    if len(argv) < 4:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    secrets_file, keys, flow, extra = argv[1], argv[2].split(","), argv[3], argv[4:]
    bad = [k for k in keys if not k.startswith("MAESTRO_")]
    if bad:
        print("keys must carry the MAESTRO_ prefix: " + ", ".join(bad), file=sys.stderr)
        return 2
    secrets = load(secrets_file, set(keys))
    missing = [k for k in keys if not secrets.get(k)]
    if missing:
        print("missing or empty keys: " + ", ".join(missing), file=sys.stderr)
        return 2
    maestro = os.environ.get("MAESTRO_BIN", "maestro")
    debug_dir = tempfile.mkdtemp(prefix="maestro-debug-")
    try:
        proc = subprocess.run(
            [maestro, "test", "--debug-output", debug_dir, *extra, flow],
            env={**os.environ, **secrets},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
    finally:
        shutil.rmtree(debug_dir, ignore_errors=True)
    out = proc.stdout
    for name, value in sorted(secrets.items(), key=lambda kv: -len(kv[1])):
        out = out.replace(value, f"<redacted:{name}>")
    sys.stdout.write(out)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv))
