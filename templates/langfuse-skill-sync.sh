#!/usr/bin/env bash
# ============================================================================
#  Langfuse Agent Skill sync - vendor github.com/langfuse/skills into the repo
# ============================================================================
#
#  The Langfuse agent skill is upstream content: Langfuse's own instrumentation,
#  prompt-management, dataset, and evaluation best practices, written for coding
#  agents. This repo vendors a pinned copy so every clone gets the same version
#  and drift shows up in git rather than only on one laptop.
#
#  Usage:
#    ./templates/langfuse-skill-sync.sh                 # sync both repo copies
#    ./templates/langfuse-skill-sync.sh --check         # report drift, no writes
#    ./templates/langfuse-skill-sync.sh --ref <sha|branch|tag>
#    ./templates/langfuse-skill-sync.sh --dest ~/.claude/skills/langfuse
#
#  With no --dest it writes .claude/skills/langfuse (Claude Code) and
#  .agents/skills/langfuse (Codex) from one download with one UPSTREAM.md, so
#  the two copies stay byte-identical. Those copies that exist are written; a
#  clone without .agents/ gets only the .claude copy. --dest writes one copy.
#
#  Exit codes: 0 in sync or synced · 1 drift detected (--check) · 3 setup error
#
#  Requirements: curl, tar, jq. No git, no npm, no auth.
#
#  Alternative for a personal, always-current install (not reproducible from a
#  clone, which is why this repo vendors instead):
#    npx skills add langfuse/skills --skill langfuse
#
#  Docs: https://langfuse.com/docs/api-and-data-platform/features/agent-skill
#  Source: https://github.com/langfuse/skills
# ============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"

UPSTREAM_REPO="langfuse/skills"
UPSTREAM_SKILL_PATH="skills/langfuse"
DEST=""   # empty: both repo copies
REF="main"
CHECK_ONLY=false

usage() {
    cat <<'EOF'
Usage: templates/langfuse-skill-sync.sh [options]

  --dest DIR    Write only this copy (default: .claude/skills/langfuse and,
                when .agents/ exists, .agents/skills/langfuse)
  --ref REF     Upstream branch, tag, or commit sha (default: main)
  --check       Compare the vendored copy against upstream and exit
  -h, --help    This help
EOF
    exit "${1:-1}"
}

die() { echo "Error: $*" >&2; exit 3; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dest)    [[ $# -ge 2 ]] || die "--dest requires a path"; DEST="$2"; shift 2 ;;
        --ref)     [[ $# -ge 2 ]] || die "--ref requires a value"; REF="$2"; shift 2 ;;
        --check)   CHECK_ONLY=true; shift ;;
        -h|--help) usage 0 ;;
        *) echo "Unknown arg: $1" >&2; usage 1 ;;
    esac
done

for cmd in curl tar jq; do
    command -v "$cmd" &>/dev/null || die "'$cmd' not found in PATH."
done

