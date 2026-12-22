#!/bin/bash
# ============================================================================
#  PreToolUse Hook (Bash): Block credential reads on .env files
# ============================================================================
#
#  Companion to block-env-reads.sh (which guards the Read tool). This guards
#  the Bash tool against the obvious shell bypasses:
#    cat .env, head .env, grep ... .env, source .env, < .env, xxd, base64,
#    python -c "open('.env')...", etc.
#
#  .env content may flow ONLY through the two allowlisted scripts below,
#  which source it in their own process and never echo secrets back.
#
#  This is a guardrail (defense in depth for an LLM agent), not a sandbox.
#  A determined bypass via novel command shapes or self-written scripts is
#  possible. For real isolation: separate user account, container, or a
#  proper secret manager.
# ============================================================================

INPUT=$(cat)
COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty')
[[ -z "$COMMAND" ]] && exit 0

# --- Allowlist: scripts that legitimately consume .env via --env-file ---
# Each of these takes a path and never emits secrets to stdout. The ClickHouse
# pair sources the file in its own process; the Langfuse pair hands the path to
# the Langfuse CLI's own --env loader without reading it at all.
ALLOWLIST_REGEX='(^|[[:space:];|&(`])((bash|sh|zsh)[[:space:]]+)?(\./|/[^ ]*/)?(templates/)?(benchmark-query-optimization|clickhouse-connect|langfuse-connect|weekly-insights-extract)\.sh(\b|$)'
if echo "$COMMAND" | grep -qE "$ALLOWLIST_REGEX"; then
    exit 0
fi
# Demo runners outside templates/, matched by their full repo path so a
# same-named script elsewhere does not inherit the exemption. Same contract:
# source --env-file in their own process, never print a secret.
DEMO_ALLOWLIST_REGEX='(^|[[:space:];|&(`])((bash|sh|zsh)[[:space:]]+)?(\./|/[^ ]*/)?demos/langfuse-ai-gateway/run-demo\.sh(\b|$)'
if echo "$COMMAND" | grep -qE "$DEMO_ALLOWLIST_REGEX"; then
    exit 0
fi

# --- Detect .env references (excluding *.example templates) ---
# Extract every .env token, drop .env.example matches, check what's left.
ENV_HITS=$(echo "$COMMAND" \
    | grep -oE '\.env(\.[A-Za-z0-9_-]+)?' \
    | grep -vE '^\.env\.example$' \
    || true)

[[ -z "$ENV_HITS" ]] && exit 0

# --- A .env file is referenced. Decide based on command intent. ---
# Strip leading whitespace + subshell/backtick wrappers, then take first word.
TRIMMED=$(echo "$COMMAND" | sed -E 's/^[[:space:]]*(\$\(|`|\()*//')
FIRST=$(echo "$TRIMMED" | awk '{print $1}')
FIRST_BASE=$(basename "$FIRST" 2>/dev/null)

# Safe ops: metadata only (no content read), or write-to-.env from template.
case "$FIRST_BASE" in
    ls|test|stat|file|"["|find|chmod|chown|touch|rm|mkdir)
        exit 0
        ;;
    cp|mv)
        # Allow only when .env is the destination (last arg). If .env appears
        # earlier in the args, it's the source — block.
        ARGS_BUT_LAST=$(echo "$TRIMMED" | awk '{$NF=""; print}')
        EARLIER_ENV=$(echo "$ARGS_BUT_LAST" \
            | grep -oE '\.env(\.[A-Za-z0-9_-]+)?' \
            | grep -vE '^\.env\.example$' \
            || true)
        if [[ -z "$EARLIER_ENV" ]]; then
            exit 0
        fi
        ;;
esac

# --- Block ---
cat <<EOF >&2
BLOCKED: Bash command references a .env file in a way that could leak credentials.

  Command: $COMMAND
  Match:   $(echo "$ENV_HITS" | head -1)

Credentials may only be consumed via:
  - templates/clickhouse-connect.sh <customer-name> [-- query args]
  - templates/benchmark-query-optimization.sh --env-file <path>
  - templates/langfuse-connect.sh --env-file <path> api <resource> <action>
  - templates/weekly-insights-extract.sh --env-file <path>
  - demos/langfuse-ai-gateway/run-demo.sh --env-file <path> <act>

Allowed inspection (no content read): ls, test, stat, file, [, find, rm, chmod, chown, touch, mkdir, cp/mv (when .env is the destination only).

This is a guardrail against accidental credential exposure; it is not a sandbox.
EOF
exit 2
