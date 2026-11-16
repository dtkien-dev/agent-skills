#!/bin/sh
# Install the Jev Claude Code mods (jev-find, jev-skill-picker, jev-logs, jev-next, jev-test).
#
# Usage:
#   ./install.sh                                  # every mod, ~/.claude/settings.json
#   ./install.sh --only jev-find,jev-next         # a subset
#   ./install.sh --settings path/to/settings.json # another user-level settings file
#   ./install.sh --uninstall [--only ...]         # remove them again
#
# Copies each mods/<name>/ to ~/.claude/mods/<name>/ and appends that folder to
# env.CLAUDE_CODE_PLUGIN_DIRS, leaving other settings untouched. Stores
# TYPESAFE_API_KEY in the same env block: taken from the environment, else
# asked for with hidden input; never printed. An existing settings file is
# first copied to <file>.bak. Rerunning is idempotent.
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=/usr/bin/python3
[ -x "$python" ] || python=$(command -v python3) || { echo "error: python3 is required" >&2; exit 1; }
mods_root="$HOME/.claude/mods"
settings="$HOME/.claude/settings.json"
names="jev-find jev-skill-picker jev-logs jev-next jev-test"
uninstall=0

while [ $# -gt 0 ]; do
  case "$1" in
    --only) names=$(printf '%s' "${2:?--only needs a comma-separated list}" | tr ',' ' '); shift ;;
    --settings) settings=${2:?--settings needs a path}; shift ;;
    --uninstall) uninstall=1 ;;
    -h|--help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "error: unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

for name in $names; do
  [ -d "$script_dir/mods/$name" ] || { echo "error: no mod named $name in $script_dir/mods" >&2; exit 2; }
done

if [ -f "$settings" ] && ! "$python" -c 'import json,sys; json.load(open(sys.argv[1]))' "$settings" 2>/dev/null; then
  echo "error: not valid JSON, left unchanged: $settings" >&2
  exit 1
fi

key=""
if [ "$uninstall" = 0 ] && ! "$python" -c 'import json,os,sys; p=sys.argv[1]; sys.exit(0 if os.path.exists(p) and json.load(open(p)).get("env",{}).get("TYPESAFE_API_KEY") else 1)' "$settings"; then
  if [ -n "${TYPESAFE_API_KEY:-}" ]; then
    key=$TYPESAFE_API_KEY
  elif [ -t 0 ]; then
    printf 'TypeSafe API key (input hidden, Enter to skip): '
    stty -echo; read -r key || true; stty echo; echo
  fi
  [ -n "$key" ] || echo "warning: no TYPESAFE_API_KEY; the mods load but skip their Jev calls until it is set" >&2
fi

for name in $names; do
  target="$mods_root/$name"
  rm -rf "$target"
  if [ "$uninstall" = 0 ]; then
    mkdir -p "$mods_root"
    cp -R "$script_dir/mods/$name" "$target"
    echo "installed $target"
  else
    echo "removed $target"
  fi
done

if [ -f "$settings" ]; then
  cp -p "$settings" "$settings.bak"
  echo "backed up $settings to $settings.bak"
fi
mkdir -p "$(dirname "$settings")"
# The key reaches python through the environment, never through argv.
JEV_KEY=$key "$python" - "$settings" "$uninstall" "$mods_root" $names <<'PY'
import json, os, sys
path, uninstall, root, *names = sys.argv[1:]
data = json.load(open(path)) if os.path.exists(path) else {}
env = data.setdefault("env", {})
dirs = [d for d in env.get("CLAUDE_CODE_PLUGIN_DIRS", "").split(os.pathsep) if d]
for name in names:
    folder = os.path.join(root, name)
    if uninstall == "1":
        dirs = [d for d in dirs if d != folder]
    elif folder not in dirs:
        dirs.append(folder)
if dirs:
    env["CLAUDE_CODE_PLUGIN_DIRS"] = os.pathsep.join(dirs)
else:
    env.pop("CLAUDE_CODE_PLUGIN_DIRS", None)
if os.environ.get("JEV_KEY"):
    env["TYPESAFE_API_KEY"] = os.environ["JEV_KEY"]
with open(path, "w") as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write("\n")
PY
echo "updated env.CLAUDE_CODE_PLUGIN_DIRS in $settings"
[ "$uninstall" = 1 ] || echo "start a new Claude Code session to load the mods"
