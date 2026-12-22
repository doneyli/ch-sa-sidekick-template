#!/usr/bin/env bash
# Build the deck variants from the content files in a deck folder, then run the content and fit checks.
#   Per language: light and dark, as HTML and as .pptx. English (deck.json) only by default;
#   --lang es builds the Spanish edition (deck.es.json) instead, --lang en,es both.
#   --presenter "Name · Role" puts that name on the title slide for this build, without editing the content file.
# usage: build.sh <deck folder> [--html-only] [--lang en|es|en,es] [--presenter "Name · Role"]
# pptxgenjs is installed once into a cache folder (override with LANGFUSE_DECK_CACHE); nothing global.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DECK="${1:?usage: build.sh <deck folder> [--html-only] [--lang en|es|en,es] [--presenter \"Name · Role\"]}"
shift
LANGS="en"
prev=""
for a in "$@"; do [ "$prev" = "--lang" ] && LANGS="$a"; prev="$a"; done
CACHE="${LANGFUSE_DECK_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/langfuse-academy-deck}"
if [ ! -d "$CACHE/node_modules/pptxgenjs" ]; then
  mkdir -p "$CACHE"
  npm install --prefix "$CACHE" --no-audit --no-fund --silent pptxgenjs@3.12.0
fi
NODE_PATH="$CACHE/node_modules" node "$HERE/build.js" --dir "$DECK" "$@"
python3 "$HERE/check_deck.py" "$DECK" --lang "$LANGS"
# a deck with source pins: every visible field still has a source after the edit (no network; quotes are checked by
# `academy_sync.py pins`)
if [ -f "$DECK/deck.sources.json" ]; then python3 "$HERE/academy_sync.py" pins --dir "$DECK" --offline; fi
case " $* " in
  *" --html-only "*) ;;
  *)
    # only the .pptx files just built: the Spanish edition's end in -es-light.pptx / -es-dark.pptx
    pptx=()
    for l in ${LANGS//,/ }; do
      if [ "$l" = es ]; then
        while IFS= read -r f; do pptx+=("$f"); done < <(find "$DECK" -maxdepth 1 \( -name '*-es-light.pptx' -o -name '*-es-dark.pptx' \) | sort)
      else
        while IFS= read -r f; do pptx+=("$f"); done < <(find "$DECK" -maxdepth 1 -name '*.pptx' ! -name '*-es-light.pptx' ! -name '*-es-dark.pptx' | sort)
      fi
    done
    [ ${#pptx[@]} -gt 0 ] && python3 "$HERE/pptx_fit.py" "${pptx[@]}"
    ;;
esac
