#!/bin/sh
# Install the post-compaction skill re-read reminder as a Claude Code hook.
#
# Usage:
#   ./install.sh                               # user settings: ~/.claude/settings.json
#   ./install.sh --project                     # project settings: ./.claude/settings.json
#   ./install.sh path/to/settings.json [...]   # only the named settings file(s)
#
# Copies skill_reread.py to ~/.claude/hooks/skill-reread/skill_reread.py and adds
# its UserPromptSubmit entry to each settings file, leaving other settings and
# hooks untouched. An existing settings file is first copied to <file>.bak.
# Rerunning is idempotent. Restart running Claude Code sessions to load the hook.
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=/usr/bin/python3
[ -x "$python" ] || python=$(command -v python3)
target="$HOME/.claude/hooks/skill-reread/skill_reread.py"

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
cp "$script_dir/skill_reread.py" "$target"
echo "installed $target"

for settings in "$@"; do
  if [ -f "$settings" ]; then
    cp -p "$settings" "$settings.bak"
    echo "backed up $settings to $settings.bak"
  fi
  mkdir -p "$(dirname "$settings")"
  "$python" - "$settings" "$python \"$target\"" <<'PY'
import json, os, sys
path, command = sys.argv[1], sys.argv[2]
data = json.load(open(path)) if os.path.exists(path) else {}
entries = data.setdefault("hooks", {}).setdefault("UserPromptSubmit", [])
if not any("skill_reread.py" in h.get("command", "") for e in entries for h in e.get("hooks", [])):
    entries.append({"hooks": [{"type": "command", "command": command, "timeout": 10}]})
with open(path, "w") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write("\n")
PY
  echo "added UserPromptSubmit hook to $settings"
done
