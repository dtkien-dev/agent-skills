#!/bin/sh
# Install the desktop-session-id Claude Code mod.
#
# Usage:
#   ./install.sh                               # user settings: ~/.claude/settings.json
#   ./install.sh path/to/settings.json         # another user-level settings file
#
# Copies mod/ to ~/.claude/mods/desktop-session-id/ and appends that folder to
# env.CLAUDE_CODE_PLUGIN_DIRS in the settings file, leaving other settings
# untouched. An existing settings file is first copied to <file>.bak.
# Rerunning is idempotent.
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=/usr/bin/python3
[ -x "$python" ] || python=$(command -v python3)
target="$HOME/.claude/mods/desktop-session-id"
settings=${1:-"$HOME/.claude/settings.json"}

if [ -f "$settings" ] && ! "$python" -c 'import json,sys; json.load(open(sys.argv[1]))' "$settings" 2>/dev/null; then
  echo "error: not valid JSON, left unchanged: $settings" >&2
  exit 1
fi

rm -rf "$target"
mkdir -p "$(dirname "$target")"
cp -R "$script_dir/mod" "$target"
echo "installed $target"

if [ -f "$settings" ]; then
  cp -p "$settings" "$settings.bak"
  echo "backed up $settings to $settings.bak"
fi
mkdir -p "$(dirname "$settings")"
"$python" - "$settings" "$target" <<'PY'
import json, os, sys
path, folder = sys.argv[1], sys.argv[2]
data = json.load(open(path)) if os.path.exists(path) else {}
env = data.setdefault("env", {})
dirs = [d for d in env.get("CLAUDE_CODE_PLUGIN_DIRS", "").split(os.pathsep) if d]
if folder not in dirs:
    dirs.append(folder)
env["CLAUDE_CODE_PLUGIN_DIRS"] = os.pathsep.join(dirs)
with open(path, "w") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write("\n")
PY
echo "set env.CLAUDE_CODE_PLUGIN_DIRS in $settings"
