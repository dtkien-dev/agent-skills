#!/bin/sh
# Install the discuss/plan/execute mode guard as Claude Code hooks.
#
# Usage:
#   ./install.sh                               # user settings: ~/.claude/settings.json
#   ./install.sh --project                     # project settings: ./.claude/settings.json
#   ./install.sh path/to/settings.json [...]   # only the named settings file(s)
#
# Writes ~/.claude/hooks/mode-guard/mode_guard.py and adds its UserPromptSubmit,
# Stop, PostToolUse, and PreToolUse entries to each settings file, leaving other
# settings and hooks untouched. An existing settings file is first copied to
# <file>.bak. Rerunning is idempotent. Restart running Claude Code sessions to
# load the hooks.
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=/usr/bin/python3
[ -x "$python" ] || python=$(command -v python3)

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

for settings in "$@"; do
  if [ -f "$settings" ]; then
    cp -p "$settings" "$settings.bak"
    echo "backed up $settings to $settings.bak"
  fi
  "$python" "$script_dir/mode_guard.py" install --settings "$settings"
done
