#!/usr/bin/env bash
# Build the claude.ai upload zip for the langfuse-pov skill.
#
# The zip holds this skill folder plus, in deck-builder/, a copy of the langfuse-academy-deck builder (its scripts
# and brand assets, unmodified) and the loop's stage tiles from the Academy deck, so the kickoff deck renders
# without the repo. render_deck.py prefers deck-builder/ when it is present. Rebuild after any change to this
# skill or to the deck builder.
#
# usage: package_skill.sh [output.zip]      default: .claude/skills/langfuse-pov.zip (gitignored)
# Exit codes: 0 ok, 1 frontmatter over the Agent Skills limits, 2 missing repo pieces.
set -euo pipefail
SKILL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$SKILL/../../.." && pwd)"
ACADEMY="$REPO/.claude/skills/langfuse-academy-deck"
CONTENT="$REPO/langfuse-assets/customer-enablement/academy-foundations"
OUT="${1:-$REPO/.claude/skills/langfuse-pov.zip}"
OUT="$(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT")"
for need in "$ACADEMY/scripts/build.sh" "$ACADEMY/assets/brand" "$CONTENT/deck.json" "$CONTENT/deck.es.json"; do
  [ -e "$need" ] || { echo "missing $need: run this from the ch-sa-sidekick repo" >&2; exit 2; }
done

# claude.ai rejects a skill whose frontmatter is over the Agent Skills limits
python3 - "$SKILL/SKILL.md" <<'PY' || exit 1
import re, sys
fm = open(sys.argv[1]).read().split("\n---", 1)[0]
limits = {"name": 64, "description": 1024, "compatibility": 500}
bad = []
for key, cap in limits.items():
    m = re.search(rf"^{key}: (.*)$", fm, re.M)
    if not m:
        bad.append(f"{key}: missing") if key != "compatibility" else None
    elif len(m.group(1)) > cap:
        bad.append(f"{key}: {len(m.group(1))} characters, limit {cap}")
for b in bad:
    print(f"SKILL.md frontmatter {b}", file=sys.stderr)
sys.exit(1 if bad else 0)
PY

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
DST="$STAGE/langfuse-pov"
mkdir -p "$DST"
rsync -a --exclude '__pycache__' --exclude '.DS_Store' --exclude 'package_skill.sh' "$SKILL/" "$DST/"

mkdir -p "$DST/deck-builder/scripts" "$DST/deck-builder/assets"
for f in build.js build.sh check_deck.py pptx_fit.py qa_render.sh contact_sheet.py; do
  cp "$ACADEMY/scripts/$f" "$DST/deck-builder/scripts/"
done
cp -R "$ACADEMY/assets/brand" "$DST/deck-builder/assets/brand"
python3 - "$CONTENT" "$DST/deck-builder/stages.json" <<'PY'
import json, sys
from pathlib import Path
src, out = Path(sys.argv[1]), {}
for lang, name in (("en", "deck.json"), ("es", "deck.es.json")):
    d = json.loads((src / name).read_text())
    out[lang] = {"stages": d["stages"], "stageTiles": d["stageTiles"]}
Path(sys.argv[2]).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
PY

SHA="$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo unknown)"
DIRTY="$(git -C "$REPO" status --porcelain -- "$SKILL" "$ACADEMY" "$CONTENT" 2>/dev/null | wc -l | tr -d ' ')"
NOTE=""
[ "$DIRTY" != "0" ] && NOTE=", with uncommitted changes"
printf '%s\n' "# deck-builder (a copy: do not edit)" "" \
  "Copied by \`package_skill.sh\` at commit $SHA$NOTE: the langfuse-academy-deck builder (\`scripts/\`), its official brand assets unmodified (\`assets/brand/\`), and the AI Engineering Loop stage tiles from the Academy deck (\`stages.json\`). Edit the originals in the ch-sa-sidekick repo and rebuild the zip." \
  > "$DST/deck-builder/SOURCE.md"

rm -f "$OUT"
(cd "$STAGE" && zip -qrX "$OUT" langfuse-pov)
echo "wrote $OUT ($(du -h "$OUT" | cut -f1 | tr -d ' '), $(unzip -Z1 "$OUT" | grep -vc '/$') files, commit $SHA$NOTE)"
