#!/usr/bin/env bash
# ============================================================================
#  Weekly Insights Data Extractor - Langfuse CLI -> structured summary
# ============================================================================
#
#  Pulls a window of coding-agent activity from Langfuse and produces
#  structured JSON + markdown for the /generating-weekly-insights skill.
#
#  Usage:
#    ./templates/weekly-insights-extract.sh [--days 7] [--output-dir insights]
#    ./templates/weekly-insights-extract.sh --region us --user-id you@example.com
#    ./templates/weekly-insights-extract.sh --env-file ~/langfuse.env --days 14
#    ./templates/weekly-insights-extract.sh --dry-run          # print requests only
#
#  Requirements:
#    - jq
#    - Node.js 20+ or Bun. The Langfuse CLI itself needs no install:
#      templates/langfuse-connect.sh falls back to `npx langfuse-cli@1`.
#    - Credentials, resolved by templates/langfuse-connect.sh:
#      --env-file <path>, or $LANGFUSE_ENV_FILE, or <repo-root>/langfuse.env,
#      or LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY in the environment.
#
#  Data source: GET /api/public/v2/observations, via `langfuse api observations
#  list`. The v3 read endpoints (`traces list`, `legacy-observations`) are
#  deprecated, are removed from Langfuse Cloud on 2026-11-16, and the v1 CLI
#  refuses to call them. Three passes:
#    turns        root observations, one per agent turn
#    tool spans   child SPANs named "<tool-prefix><tool name>"
#    generations  model calls, for token and cost rollups
#
#  Default shape assumes the Langfuse x Claude Code observability plugin
#  (tag `claude-code`, root span "Conversational Turn", tool spans "Tool: X",
#  `skill:<name>` tags, metadata.cwd). Override with --tag / --tool-prefix for
#  any other instrumentation.
#
#  Output (in --output-dir):
#    weekly_insights_YYYYMMDD.json   machine-readable aggregate
#    weekly_insights_YYYYMMDD.md     human-readable summary for the skill
#
#  Docs: https://langfuse.com/docs/api-and-data-platform/features/cli
#        https://langfuse.com/docs/api-and-data-platform/features/observations-api
# ============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONNECT="${SCRIPT_DIR}/langfuse-connect.sh"

# --- Defaults ---
DAYS=7
OUTPUT_DIR="."
TAG="claude-code"
TOOL_PREFIX="Tool: "
MAX_ITEMS=5000
PAGE_LIMIT=100
USER_ID=""
ENVIRONMENT=""
KEEP_RAW=false
DRY_RUN=false
CONNECT_ARGS=()

usage() {
    cat <<'EOF'
Usage: templates/weekly-insights-extract.sh [options]

Window:
  --days N               Lookback window in days (default: 7)

Output:
  --output-dir DIR       Where to write the JSON + MD (default: .)
  --keep-raw             Also keep the raw JSONL rows for debugging

Scope:
  --tag TAG              Trace tag to filter on (default: claude-code).
                         Pass "" to take every trace in the window.
  --tool-prefix PREFIX   Tool span name prefix (default: "Tool: ").
                         Pass "" to take every child SPAN.
  --user-id ID           Only this Langfuse user id (shared projects)
  --environment ENV      Only this Langfuse environment
  --max-items N          Cap per pass (default: 5000)

Connection (passed through to templates/langfuse-connect.sh):
  --env-file PATH        Credentials file
  --region REGION        eu | us | jp | hipaa
  --host URL             Self-hosted or explicit host

Other:
  --dry-run              Print the CLI requests as curl and exit, no calls made
  -h, --help             This help

Setup, once:
  cp templates/langfuse.env.example langfuse.env   # then fill in your keys
  templates/langfuse-connect.sh --check
EOF
    exit "${1:-1}"
}