if [[ -n "$DEST" ]]; then
    if [[ "$DEST" != /* ]]; then DEST="${REPO_ROOT}/${DEST}"; fi
    DESTS=("$DEST")
else
    DESTS=("${REPO_ROOT}/.claude/skills/langfuse")
    if [[ -d "${REPO_ROOT}/.agents/skills" ]]; then
        DESTS+=("${REPO_ROOT}/.agents/skills/langfuse")
    fi
fi

pinned_sha() {
    [[ -f "$1" ]] || { echo ""; return 0; }
    grep -E '^upstream-sha:' "$1" 2>/dev/null | head -1 | awk '{print $2}'
}

remote_sha() {
    curl -fsSL "https://api.github.com/repos/${UPSTREAM_REPO}/commits/${REF}" \
        | jq -r '.sha // empty'
}

# ----------------------------------------------------------------------------
#  --check
# ----------------------------------------------------------------------------

if [[ "$CHECK_ONLY" == true ]]; then
    REMOTE="$(remote_sha)" || die "could not reach the GitHub API."
    [[ -n "$REMOTE" ]] || die "no commit sha returned for ref '${REF}'."

    echo "Upstream: ${REMOTE} (${UPSTREAM_REPO}@${REF})"
    STATUS=0
    for d in "${DESTS[@]}"; do
        LOCAL="$(pinned_sha "${d}/UPSTREAM.md")"
        echo "Vendored: ${d}"
        echo "  pinned: ${LOCAL:-<none, never synced>}"
        [[ "$LOCAL" == "$REMOTE" ]] || STATUS=1
    done
    if [[ "$STATUS" == 0 ]]; then
        echo "In sync."
        exit 0
    fi
    echo ""
    echo "Drift. Refresh with: templates/langfuse-skill-sync.sh"
    exit 1
fi

# ----------------------------------------------------------------------------
#  Sync
# ----------------------------------------------------------------------------

SHA="$(remote_sha)" || die "could not reach the GitHub API."
[[ -n "$SHA" ]] || die "no commit sha returned for ref '${REF}'."

# Guardrail, before anything is written: only ever replace a directory that is
# absent, empty, or already a vendored skill. Never blow away an arbitrary --dest.
for d in "${DESTS[@]}"; do
    if [[ -e "$d" ]]; then
        [[ -d "$d" ]] || die "$d exists and is not a directory."
        if [[ -n "$(ls -A "$d" 2>/dev/null)" && ! -f "${d}/SKILL.md" ]]; then
            die "$d is not empty and holds no SKILL.md. Refusing to overwrite it."
        fi
    fi
done

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

echo "Fetching ${UPSTREAM_REPO}@${SHA:0:12} ..."
curl -fsSL "https://codeload.github.com/${UPSTREAM_REPO}/tar.gz/${SHA}" -o "${TMP_DIR}/skills.tgz" \
    || die "download failed."

# The archive root is <repo>-<sha>/; strip it plus skills/langfuse/ so the
# skill's own files land at the top of the staging dir.
mkdir -p "${TMP_DIR}/staged"
tar -xzf "${TMP_DIR}/skills.tgz" -C "${TMP_DIR}/staged" --strip-components=3 \
    "$(basename "$UPSTREAM_REPO")-${SHA}/${UPSTREAM_SKILL_PATH}" \
    || die "could not extract ${UPSTREAM_SKILL_PATH} from the archive."

[[ -f "${TMP_DIR}/staged/SKILL.md" ]] || die "extracted archive has no SKILL.md; upstream layout changed."

# One UPSTREAM.md, one timestamp, copied into every destination.
cat > "${TMP_DIR}/staged/UPSTREAM.md" <<UPSTREAM
# Vendored upstream skill

This directory is **not maintained in this repo**. It is a pinned copy of the
Langfuse Agent Skill, fetched verbatim from upstream. Do not hand-edit it: any
local change is silently discarded on the next sync. File issues and
improvements upstream instead.

upstream-sha: ${SHA}
upstream-repo: https://github.com/${UPSTREAM_REPO}
upstream-path: ${UPSTREAM_SKILL_PATH}
upstream-ref: ${REF}
synced-at: $(date -u +"%Y-%m-%dT%H:%M:%SZ")

Refresh:

    templates/langfuse-skill-sync.sh            # to latest main
    templates/langfuse-skill-sync.sh --check    # report drift only

Docs: https://langfuse.com/docs/api-and-data-platform/features/agent-skill
UPSTREAM

for d in "${DESTS[@]}"; do
    rm -rf "$d"
    mkdir -p "$(dirname "$d")"
    cp -R "${TMP_DIR}/staged" "$d"
    echo "Synced to ${d}"
done
echo "  sha:   ${SHA}"
echo "  files: $(find "${TMP_DIR}/staged" -type f | wc -l | tr -d ' ')"
