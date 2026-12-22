---
name: load-customer
description: Load context on an existing customer engagement and brief the SA on where things stand. Use whenever the user opens a session by typing a customer name alone (e.g. "acme", "globex-corp"), says "load context" / "load", pastes a customers/ folder path, or asks "what's the status on X" / "open items for X" / "where are we with X". Treat any session-opener that names or points at a customer folder without a specific task as a request to load context. Produces a structured briefing — file inventory, latest activity, open items, suggested next step. Do NOT use for new customer creation (that's `/new-customer`).
arguments: customer-name-or-path
compatibility: Reads the local customer folder. Optionally pulls Slack channel activity if a `reference_<customer>_slack.md` memory exists with a channel ID.
model: sonnet
---

# Load Customer

Brief the SA on where things stand for: **$ARGUMENTS**

## Voice

This is an **internal deliverable** (sidekick → SA). Follow `@sa-persona.md` — internal voice. The SA is opening a session and wants to remember where they left off, not a polished customer report. Be concise, surface what's active, flag what's stale.

## Resolve the customer

`$ARGUMENTS` may be a name (`acme`), a slug variant (`globex-corp`, `globex corp`), or a full path (`/Users/.../customers/initech`). Normalize to a folder under `customers/` at the repo root.

If the folder doesn't exist:
- List the closest matches from `customers/` and ask which one. Don't guess.
- If the user clearly means a new customer (says "new", "create", "start"), point them at `/new-customer` and stop.

If `$ARGUMENTS` is empty or just `"load context"` / `"load"`, ask which customer — there's no good way to infer.

## What to do

The output is one markdown briefing. The SA reads it in 30 seconds, then steers the session. Optimize for *recall*, not completeness — surface what's active, mention what's archived, skip what's obvious.

### 1. Read the README first

If `customers/<name>/README.md` exists, treat it as the ground-truth workstream index. The SA wrote it; trust it for active vs archived workstreams and stakeholder names. You'll still scan filenames for what's *new since* the README was written.

If no README exists, build the picture from filenames and recent files alone. Don't fabricate a workstream index; just describe what you see.

### 2. Inventory the folder, but don't dump it

Walk the folder once. Group files by:
- **Active workstream** (named by README, or inferred from the most recent dated cluster)
- **Recent activity** (files modified in the last 14 days)
- **Archive / superseded** (anything in `archive/`, or files older than 30 days that aren't being touched)

Do not list every file. List the 3–6 most recent dated files (`YYYY-MM-DD-*.md/.html/.drawio`) and any directories that look like workstream containers (`call-transcripts/`, `*-benchmark-*/`, `archive/`).

### 3. Read the latest 1–2 files in full

The newest dated file usually says what's open. Read it. If it ends with a "Next Steps" / "Open Items" / "Status" section, those are the open items.

If the newest file is a deliverable draft (architecture, recommendation, assessment), note that the next move is probably *send it* or *get SA review*.

### 4. Check memory for Slack channel references

The project's auto-memory index (`MEMORY.md` under `~/.claude/projects/<this-project>/memory/`) may have an entry like `reference_<customer>_slack.md` with channel IDs. If one exists for this customer, *mention* it in the briefing and offer to pull recent channel activity — but don't pull it automatically. Slack pulls cost time and the SA may just want the file briefing.

### 5. Note tooling shortcuts

If the folder has `ch.sh`, `.env`, or a `benchmark.manifest`, mention them. These mean the customer is already set up for query forensics or benchmarks — the SA should know they don't need to re-bootstrap.

### 6. End with a suggested next step

One line. What does the latest file imply the SA should do next? Examples:
- "Latest file is a recommendation draft awaiting your review — say `review it` and I'll do a clean pass"
- "Last activity was 18 days ago. Stale. Want me to check the Slack channel for movement?"
- "Active benchmark in `2026-04-30-sizing-benchmark/` — run `/drafting-benchmark-assessment globex-corp` to write it up"

## Output template

Write the briefing as a chat response (not a file). Keep it tight — under ~40 lines unless the workstream is unusually rich.

```markdown
# Load: <customer-name>

**Last activity:** <date of newest file> (<N days ago>)
**Workstream:** <brief — from README if present, else inferred>
**Stakeholders:** <names — from README, else "unknown">

## Recent activity (last 14 days)

| Date | File | What it is |
|------|------|------------|
| YYYY-MM-DD | filename.md | one-line description |
| ... | ... | ... |

## Open items

- <bullet — pulled from the latest file's Next Steps / Open Items section, or inferred>
- <bullet>

## Tooling

- `ch.sh` present → query forensics ready
- `.env` present → benchmark-ready
- Slack channel ref in memory → say "pull slack" to fetch recent thread activity
- (omit any line that doesn't apply)

## Suggested next

<one line — what the latest file implies you should do>
```

## Examples

**Example 1 — terse opener, established customer:**

User: `acme`

You: read `customers/acme/`, find files going back to Feb, no README. Newest file is `2026-04-14-query-review.md`. Output the briefing showing query review as the latest workstream, the EAV anti-pattern flagged in that file as the open item, and "Latest is a query review — say `share with customer` if you want a Slack draft" as next.

**Example 2 — folder path opener, customer with README:**

User: `'~/ch-sa-sidekick/customers/globex-corp'`

You: read `README.md` first (it has the BI migration workstream documented). Combine with the last week of files (`2026-04-30-pushback-analysis.md`, `2026-04-30-sizing-benchmark/`). Briefing leads with the README's active workstream, then surfaces the new pushback analysis as the day's activity. Suggested next: "Read the pushback analysis to see what their data lead came back with. It's the active thread."

**Example 3 — stale customer:**

User: `umbrella-labs`

You: newest file is 25 days old. Briefing makes that visible up front (`Last activity: 2026-04-05 (25 days ago)`). Open items are whatever was flagged in the last file. Suggested next: "Stale. Want me to check the Slack channel or Notion for any activity since the last touchpoint?"

## What not to do

- Don't dump every file in the folder. The SA already knows the folder exists.
- Don't read every file in full. Only the newest 1–2.
- Don't auto-pull Slack — offer first. The SA may just want the file briefing.
- Don't produce customer-facing output. This is a briefing for the SA, not a deliverable.
- Don't re-summarize the README if it exists — quote/reference it instead. The SA wrote it.
- Don't invent stakeholders, dates, or workstream names. If you can't tell from the files, say "unknown".