# --- Parse args ---
while [[ $# -gt 0 ]]; do
    case $1 in
        --days)        DAYS="$2"; shift 2 ;;
        --output-dir)  OUTPUT_DIR="$2"; shift 2 ;;
        --tag)         TAG="$2"; shift 2 ;;
        --tool-prefix) TOOL_PREFIX="$2"; shift 2 ;;
        --user-id)     USER_ID="$2"; shift 2 ;;
        --environment) ENVIRONMENT="$2"; shift 2 ;;
        --max-items)   MAX_ITEMS="$2"; shift 2 ;;
        --keep-raw)    KEEP_RAW=true; shift ;;
        --dry-run)     DRY_RUN=true; shift ;;
        --env-file)    CONNECT_ARGS+=(--env-file "$2"); shift 2 ;;
        --region)      CONNECT_ARGS+=(--region "$2"); shift 2 ;;
        --host)        CONNECT_ARGS+=(--host "$2"); shift 2 ;;
        --help|-h)     usage 0 ;;
        *) echo "Unknown arg: $1" >&2; usage 1 ;;
    esac
done

[[ "$DAYS" =~ ^[0-9]+$ ]] || { echo "Error: --days must be a positive integer." >&2; exit 2; }
[[ "$MAX_ITEMS" =~ ^[0-9]+$ ]] || { echo "Error: --max-items must be a positive integer." >&2; exit 2; }

# --- Verify dependencies ---
command -v jq &>/dev/null || { echo "Error: 'jq' not found in PATH (brew install jq)." >&2; exit 3; }
[[ -x "$CONNECT" ]] || { echo "Error: $CONNECT not found or not executable." >&2; exit 3; }

mkdir -p "$OUTPUT_DIR"

# --- Time window ---
NOW_ISO=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
DATE_LABEL=$(date -u +"%Y%m%d")
NOW_DISPLAY=$(date -u +"%b %d, %Y")
if [[ "$(uname)" == "Darwin" ]]; then
    FROM_ISO=$(date -u -v-"${DAYS}"d +"%Y-%m-%dT%H:%M:%SZ")
    FROM_DISPLAY=$(date -u -v-"${DAYS}"d +"%b %d")
else
    FROM_ISO=$(date -u -d "-${DAYS} days" +"%Y-%m-%dT%H:%M:%SZ")
    FROM_DISPLAY=$(date -u -d "-${DAYS} days" +"%b %d")
fi

echo "============================================================"
echo "  Weekly Insights Extractor"
echo "  Window: ${FROM_ISO} -> ${NOW_ISO} (${DAYS} days)"
echo "  Tag:    ${TAG:-<any>}"
echo "  Output: ${OUTPUT_DIR}"
echo "============================================================"
echo ""

# --- Temp files ---
TURNS_RAW=$(mktemp)
TOOLS_RAW=$(mktemp)
GENS_RAW=$(mktemp)
ERR_FILE=$(mktemp)
trap 'rm -f "$TURNS_RAW" "$TOOLS_RAW" "$GENS_RAW" "$ERR_FILE"' EXIT

# ============================================================================
#  Helpers
# ============================================================================

#  Shared filter conditions. The v2 observations endpoint gives `filter`
#  precedence over the plain query parameters (fromStartTime, userId, type,
#  environment, ...), so once we send a filter it has to carry the whole
#  predicate, window included. Otherwise the window silently widens to all
#  history.
#  Column and operator names per the v2 observations filter schema:
#  datetime > < >= <= · string = contains "starts with" ... · boolean = <>
#  · arrayOptions "any of" / "none of" / "all of".
build_filter() {
    local type_col_json="$1"
    jq -cn \
        --arg from "$FROM_ISO" \
        --arg to "$NOW_ISO" \
        --arg tag "$TAG" \
        --arg user "$USER_ID" \
        --arg env "$ENVIRONMENT" \
        --argjson type_cond "$type_col_json" \
        '
        [ {type:"datetime", column:"startTime", operator:">=", value:$from},
          {type:"datetime", column:"startTime", operator:"<",  value:$to} ]
        + $type_cond
        + (if $tag  != "" then [{type:"arrayOptions", column:"tags",        operator:"any of", value:[$tag]}] else [] end)
        + (if $user != "" then [{type:"string",       column:"userId",      operator:"=",       value:$user}]  else [] end)
        + (if $env  != "" then [{type:"string",       column:"environment", operator:"=",       value:$env}]   else [] end)
        '
}

