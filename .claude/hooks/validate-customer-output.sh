#!/bin/bash
# ============================================================================
#  Post-Tool Hook: Validate customer-facing output quality gates
# ============================================================================
#  Warns (does not block) when customer-facing deliverables are missing
#  required quality indicators: confidence levels, source citations,
#  and a "Review Before Sending" section; or when they contain em dashes,
#  phrases the SA does not use (sa-persona.md, How I Write + Anti-Patterns,
#  2026-09-21), or the retired "Not yet reviewed by a human" disclaimer
#  (removed 2026-11-03 at the SA's request).
#
#  Triggered on Write tool calls to customers/ directory.
#  Exit 0 with stderr warnings - SA can always override.
# ============================================================================

INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')

# No file path - not a Write we care about
[[ -z "$FILE_PATH" ]] && exit 0

# Only check files in customers/ directories
case "$FILE_PATH" in
    */customers/*) ;;
    *) exit 0 ;;
esac

BASENAME=$(basename "$FILE_PATH")

# Only check customer-facing deliverable patterns
IS_DELIVERABLE=false
case "$BASENAME" in
    *-email*|*-assessment*|*-slack*|*-migration*|*-architecture*|*-review*|*-guide*|*-conversion*)
        IS_DELIVERABLE=true
        ;;
esac

[[ "$IS_DELIVERABLE" == "false" ]] && exit 0

# Read the content that was written
CONTENT=$(echo "$INPUT" | jq -r '.tool_input.content // empty')
[[ -z "$CONTENT" ]] && exit 0

WARNINGS=""

# Check for confidence level indicators (require "confidence" prefix, not bare words)
if ! echo "$CONTENT" | grep -qiE 'confidence:?\s*(high|medium|low)'; then
    WARNINGS="${WARNINGS}"$'\n'"  - Missing confidence levels (High/Medium/Low) on recommendations"
fi

# Check for source citations (rule names or doc URLs)
if ! echo "$CONTENT" | grep -qiE '(per rule|per (clickhouse|ch) docs|clickhouse\.com|Per `|Source:|source:)'; then
    WARNINGS="${WARNINGS}"$'\n'"  - Missing source citations (rule names or doc URLs)"
fi

# Check for Review Before Sending section
if ! echo "$CONTENT" | grep -qiE '(review before sending|REVIEW BEFORE SENDING)'; then
    WARNINGS="${WARNINGS}"$'\n'"  - Missing 'Review Before Sending' section"
fi

# Check for em dashes (sa-persona.md: never, in any channel)
if echo "$CONTENT" | grep -q -- '—'; then
    WARNINGS="${WARNINGS}"$'\n'"  - Em dash present (regular dash, colon, or reword)"
fi

# Check for process narration and collaboration-speak the SA does not use
# (sa-persona.md Anti-Patterns; each is at 0-1 uses in 666k spoken words)
SLOP=$(echo "$CONTENT" | grep -oiE "holding that|hold that|lock it in|until we lock|park(ing)? (that|this)|put a pin|circle back|loop you in|socialize|level-set|sync up|touch base|north star|low-hanging fruit|it's worth noting|that being said|going forward|moving forward" | sort -u | paste -sd ',' - | sed 's/,/, /g')
if [[ -n "$SLOP" ]]; then
    WARNINGS="${WARNINGS}"$'\n'"  - Phrases the SA does not use: ${SLOP}"
fi

# The provenance disclaimer was retired 2026-11-03. Flag it so it is not
# copied forward from older drafts.
if echo "$CONTENT" | grep -qiE 'Not yet reviewed by a human|no revisado por una persona'; then
    WARNINGS="${WARNINGS}"$'\n'"  - Retired disclaimer present: remove the 'Not yet reviewed by a human...' line"
fi

# Emit warnings if any checks failed
if [[ -n "$WARNINGS" ]]; then
    echo "" >&2
    echo "QUALITY CHECK WARNING for customer deliverable: $BASENAME" >&2
    echo "The following quality gates were not detected:${WARNINGS}" >&2
    echo "" >&2
    echo "Per Universal Quality Gates (CLAUDE.md), all customer-facing output should include these elements." >&2
    echo "This is a warning - the file was written successfully. Review before sending to customer." >&2
    echo "" >&2
fi

# Always exit 0 - warnings only, never block
exit 0
