#!/usr/bin/env bash
# Visual QA and the PDF leave-behinds for a deck folder.
#   1. Prints the light HTML deck to <date>-langfuse-foundations-deck{-es}.pdf in the deck folder
#      (the print stylesheet gives one 16:9 page per slide, light palette).
#   2. Rasterizes the PDF and builds contact sheets (6 slides per sheet) to look at.
#   3. Screenshots the dark HTML deck in presentation mode for the slide ids given (default: title loop).
# usage: qa_render.sh <deck folder> [--lang en|es|en,es] [slide-id ...]
# English only by default. --lang es renders the Spanish edition instead, --lang en,es both.
# Needs Chrome (or set CHROME), pdftoppm (Poppler), and uv or a Python with Pillow for the sheets.
# Output images go to $QA_OUT (default: $TMPDIR/langfuse-academy-deck-qa); the script prints every path.
# The script waits for each Chrome call to exit instead of sleeping a fixed time, so a six-slide deck takes
# about two seconds end to end and the 25-slide Academy deck about three per language. Page images are
# rasterized in parallel, alongside the dark screenshots.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DECK="$(cd "${1:?usage: qa_render.sh <deck folder> [--lang en|es|en,es] [slide-id ...]}" && pwd)"
shift
LANGS="en"
IDS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --lang) LANGS="${2:?--lang needs en, es, or en,es}"; shift 2 ;;
    --lang=*) LANGS="${1#--lang=}"; shift ;;
    *) IDS+=("$1"); shift ;;
  esac
done
[ ${#IDS[@]} -eq 0 ] && IDS=(title loop)
for l in ${LANGS//,/ }; do
  case "$l" in en|es) ;; *) echo "--lang: en, es, or en,es (got '$LANGS')" >&2; exit 2 ;; esac
done
OUT="${QA_OUT:-${TMPDIR:-/tmp}/langfuse-academy-deck-qa}"
mkdir -p "$OUT"
PROFILE="$OUT/chrome-profile"

CHROME="${CHROME:-}"
for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "$(command -v google-chrome 2>/dev/null)" "$(command -v chromium 2>/dev/null)" "$(command -v chromium-browser 2>/dev/null)"; do
  [ -z "$CHROME" ] && [ -n "$c" ] && [ -x "$c" ] && CHROME="$c"
done
[ -n "$CHROME" ] && [ -x "$CHROME" ] || { echo "no Chrome found${CHROME:+ at $CHROME}; set CHROME=<path>. Visual QA skipped."; exit 2; }

# chrome_to <expected output file> <chrome args...>
# Chrome normally writes the file and exits within a second, so wait for the exit. Headless Chrome has been
# seen writing its file and then never exiting: once the file exists and its size has not changed for a
# second, stop waiting and kill it. Hard ceiling 60 s.
chrome_to() {
  local target="$1"; shift
  rm -f "$target"
  "$CHROME" --headless=new --disable-gpu --no-first-run --user-data-dir="$PROFILE" --hide-scrollbars --virtual-time-budget=8000 "$@" >/dev/null 2>&1 &
  local pid=$! last=-1 stable=0
  for _ in $(seq 1 600); do
    kill -0 "$pid" 2>/dev/null || break
    if [ -s "$target" ]; then
      local size; size=$(stat -f%z "$target" 2>/dev/null || stat -c%s "$target" 2>/dev/null || echo 0)
      if [ "$size" = "$last" ]; then stable=$((stable + 1)); [ "$stable" -ge 10 ] && break; else stable=0; fi
      last=$size
    fi
    sleep 0.1
  done
  { kill "$pid"; wait "$pid"; } 2>/dev/null   # reap before anything else, or bash prints "Terminated" for the job
  pkill -f "$PROFILE" 2>/dev/null
  [ -s "$target" ]
}

sheets() {  # sheets <png dir> <prefix>
  if command -v uv >/dev/null; then
    uv run --quiet --with pillow python "$HERE/contact_sheet.py" "$1" "$2"
  elif python3 -c "import PIL" 2>/dev/null; then
    python3 "$HERE/contact_sheet.py" "$1" "$2"
  else
    echo "  no Pillow: open the page images in $1 directly"
  fi
}

# raster_sheets <pdf> <png dir> <page count>
# pdftoppm renders pages one after another on one core, so split the pages into up to four ranges and run one
# pdftoppm per range. Page images are named by page number either way, so the output is the same files.
raster_sheets() {
  local pdf="$1" dir="$2" n="$3" jobs cpus per first last pids=()
  cpus="$(sysctl -n hw.ncpu 2>/dev/null || nproc 2>/dev/null || echo 1)"
  jobs=$(( cpus < 4 ? cpus : 4 )); [ "$n" -lt "$jobs" ] && jobs="$n"; [ "$jobs" -lt 1 ] && jobs=1
  if [ "$n" -lt 2 ] || [ "$jobs" -eq 1 ]; then
    pdftoppm -r 50 -png "$pdf" "$dir/p" || return 1
  else
    per=$(( (n + jobs - 1) / jobs ))
    for (( first = 1; first <= n; first += per )); do
      last=$(( first + per - 1 )); [ "$last" -gt "$n" ] && last="$n"
      pdftoppm -r 50 -png -f "$first" -l "$last" "$pdf" "$dir/p" & pids+=($!)
    done
    local rc=0; for p in "${pids[@]}"; do wait "$p" || rc=1; done
    [ "$rc" -eq 0 ] || return 1
  fi
  sheets "$dir" "$dir/sheet"
}

# The light HTML files for the languages asked for: the Spanish edition ends in -es-light.html.
lights=()
for l in ${LANGS//,/ }; do
  for f in "$DECK"/*-light.html; do
    [ -e "$f" ] || continue
    case "$f" in
      *-es-light.html) [ "$l" = es ] && lights+=("$f") ;;
      *) [ "$l" = en ] && lights+=("$f") ;;
    esac
  done
done
[ ${#lights[@]} -eq 0 ] && { echo "no light HTML for --lang $LANGS in $DECK: run build.sh with the same --lang first"; exit 2; }

status=0
for light in "${lights[@]}"; do
  name="$(basename "$light" -light.html)"
  pdf="$DECK/$name.pdf"
  pages="$OUT/$name"; rm -rf "$pages"; mkdir -p "$pages"
  raster=""
  if chrome_to "$pdf" --no-pdf-header-footer --print-to-pdf="$pdf" "file://$light"; then
    n="$(pdfinfo "$pdf" 2>/dev/null | awk '/^Pages/ {print $2}')"
    echo "$name.pdf: $n pages -> $pdf"
    # Rasterizing is the slowest step, so it runs in the background while Chrome takes the dark screenshots.
    raster_sheets "$pdf" "$pages" "${n:-0}" > "$pages.log" 2>&1 &
    raster=$!
  else
    echo "$name: PDF print failed"; status=1
  fi
  dark="$DECK/$name-dark.html"
  for id in "${IDS[@]}"; do
    shot="$OUT/$name-dark-$id.png"
    chrome_to "$shot" --window-size=1440,860 --screenshot="$shot" "file://$dark#$id" && echo "  dark $id -> $shot" || { echo "  dark $id: screenshot failed"; status=1; }
  done
  if [ -n "$raster" ]; then
    wait "$raster" || { echo "  $name: page images failed"; status=1; }
    cat "$pages.log"; rm -f "$pages.log"
  fi
done
exit $status
