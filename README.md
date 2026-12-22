# SA Sidekick Template

A junior Solutions Architect for your coding agent. It does the docs research, drafts customer deliverables, builds Langfuse POVs and enablement decks, checks ClickHouse best practices, and keeps every engagement in one folder. The SA makes the architecture calls. The sidekick does the legwork.

Built for SAs working **Langfuse** (LLM observability, evals, prompt management) with **ClickHouse** underneath: self-hosted Langfuse stores its traces in ClickHouse, so the same method covers both.

## Works in any harness

Nothing here is tied to one agent. Point Claude Code, Codex, Cursor, or another harness at the folder and it picks up the same instructions and skills:

| What | Where | Read by |
|------|-------|---------|
| Operating manual | `AGENTS.md` (canonical), `CLAUDE.md` (symlink to it) | Claude Code, Codex, Cursor, any harness that reads `AGENTS.md` |
| Skills | `.claude/skills/` and `.agents/skills/` (identical) | Claude Code reads the first, Codex the second. Elsewhere, open a skill's `SKILL.md` |
| Credential hooks | `.claude/settings.json` + `.claude/hooks/`; `.codex/hooks/` + `.codex/hooks.json.example` | Claude Code, Codex |
| MCP servers | Your harness config (below) | Each harness |

Skills are plain Markdown plus scripts, so switching harness costs nothing: same skills, same customer folders, same output.

## Quick start

### 1. Create your copy

Click **Use this template** on GitHub, or:

```bash
git clone https://github.com/doneyli/ch-sa-sidekick-template.git my-sa-sidekick
cd my-sa-sidekick
```

### 2. Prerequisites

- Node.js (for `npx`) or Bun: the Langfuse CLI runs through them with no global install
- `jq`: the credential hooks need it
- Python 3: the POV and deck skills use it
- `clickhouse client`: only for ClickHouse benchmarks and query work

### 3. Install the ClickHouse best-practices rules

```bash
npx skills add clickhouse/agent-skills
```

This installs `/clickhouse-best-practices` (28 field-validated rules) for the agents you pick. Every ClickHouse analysis runs it first.

### 4. Connect the docs MCP servers

Both need no sign-in.

**Claude Code**

```bash
claude mcp add --transport http langfuse-docs https://langfuse.com/api/mcp --scope user
claude mcp add --transport http clickhouse-docs https://clickhouse.mcp.kapa.ai/ --scope user
```

**Codex**

```bash
codex mcp add langfuse-docs --url https://langfuse.com/api/mcp
codex mcp add clickhouse-docs --url https://clickhouse.mcp.kapa.ai/
```

**Cursor and other MCP clients** (`mcp.json`, streamable HTTP):

```json
{
  "mcpServers": {
    "langfuse-docs": { "url": "https://langfuse.com/api/mcp" },
    "clickhouse-docs": { "url": "https://clickhouse.mcp.kapa.ai/" }
  }
}
```

