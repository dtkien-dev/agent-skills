#!/bin/sh
# Install the Claude Code status line.
#
# Usage:
#   ./install.sh                               # user settings: ~/.claude/settings.json
#   ./install.sh --project                     # project settings: ./.claude/settings.json
#   ./install.sh path/to/settings.json [...]   # only the named settings file(s)
#
# Copies statusline.py to ~/.claude/statusline/statusline.py and sets the
# statusLine key in each settings file, leaving other settings untouched. An
# existing settings file is first copied to <file>.bak. Rerunning is idempotent.
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=/usr/bin/python3
[ -x "$python" ] || python=$(command -v python3)
target="$HOME/.claude/statusline/statusline.py"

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

mkdir -p "$(dirname "$target")"
cp "$script_dir/statusline.py" "$target"
echo "installed $target"

for settings in "$@"; do
  if [ -f "$settings" ]; then
    cp -p "$settings" "$settings.bak"
    echo "backed up $settings to $settings.bak"
  fi
  mkdir -p "$(dirname "$settings")"
  "$python" - "$settings" "$python $target" <<'PY'
import json, os, sys
path, command = sys.argv[1], sys.argv[2]
data = json.load(open(path)) if os.path.exists(path) else {}
data["statusLine"] = {"type": "command", "command": command}
with open(path, "w") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write("\n")
PY
  echo "set statusLine in $settings"
done
