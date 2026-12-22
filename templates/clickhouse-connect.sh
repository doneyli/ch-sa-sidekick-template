#!/usr/bin/env bash
# ============================================================================
#  ClickHouse Connect — sanctioned customer connection wrapper
# ============================================================================
#
#  The ONLY approved way to invoke `clickhouse client` with customer
#  credentials in this repo. Sources customers/<name>/.env in this script's
#  own process (never echoes secrets) and execs the client.
#
#  Usage:
#    ./templates/clickhouse-connect.sh <customer-name>                       # interactive REPL
#    ./templates/clickhouse-connect.sh <customer-name> --query "SELECT 1"    # one-shot
#    ./templates/clickhouse-connect.sh <customer-name> --queries-file q.sql
#    ./templates/clickhouse-connect.sh --env-file path/to/.env --query "..." # arbitrary .env
#
#  Required vars in the .env file:
#    CH_HOST, CH_PASSWORD
#  Optional:
#    CH_USER (default: default), CH_DATABASE, CH_SECURE (default: true)
#
#  Note: --password is passed via CLI arg, so it's briefly visible in `ps`
#  output to other processes on this host. On a single-user laptop this is
#  acceptable; in shared environments, prefer CLICKHOUSE_PASSWORD env or
#  --password-file (server 24.10+).
# ============================================================================

set -euo pipefail

usage() {
    cat <<EOF
Usage: $0 <customer-name> [clickhouse-client args...]
       $0 --env-file <path> [clickhouse-client args...]

Examples:
  $0 acme                                  # interactive REPL
  $0 acme --query "SELECT 1"               # one-shot query
  $0 acme --queries-file query.sql         # run query file
  $0 acme --query "SHOW TABLES" --format Pretty
  $0 --env-file tools/sizing/.env --query "SELECT version()"

Reads credentials from customers/<customer-name>/.env, or from the
path given via --env-file. The .env must define CH_HOST and CH_PASSWORD.
EOF
    exit "${1:-1}"
}

[[ $# -lt 1 ]] && usage 1
case "$1" in -h|--help) usage 0 ;; esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"

if [[ "$1" == "--env-file" ]]; then
    [[ $# -lt 2 ]] && { echo "Error: --env-file requires a path argument." >&2; exit 1; }
    ENV_FILE="$2"
    shift 2
    # Resolve relative paths against the repo root
    [[ "$ENV_FILE" != /* ]] && ENV_FILE="$REPO_ROOT/$ENV_FILE"
else
    CUSTOMER="$1"
    shift
    ENV_FILE="$REPO_ROOT/customers/$CUSTOMER/.env"
fi

if [[ ! -f "$ENV_FILE" ]]; then
    echo "Error: $ENV_FILE not found." >&2
    if [[ -n "${CUSTOMER:-}" ]]; then
        echo "Create it from the template:" >&2
        echo "  cp $REPO_ROOT/templates/customer.env.example $ENV_FILE" >&2
    fi
    exit 1
fi

# Source .env in this script's own process. Vars stay scoped to this script.
# Use a subshell-safe approach: only export KEY=VALUE lines, skip comments and
# lines that aren't valid shell assignments (docker-compose .env files can
# contain values that bash interprets as commands if unquoted).
while IFS='=' read -r key value; do
    key="${key#"${key%%[![:space:]]*}"}"   # trim leading whitespace
    [[ -z "$key" || "$key" == \#* ]] && continue
    value="${value#"${value%%[![:space:]]*}"}"
    # Strip surrounding quotes if present
    if [[ "$value" =~ ^\"(.*)\"$ ]] || [[ "$value" =~ ^\'(.*)\'$ ]]; then
        value="${BASH_REMATCH[1]}"
    fi
    export "$key=$value"
done < "$ENV_FILE"

# Accept CLICKHOUSE_CLOUD_* as aliases for CH_* (e.g. sizing harness .env)
: "${CH_HOST:=${CLICKHOUSE_CLOUD_HOST:-}}"
: "${CH_PASSWORD:=${CLICKHOUSE_CLOUD_PASSWORD:-}}"
: "${CH_USER:=${CLICKHOUSE_CLOUD_USER:-default}}"

: "${CH_HOST:?Missing CH_HOST (or CLICKHOUSE_CLOUD_HOST) in $ENV_FILE}"
: "${CH_PASSWORD:?Missing CH_PASSWORD (or CLICKHOUSE_CLOUD_PASSWORD) in $ENV_FILE}"

if command -v clickhouse &>/dev/null; then
    CH_BIN=("clickhouse" "client")
elif command -v clickhouse-client &>/dev/null; then
    CH_BIN=("clickhouse-client")
else
    echo "Error: 'clickhouse' / 'clickhouse-client' not found in PATH." >&2
    exit 1
fi

CONN_ARGS=(
    --host "$CH_HOST"
    --user "$CH_USER"
    --password "$CH_PASSWORD"
)

if [[ "${CH_SECURE:-true}" != "false" ]]; then
    CONN_ARGS+=(--secure)
fi

if [[ -n "${CH_DATABASE:-}" ]]; then
    CONN_ARGS+=(--database "$CH_DATABASE")
fi

exec "${CH_BIN[@]}" "${CONN_ARGS[@]}" "$@"
