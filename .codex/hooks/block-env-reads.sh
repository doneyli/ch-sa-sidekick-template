#!/bin/bash
# ============================================================================
#  Stop Hook: Block Claude from reading .env files
# ============================================================================
#  Prevents accidental credential exposure by blocking Read tool calls
#  on .env files. Allows reading .env.example templates.
# ============================================================================

INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')

# No file path — not a Read we care about
[[ -z "$FILE_PATH" ]] && exit 0

BASENAME=$(basename "$FILE_PATH")

# Allow example templates
case "$BASENAME" in
    *.example|customer.env.example) exit 0 ;;
esac

# Block .env files
case "$BASENAME" in
    .env|.env.*)
        echo "BLOCKED: Reading .env files is not allowed. Customer credentials must stay in .env files and only be sourced by the benchmark script via --env-file. Use 'ls' to confirm the .env exists, but never read its contents." >&2
        exit 2
        ;;
esac

exit 0