Langfuse setup for more clients: [Langfuse docs MCP server](https://langfuse.com/docs/docs-mcp).

### 5. Connect your Langfuse project

**CLI** (every call goes through the wrapper):

```bash
cp templates/langfuse.env.example langfuse.env    # fill in a project key pair and host
templates/langfuse-connect.sh --check             # runner, host, auth
```

`langfuse.env` is gitignored, and the hooks stop the agent from reading it.

**Authenticated Langfuse MCP server** (evaluators, alerts, metrics, dashboards, prompts). Use the secret key of an organization API key, or a project key:

```bash
# Claude Code. Replace the host with us. / jp. / hipaa. / your self-hosted domain.
claude mcp add --transport http langfuse https://cloud.langfuse.com/api/public/mcp \
  --header "Authorization: Bearer {your-secret-key}"
```

```toml
# Codex: ~/.codex/config.toml
[mcp_servers.langfuse]
url = "https://cloud.langfuse.com/api/public/mcp"
http_headers = { "Authorization" = "Bearer {your-secret-key}" }
```

Keep the key in user-level config. Never commit it in a project MCP file. Cursor and other clients: [Langfuse MCP server setup](https://langfuse.com/docs/api-and-data-platform/features/mcp-server).

### 6. Wire the hooks

- **Claude Code**: nothing to do. `.claude/settings.json` registers them.
- **Codex**: copy `.codex/hooks.json.example` to your Codex hooks config and replace `<repo>` with this folder's absolute path.

### 7. Set up your voice

```bash
cp templates/sa-persona.example.md sa-persona.md
```

Edit it with your name and how you write. It sets the tone of every customer-facing draft.

### 8. Optional: weekly insights

Install the [Langfuse x Claude Code observability plugin](https://langfuse.com/integrations/other/claude-code). It sends your sessions to your own Langfuse project, which is what `/generating-weekly-insights` reads.

### 9. Try it

- "Research how Langfuse handles PII masking on self-hosted, then draft an email reply"
- "Load acme" (after you create `customers/acme/`)
- "Build a Langfuse POV for acme, self-hosted Enterprise"
- "Review this query: SELECT * FROM events WHERE user_id = 123"

## Skills

Listed by how often they're used in practice. `/name` is Claude Code syntax; elsewhere, name the skill in the prompt.

### Start here

| Skill | What it does |
|-------|-------------|
| `/langfuse-research` | Multi-pass Langfuse docs research with gap analysis. Runs before any Langfuse answer |
| `langfuse` | Vendored upstream Langfuse Agent Skill: CLI, instrumentation, prompts, datasets, evals |
| `/drafting-email-response` | Customer email reply in your voice, Gmail copy-paste ready |
| `/langfuse-pov` | Langfuse POV doc, shared requirements tracker, and kickoff deck from one `pov.json` |
| `/researching-slack` | Engineering-confirmed guidance from internal Slack when the docs have gaps |
| `/drafting-slack-response` | Concise Slack reply in your voice |

### Langfuse track

| Skill | What it does |
|-------|-------------|
| `/langfuse-academy-deck` | Langfuse Foundations deck from the public Academy: drift check, refresh, HTML, .pptx, PDF |

### Shared core

| Skill | What it does |
|-------|-------------|
| `/load-customer` | Briefing on where an engagement stands |
| `/preparing-meeting` | Questions, agenda, and red flags before a call |
| `/analyzing-call-transcript` | Decisions, action items, and follow-ups from a transcript |
| `/drafting-post-meeting-followup` | Transcript to follow-up email in one pass |
| `/tracking-follow-up-items` | Open items and information gaps |
| `/analyzing-slack-thread` | Situation analysis from a Slack thread |
| `/generating-diagrams` | Architecture diagrams as editable `.drawio` files |
| `/drafting-training-notes` | Workshop content by skill level |
| `/generating-weekly-insights` | End-of-week report from your Langfuse traces |

### ClickHouse track

| Skill | What it does |
|-------|-------------|
| `/clickhouse-best-practices` | 28 rules, installed in step 3. Always first |
| `/researching-clickhouse-docs` | Multi-pass ClickHouse docs research with gap analysis |
| `/reviewing-queries` | Quick query optimization wins |
| `/drafting-technical-assessment` | Full assessment: root cause, rules check, recommendations, rollback |
| `/executing-benchmark` | Manifest-driven benchmark against a service |
| `/drafting-benchmark-assessment` | MD + HTML report from benchmark results |
| `/reviewing-architecture` | Deployment review with Green/Yellow/Red scoring |
| `/reviewing-configuration` | Configuration audit against best practices |
| `/drafting-migration-guide` | Step-by-step migration with rollback |
| `/converting-sql` | SQL from Snowflake, Postgres, MySQL, or BigQuery to ClickHouse |
| `/drafting-poc-plan` | ClickHouse POC milestones, success criteria, timeline |

## Workflows

**Langfuse question from a customer**: `/langfuse-research`, then `/researching-slack` if the docs leave a gap, then `/drafting-email-response` or `/drafting-slack-response`.

**Demos, workshops, and eval work**: the `langfuse` skill with the CLI wrapper and the authenticated MCP server to seed data, instrument apps, and set up evaluators.

**Langfuse POV**: `/langfuse-pov` to create, `--update` after each call, `--weekly` for the status email.

**Enablement session**: `/langfuse-academy-deck --check`, then `--refresh` if the Academy changed.

**ClickHouse benchmark**: `cp templates/customer.env.example customers/<name>/.env`, write `customers/<name>/benchmark.manifest`, then `/executing-benchmark <name>` and `/drafting-benchmark-assessment <name>`.

**Weekly insights**: `templates/weekly-insights-extract.sh --days 7 --output-dir insights/`, then `/generating-weekly-insights`.

## Project structure

```
my-sa-sidekick/
├── AGENTS.md                  # Operating manual (canonical)
├── CLAUDE.md -> AGENTS.md
├── sa-persona.md              # Your voice (create from templates/, gitignored)
├── langfuse.env               # Your Langfuse keys (create from templates/, gitignored)
├── .claude/
│   ├── skills/                # Skills for Claude Code
│   ├── rules/                 # Auto-loaded analysis rules
│   ├── hooks/                 # Credential and output-quality hooks
│   └── settings.json          # Registers the hooks
├── .agents/skills/            # Same skills, for Codex and others
├── .codex/hooks/              # Hooks for Codex (+ hooks.json.example)
├── templates/                 # CLI wrappers, benchmark runner, env and persona examples
├── langfuse-assets/customer-enablement/academy-foundations/   # Foundations deck content
├── artifacts/anti-patterns/   # ClickHouse anti-pattern one-pagers
├── customers/                 # One folder per engagement (gitignored)
└── insights/                  # Weekly reports (gitignored)
```

## Credential safety

Credentials live in gitignored files and reach Langfuse or ClickHouse only through the scripts in `templates/` (`langfuse-connect.sh`, `clickhouse-connect.sh`, `benchmark-query-optimization.sh`). The hooks block the agent from reading `.env` files directly. They are guardrails, not a sandbox.

## Keeping current

This repo is published from a maintainer's working repo, and synced folders are overwritten on each sync. Your copy from **Use this template** doesn't update itself: copy in upstream changes when you want them. The vendored Langfuse skill refreshes with `templates/langfuse-skill-sync.sh`.