#  Normalize whatever `--json` produced into one row per line. Tolerant on
#  purpose: a single response envelope, a stream of them, or a bare array of
#  rows all reduce to the same JSONL, so a change in how --all packages pages
#  does not silently yield zero rows.
extract_rows() {
    jq -c '
    def rows:
        if type == "array" then
            ( if length == 0 then []
              elif ((.[0] | type) == "object") and ((.[0] | has("body")) or (.[0] | has("data"))) then (map(rows) | add)
              else . end )
        elif type == "object" then
            ( if has("body") then (.body | rows)
              elif has("data") then (.data | rows)
              elif has("items") then (.items | rows)
              else [.] end )
        else [] end;
    rows[]?
    '
}

explain_exit() {
    case "$1" in
        2) echo "usage error: the CLI rejected the flags (is langfuse-cli older than 1.0?)" ;;
        3) echo "configuration error: missing or incomplete credentials" ;;
        4) echo "network error: host unreachable" ;;
        5) echo "HTTP error: the API rejected the request (401 wrong keys or wrong region, 400 bad filter)" ;;
        6) echo "local file error" ;;
        *) echo "exit code $1" ;;
    esac
}

#  Run one pass. Sends the structured filter first, and if the server rejects
#  it (older self-hosted deployments predate parts of the filter schema) falls
#  back to plain query parameters and tags the run for client-side filtering.
CLIENT_TAG_FILTER=false
run_pass() {
    local label="$1" fields="$2" filter_json="$3" out_file="$4"
    shift 4
    local -a fallback_args=("$@")

    local -a base=(api observations list
        --fields "$fields"
        --limit "$PAGE_LIMIT"
        --all --max-items "$MAX_ITEMS"
        --json)

    if [[ "$DRY_RUN" == true ]]; then
        # --curl cannot be combined with --all, so the printed request is page
        # one of what the real run walks.
        echo "--- ${label} (page 1 of up to ${MAX_ITEMS} items) ---"
        "$CONNECT" ${CONNECT_ARGS[@]+"${CONNECT_ARGS[@]}"} api observations list \
            --fields "$fields" --limit "$PAGE_LIMIT" --filter "$filter_json" --curl
        echo ""
        return 0
    fi

    echo "Fetching ${label}..."
    local out rc=0
    out=$("$CONNECT" ${CONNECT_ARGS[@]+"${CONNECT_ARGS[@]}"} "${base[@]}" --filter "$filter_json" 2>"$ERR_FILE") || rc=$?

    if [[ $rc -ne 0 ]]; then
        if [[ $rc -eq 5 ]]; then
            echo "  Server rejected the structured filter. Retrying with plain query parameters." >&2
            rc=0
            out=$("$CONNECT" ${CONNECT_ARGS[@]+"${CONNECT_ARGS[@]}"} "${base[@]}" "${fallback_args[@]}" 2>"$ERR_FILE") || rc=$?
            [[ -n "$TAG" ]] && CLIENT_TAG_FILTER=true
        fi
        if [[ $rc -ne 0 ]]; then
            echo "Error fetching ${label}: $(explain_exit $rc)" >&2
            sed 's/^/  /' "$ERR_FILE" >&2 || true
            echo "" >&2
            echo "  Verify the connection with: templates/langfuse-connect.sh --check" >&2
            exit "$rc"
        fi
    fi

    printf '%s' "$out" | extract_rows > "$out_file"
    echo "  $(wc -l < "$out_file" | tr -d ' ') rows"
}

# Query-parameter equivalents used when the structured filter is rejected.
# The tool-name prefix has no query-parameter form; the aggregation filters on
# it client-side either way.
FALLBACK_COMMON=(--from-start-time "$FROM_ISO" --to-start-time "$NOW_ISO")
[[ -n "$USER_ID" ]]     && FALLBACK_COMMON+=(--user-id "$USER_ID")
[[ -n "$ENVIRONMENT" ]] && FALLBACK_COMMON+=(--environment "$ENVIRONMENT")

# ============================================================================
#  Pass 1: turns (root observations)
# ============================================================================

