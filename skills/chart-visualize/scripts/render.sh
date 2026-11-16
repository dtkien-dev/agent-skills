#!/bin/sh
# Render a Mermaid file to PNG/SVG/PDF with Mermaid CLI.
# Usage: render.sh <input.mmd> [output.png|output.svg|output.pdf]
set -eu

if [ $# -lt 1 ] || [ $# -gt 2 ]; then
  echo "usage: render.sh <input.mmd> [output.png|output.svg|output.pdf]" >&2
  exit 2
fi
in=$1
[ -f "$in" ] || { echo "error: input not found: $in" >&2; exit 2; }
out=${2:-${in%.*}.png}
case $out in
  *.png) scale="-s 2" ;;
  *.svg|*.pdf) scale="" ;;
  *) echo "error: output must end in .png, .svg, or .pdf" >&2; exit 2 ;;
esac

if command -v mmdc >/dev/null 2>&1; then
  set -- mmdc
elif command -v npx >/dev/null 2>&1; then
  set -- npx -y @mermaid-js/mermaid-cli
else
  echo "error: need Node.js (npx) or mmdc on PATH" >&2
  exit 3
fi

cfg=$(mktemp)
log=$(mktemp)
trap 'rm -f "$cfg" "$log"' EXIT
printf '{"args":["--no-sandbox","--disable-setuid-sandbox"]}\n' > "$cfg"

render() {
  rm -f "$out"
  # shellcheck disable=SC2086
  "$@" -q -i "$in" -o "$out" -t "${MMDC_THEME:-default}" -b "${MMDC_BG:-white}" $scale -p "$cfg" > "$log" 2>&1
}

if ! render "$@"; then
  # First run on a machine: Puppeteer's headless browser is not downloaded yet.
  ver=$(sed -n 's/.*Could not find chrome-headless-shell (ver\. \([0-9.]*\)).*/\1/p' "$log" | head -n 1)
  if [ -n "$ver" ]; then
    echo "installing chrome-headless-shell@$ver (one-time download)..." >&2
    npx -y @puppeteer/browsers install "chrome-headless-shell@$ver" \
      --path "${PUPPETEER_CACHE_DIR:-$HOME/.cache/puppeteer}" >&2
    render "$@" || { grep -v -e '^npm notice' -e '^ *at ' -e 'intercept\.invalid' "$log" >&2; exit 1; }
  else
    grep -v -e '^npm notice' -e '^ *at ' -e 'intercept\.invalid' "$log" >&2
    exit 1
  fi
fi

[ -s "$out" ] || { echo "error: renderer produced no output: $out" >&2; exit 1; }
echo "OK $out $(wc -c < "$out" | tr -d ' ')"
