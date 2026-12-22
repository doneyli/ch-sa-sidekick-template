#!/bin/bash
# ============================================================================
#  Post-Tool Hook: Validate customer-facing output quality gates
# ============================================================================
#  Warns (does not block) when customer-facing deliverables are missing
#  required quality indicators: confidence levels, source citations,
#  and "Review Before Sending" sections.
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
