#!/bin/sh
# Install the Bash guard hooks (kill_guard.py, rm_guard.py) for Claude Code.
#
# Usage:
#   ./install.sh                               # user settings: ~/.claude/settings.json
#   ./install.sh --project                     # project settings: ./.claude/settings.json
#   ./install.sh path/to/settings.json [...]   # only the named settings file(s)
#
# Copies kill_guard.py and rm_guard.py to ~/.claude/hooks/bash-guard/ and adds
# one PreToolUse entry (matcher Bash|PowerShell) running both to each settings file,
# leaving other settings and hooks untouched. An existing settings file is
# first copied to <file>.bak. Rerunning is idempotent.
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=/usr/bin/python3
[ -x "$python" ] || python=$(command -v python3)
target_dir="$HOME/.claude/hooks/bash-guard"

if [ "$#" -eq 0 ]; then
  set -- "$HOME/.claude/settings.json"
elif [ "$#" -eq 1 ] && [ "$1" = "--project" ]; then
  set -- "$(pwd)/.claude/settings.json"
fi

for settings in "$@"; do
  if [ -f "$settings" ] && ! "$python" -c 'import json,sys; json.load(open(sys.argv[1]))' "$settings" 2>/dev/null; then
    echo "error: not valid JSON, left unchanged: $settings" >&2
    exit 1
  fi
done

mkdir -p "$target_dir"
cp "$script_dir/kill_guard.py" "$script_dir/rm_guard.py" "$target_dir/"
echo "installed $target_dir/kill_guard.py and $target_dir/rm_guard.py"

for settings in "$@"; do
  if [ -f "$settings" ]; then
    cp -p "$settings" "$settings.bak"
    echo "backed up $settings to $settings.bak"
  fi
  mkdir -p "$(dirname "$settings")"
  "$python" - "$settings" "$python" "$target_dir" <<'PY'
import json, os, sys
path, python, target_dir = sys.argv[1:4]
data = json.load(open(path)) if os.path.exists(path) else {}
entries = data.setdefault("hooks", {}).setdefault("PreToolUse", [])
present = {h.get("command", "") for e in entries for h in e.get("hooks", [])}
missing = [s for s in ("kill_guard.py", "rm_guard.py") if not any(s in c for c in present)]
if missing:
    entries.append({"matcher": "Bash|PowerShell", "hooks": [
        {"type": "command", "command": f'{python} "{target_dir}/{s}"', "timeout": 10}
        for s in missing]})
with open(path, "w") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write("\n")
PY
  echo "added PreToolUse Bash|PowerShell hooks to $settings"
done