run_pass "turns" "core,basic,io,metadata,metrics,trace_context" \
    "$(build_filter '[{"type":"boolean","column":"isRootObservation","operator":"=","value":true}]')" \
    "$TURNS_RAW" \
    "${FALLBACK_COMMON[@]}" --is-root-observation

# ============================================================================
#  Pass 2: tool spans
# ============================================================================

TOOL_TYPE_COND='[{"type":"string","column":"type","operator":"=","value":"SPAN"}]'
if [[ -n "$TOOL_PREFIX" ]]; then
    TOOL_TYPE_COND=$(jq -cn --arg p "$TOOL_PREFIX" \
        '[{type:"string", column:"type", operator:"=", value:"SPAN"},
          {type:"string", column:"name", operator:"starts with", value:$p}]')
fi

run_pass "tool spans" "core,basic,metrics,trace_context" \
    "$(build_filter "$TOOL_TYPE_COND")" \
    "$TOOLS_RAW" \
    "${FALLBACK_COMMON[@]}" --type SPAN

# ============================================================================
#  Pass 3: generations (tokens + cost)
# ============================================================================

run_pass "generations" "core,basic,model,usage,metrics,trace_context" \
    "$(build_filter '[{"type":"string","column":"type","operator":"=","value":"GENERATION"}]')" \
    "$GENS_RAW" \
    "${FALLBACK_COMMON[@]}" --type GENERATION

if [[ "$DRY_RUN" == true ]]; then
    echo "Dry run complete. No requests were sent and no files were written."
    exit 0
fi

# ============================================================================
#  Aggregate
# ============================================================================

echo "Aggregating data..."

JSON_OUT="${OUTPUT_DIR}/weekly_insights_${DATE_LABEL}.json"
MD_OUT="${OUTPUT_DIR}/weekly_insights_${DATE_LABEL}.md"

jq -n -f "${SCRIPT_DIR}/weekly-insights-aggregate.jq" \
    --slurpfile turns "$TURNS_RAW" \
    --slurpfile tools "$TOOLS_RAW" \
    --slurpfile gens "$GENS_RAW" \
    --arg from "$FROM_ISO" \
    --arg to "$NOW_ISO" \
    --arg days "$DAYS" \
    --arg generated "$NOW_ISO" \
    --arg tag "$TAG" \
    --arg tool_prefix "$TOOL_PREFIX" \
    --argjson client_tag_filter "$CLIENT_TAG_FILTER" \
    > "$JSON_OUT"

echo "  JSON written: ${JSON_OUT}"

jq -r -f "${SCRIPT_DIR}/weekly-insights-format.jq" \
    --arg from_display "$FROM_DISPLAY" \
    --arg now_display "$NOW_DISPLAY" \
    "$JSON_OUT" > "$MD_OUT"

echo "  Markdown written: ${MD_OUT}"

if [[ "$KEEP_RAW" == true ]]; then
    cp "$TURNS_RAW" "${OUTPUT_DIR}/weekly_insights_${DATE_LABEL}_turns.jsonl"
    cp "$TOOLS_RAW" "${OUTPUT_DIR}/weekly_insights_${DATE_LABEL}_tools.jsonl"
    cp "$GENS_RAW"  "${OUTPUT_DIR}/weekly_insights_${DATE_LABEL}_generations.jsonl"
    echo "  Raw rows kept: ${OUTPUT_DIR}/weekly_insights_${DATE_LABEL}_*.jsonl"
fi

TURN_TOTAL=$(jq -r '.summary.total_turns' "$JSON_OUT")
if [[ "$TURN_TOTAL" == "0" ]]; then
    echo ""
    echo "No turns found in the window. Common causes:"
    echo "  - Nothing traced yet. The Claude Code observability plugin is what"
    echo "    produces these traces: https://langfuse.com/integrations/other/claude-code"
    echo "  - Wrong project or region. Check with: templates/langfuse-connect.sh --check"
    echo "  - Different tag convention. Re-run with --tag \"\" to take every trace."
fi

echo ""
echo "============================================================"
echo "  Done. Files:"
echo "    JSON: ${JSON_OUT}"
echo "    MD:   ${MD_OUT}"
echo "============================================================"
