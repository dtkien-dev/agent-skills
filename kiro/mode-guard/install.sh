#!/bin/sh
# Install the discuss/plan/execute mode guard as kiro-cli agent hooks.
#
# Usage:
#   ./install.sh                    # Kiro CLI default agent, when it exists
#   ./install.sh path/to/agent.json # only the named agent file(s)
#
# Writes ~/.kiro/hooks/mode-guard/mode_guard.py and ~/.kiro/hooks/mode-guard-*.sh.
# Kiro Crew auto-imports those wrappers into kirocrew.json on its next agent
# rebuild (for example a gateway restart), so kirocrew.json is not edited here.
# Each named agent file gets the wrappers appended to its existing hooks; without
# arguments and without ~/.kiro/agents/default.json, only the hook files are
# written. Rerunning is idempotent.
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=/usr/bin/python3
[ -x "$python" ] || python=$(command -v python3)

if [ "$#" -eq 0 ]; then
  default_agent="$HOME/.kiro/agents/default.json"
  if [ -f "$default_agent" ]; then
    set -- "$default_agent"
  else
    echo "note: $default_agent not found; installing the hook files only (Kiro Crew imports them)." >&2
    echo "      For Kiro CLI, rerun with the agent file to hook: $0 path/to/agent.json" >&2
  fi
fi

for agent in "$@"; do
  if [ ! -f "$agent" ]; then
    echo "error: agent file not found: $agent" >&2
    exit 1
  fi
done

for agent in "$@"; do
  set -- "$@" --agent "$agent"
  shift
done

exec "$python" "$script_dir/mode_guard.py" install "$@"
