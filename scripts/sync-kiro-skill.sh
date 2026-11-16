#!/usr/bin/env bash
#
# sync-kiro-skill.sh — sync the Kiro-native skills under kiro/ in this
# repository into ~/.kiro/crew/skills/kiro-skill/<name>/.
#
# Source of truth: <repo>/kiro/<name>/ and the portable <repo>/skills/<name>/
#                   (this repository; kiro/ wins when both hold the same name)
# Destination:      ~/.kiro/crew/skills/kiro-skill/<name>/
#
# The sync is one-way and source-wins: repository files overwrite their
# destination copies, while destination-only files are left untouched. It
# never touches ~/.kiro/crew/skills/imported/codex/, which is KiroCrew's own
# mirror of imported Codex skills.
#
# Usage:
#   ./scripts/sync-kiro-skill.sh              # sync every skill under kiro/ and skills/
#   ./scripts/sync-kiro-skill.sh discuss plan  # sync only the named skill(s)
#
# Requires: rsync
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$script_dir/.." && pwd)"
src_roots=("$repo_root/kiro" "$repo_root/skills")
dest_root="${KIRO_SKILLS_DEST:-$HOME/.kiro/crew/skills/kiro-skill}"

if ! command -v rsync >/dev/null 2>&1; then
  echo "error: rsync is required but was not found on PATH." >&2
  exit 1
fi

for root in "${src_roots[@]}"; do
  if [ ! -d "$root" ]; then
    echo "error: source directory not found: $root" >&2
    exit 1
  fi
done

is_available() {
  local target="$1" s
  for s in ${available_skills[@]+"${available_skills[@]}"}; do
    [ "$s" = "$target" ] && return 0
  done
  return 1
}

# Discover every skill: a direct child of kiro/ or skills/ containing a
# SKILL.md. Roots are scanned in order, so a kiro/<name> skill wins over a
# portable skills/<name> skill of the same name. Parallel arrays keep the
# script compatible with the Bash 3.2 that ships with macOS.
available_skills=()
available_srcs=()
for root in "${src_roots[@]}"; do
  for dir in "$root"/*/; do
    name="$(basename "$dir")"
    if [ -f "${dir}SKILL.md" ] && ! is_available "$name"; then
      available_skills+=("$name")
      available_srcs+=("${dir%/}")
    fi
  done
done

if [ "${#available_skills[@]}" -eq 0 ]; then
  echo "error: no skill directories with a SKILL.md found under ${src_roots[*]}" >&2
  exit 1
fi

src_for() {
  local target="$1" i
  for i in "${!available_skills[@]}"; do
    if [ "${available_skills[$i]}" = "$target" ]; then
      echo "${available_srcs[$i]}"
      return 0
    fi
  done
  return 1
}

# Resolve the requested skill list, validating all names before copying
# anything — an invalid name must not leave a partially synced selection.
selected_skills=()
if [ "$#" -eq 0 ]; then
  selected_skills=("${available_skills[@]}")
else
  invalid=()
  for name in "$@"; do
    if is_available "$name"; then
      selected_skills+=("$name")
    else
      invalid+=("$name")
    fi
  done
  if [ "${#invalid[@]}" -gt 0 ]; then
    echo "error: unknown skill name(s): ${invalid[*]}" >&2
    echo "available skills: ${available_skills[*]}" >&2
    exit 1
  fi
fi

mkdir -p "$dest_root"

echo "Syncing ${#selected_skills[@]} skill(s) from ${src_roots[*]} to $dest_root"

for name in "${selected_skills[@]}"; do
  src="$(src_for "$name")/"
  dest="$dest_root/$name/"
  mkdir -p "$dest"
  echo "  - $name (${src#"$repo_root"/})"
  # A bundled CLI build left from older sources would otherwise keep running; drop it so the skill rebuilds.
  if [ -d "${dest}cli/target" ]; then rm -rf "${dest}cli/target"; fi
  rsync -a \
    --exclude '.git' \
    --exclude '.serena' \
    --exclude '.DS_Store' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    "$src" "$dest"
done

echo "Done. Verifying no drift for the synced skill(s)..."

drift_found=0
diff_tmp="$(mktemp)"
trap 'rm -f "$diff_tmp"' EXIT

for name in "${selected_skills[@]}"; do
  if ! diff -qr \
      -x '.git' \
      -x '.serena' \
      -x '.DS_Store' \
      -x '__pycache__' \
      -x '*.pyc' \
      "$(src_for "$name")" "$dest_root/$name" >"$diff_tmp" 2>&1; then
    echo "warning: drift detected for '$name':" >&2
    cat "$diff_tmp" >&2
    drift_found=1
  fi
done

if [ "$drift_found" -ne 0 ]; then
  echo "Sync completed with drift warnings above — inspect before trusting the mirror." >&2
  exit 2
fi

echo "All synced skills verified identical to the repository source."
