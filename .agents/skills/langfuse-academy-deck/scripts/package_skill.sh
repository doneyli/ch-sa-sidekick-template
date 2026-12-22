#!/usr/bin/env bash
# Build the claude.ai upload zip for the langfuse-academy-deck skill.
#
# The zip holds this skill folder plus, in deck/, a copy of the deck folder from the repo: the content files
# (deck.json, deck.es.json), the source pins, the Academy lock, the outline, and the current .pptx and PDF outputs. The HTML builds
# are left out for size; build.sh regenerates them. SKILL.md tells the run to copy deck/ somewhere writable first.
# Rebuild after any change to this skill or to the deck content.
#
# usage: package_skill.sh [output.zip]      default: .claude/skills/langfuse-academy-deck.zip (gitignored)
# Exit codes: 0 ok, 1 frontmatter over the Agent Skills limits, 2 missing repo pieces.
set -euo pipefail
SKILL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$SKILL/../../.." && pwd)"
CONTENT="$REPO/langfuse-assets/customer-enablement/academy-foundations"
OUT="${1:-$REPO/.claude/skills/langfuse-academy-deck.zip}"
OUT="$(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT")"
for need in "$CONTENT/deck.json" "$CONTENT/deck.es.json" "$CONTENT/academy.lock.json" "$SKILL/assets/brand"; do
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
DST="$STAGE/langfuse-academy-deck"
mkdir -p "$DST"
rsync -a --exclude '__pycache__' --exclude '.DS_Store' --exclude 'package_skill.sh' "$SKILL/" "$DST/"

mkdir -p "$DST/deck"
cp "$CONTENT"/deck.json "$CONTENT"/deck.es.json "$CONTENT"/academy.lock.json "$DST/deck/"
[ -f "$CONTENT/deck.sources.json" ] && cp "$CONTENT/deck.sources.json" "$DST/deck/"
find "$CONTENT" -maxdepth 1 -type f \( -name '*-outline.md' -o -name '*.pptx' -o -name '*.pdf' \) -exec cp {} "$DST/deck/" \;

SHA="$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo unknown)"
DIRTY="$(git -C "$REPO" status --porcelain -- "$SKILL" "$CONTENT" 2>/dev/null | wc -l | tr -d ' ')"
NOTE=""
[ "$DIRTY" != "0" ] && NOTE=", with uncommitted changes"
printf '%s\n' "# deck (a copy: do not edit here)" "" \
  "Copied by \`package_skill.sh\` at commit $SHA$NOTE from \`langfuse-assets/customer-enablement/academy-foundations/\` in the ch-sa-sidekick repo. Copy this folder somewhere writable before running a mode (see SKILL.md), and send edited content files back to the repo owner so the zip can be rebuilt." \
  > "$DST/deck/SOURCE.md"

rm -f "$OUT"
(cd "$STAGE" && zip -qrX "$OUT" langfuse-academy-deck)
echo "wrote $OUT ($(du -h "$OUT" | cut -f1 | tr -d ' '), $(unzip -Z1 "$OUT" | grep -vc '/$') files, commit $SHA$NOTE)"
