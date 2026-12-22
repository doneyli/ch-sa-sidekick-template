---
name: researching-slack
description: Search internal Slack for engineering-confirmed guidance when official docs are insufficient. Use ONLY AFTER /researching-clickhouse-docs returns gaps or inconclusive results. Evaluates signal quality (authority, recency, context, consensus, corroboration), detects supersession across threads, and clearly separates verified vs unverified findings.
arguments: topic-and-gaps
compatibility: Requires Slack MCP (mcp__plugin_slack_slack). Uses slack_search_public (default), slack_search_public_and_private (requires consent), slack_read_thread, slack_search_channels, slack_search_users, slack_read_user_profile.
model: sonnet
---

# Slack Research: Engineering-Confirmed Guidance

Search internal Slack for engineering-confirmed guidance on: **$ARGUMENTS**

## Purpose

This skill searches internal Slack for answers that exist outside official documentation - engineering confirmations, expert opinions, and field-tested guidance. It applies rigorous signal quality assessment to separate authoritative guidance from noise.

**This is a Level 2 source in the verification hierarchy.** Findings here never override official docs or best-practices rules. They supplement gaps.

## Core Principles

1. **Provenance is sacred.** Every finding carries a `[Source: Slack]` tag. When findings flow into downstream deliverables (assessments, emails, responses), this tag must travel with them. The SA must never wonder "where did this come from?"
2. **Unverified findings demand attention.** Findings that could NOT be corroborated against official docs are visually separated with a prominent warning banner - not buried in a table.
3. **Supersession detection.** Slack is unstructured - newer threads may silently invalidate older ones without linking back. When multiple threads discuss the same topic, the skill builds a chronological chain and flags which findings have been superseded.

## Voice

This is an **internal deliverable** (sidekick -> SA). Follow `@sa-persona.md` - internal voice. Present findings with signal quality assessments, flag conflicts and uncertainties, defer judgment on whether to use Slack findings in customer-facing output. Do NOT elevate Slack findings to customer-facing recommendations without SA approval.

## When to Use

- AFTER `/researching-clickhouse-docs` returns documentation gaps
- AFTER docs research finds thin or ambiguous coverage on a topic
- When a topic is known to be undocumented or rapidly evolving
- When a customer question touches behavior that engineers have discussed but not documented
- When invoked by `/drafting-technical-assessment` or `/reviewing-architecture` to fill gaps

## When NOT to Use

- As a first-pass research source (always start with `/researching-clickhouse-docs`)
- For topics well-covered in official docs (do not duplicate effort)
- For pricing, billing, or contractual questions (escalate to account team)
- For customer-specific operational questions (use `/analyzing-slack-thread` instead)
- When the SA needs a definitive answer - Slack findings are supplementary, not authoritative

## Instructions

### Step 0: Prerequisites Check (MANDATORY)

Before searching Slack, verify:

1. **Docs research was done first.** If no prior `/researching-clickhouse-docs` output exists in this conversation, STOP:
   > **PREREQUISITE MISSING** - This skill requires prior docs research. Run `/researching-clickhouse-docs [topic]` first to establish what the docs cover and where the gaps are.

2. **Slack MCP connectivity.** Run a test search using `mcp__plugin_slack_slack__slack_search_public` with query `"ClickHouse"` limit 1.
   - If it succeeds: proceed.
   - If it fails: STOP and warn:
     > **SLACK MCP DISCONNECTED** - Cannot search Slack. Check MCP connection status.

3. **Identify the gaps.** Extract the specific documentation gaps or unanswered questions from the prior docs research. List them explicitly - these are your search targets.

### Step 1: Channel Discovery

Use `mcp__plugin_slack_slack__slack_search_channels` to identify high-signal channels. Search for:
- "clickhouse" (engineering, support, product channels)
- "support" or "escalation" channels
- Topic-specific channels if the question is about a specific feature area

Classify discovered channels into signal tiers:

| Tier | Channel Type | Signal Quality |
|------|-------------|---------------|
| A | Engineering / core development - where CH engineers discuss internals | Highest |
| B | Solutions / support / field - SA channels, support escalation, customer success | High |
| C | General / community - broad channels, general discussion | Lower - requires corroboration |

**Cache channel IDs** for use in subsequent search passes. Do NOT skip this step - channel filtering dramatically improves result quality.

### Step 2: Pass 1 - Targeted Search

For each documentation gap identified in Step 0.3, formulate 2-3 search queries.

**Search strategy per gap:**

1. **Keyword search** in Tier A/B channels: Use specific ClickHouse terminology from the gap.
   ```
   query="[exact technical term] in:#[tier-a-channel]"
   ```

2. **Semantic search** (broader): Use a natural language question form.
   ```
   query="How does [feature] handle [specific behavior]?"
   ```

3. **Recency-filtered search**: Same keywords but with `after:` date filter (prefer last 12 months).
   ```
   query="[technical term] after:YYYY-MM-DD"
   ```

Execute all Pass 1 queries in **parallel** using `mcp__plugin_slack_slack__slack_search_public`.

Record results in the search log table.

**Private channel search**: If Pass 1 returns thin results and the topic warrants it, ask the SA:
> Pass 1 returned [N] results from public channels. Would you like me to also search private channels? This uses `slack_search_public_and_private` which searches DMs, private channels, and group DMs.

Wait for approval before using `mcp__plugin_slack_slack__slack_search_public_and_private`.

### Step 3: Thread Expansion

For every search hit that looks relevant (not just the matching message):

1. **Read the full thread** using `mcp__plugin_slack_slack__slack_read_thread` with the channel_id and message_ts from the search result.
2. **Look for the resolution** - the initial message is often a question; the answer is in the replies.
3. **Identify who replied** - note user IDs of respondents for authority assessment in Step 4.

This is the most critical step. A search hit that says "how do I configure X?" is useless on its own. The thread reply from an engineer saying "you need to set Y=Z" is the actual finding.

### Step 4: Authority Assessment

For each finding, assess the author's authority using `mcp__plugin_slack_slack__slack_read_user_profile` or `mcp__plugin_slack_slack__slack_search_users`:

| Authority Level | Criteria | Confidence Impact |
|----------------|----------|------------------|
| **A - ClickHouse Engineer** | Title contains: Engineer, Developer, Core Team, Kernel; Department: Engineering, R&D | Can reach MEDIUM (Level 2) |
| **B - ClickHouse PM/Product** | Title contains: Product Manager, PM, Product Lead | Can reach MEDIUM (Level 2) for roadmap/behavior questions |
| **C - ClickHouse SA/SE** | Title contains: Solutions Architect, Solutions Engineer, SE, Field Engineer | Can reach MEDIUM (Level 2) for usage patterns |
| **D - Internal (non-CH domain)** | ClickHouse employee, other department | LOW - treat as informed opinion |
| **E - External/Community** | Non-employee, customer, community member | LOW - requires independent corroboration |

**Profile lookup is mandatory** for any finding you plan to include in the output. Do not guess authority from the channel alone.

### Step 5: Signal Quality Scoring

For each finding that survived Steps 3-4, score on five dimensions:

| Dimension | Score | Criteria |
|-----------|-------|----------|
| **Authority** | A/B/C/D/E | From Step 4 |
| **Recency** | Fresh / Aging / Stale | Fresh: <6 months. Aging: 6-18 months. Stale: >18 months |
| **Context** | General / Situational | General: stated as a broad fact. Situational: given for a specific customer's config/version/scale |
| **Consensus** | Confirmed / Unconfirmed / Disputed | Confirmed: 2+ threads agree. Unconfirmed: single source. Disputed: conflicting answers found |
| **Corroboration** | Aligned / Neutral / Contradicts | Aligned: matches docs/rules. Neutral: docs are silent. Contradicts: conflicts with docs |

### Step 6: Supersession Detection

When multiple Slack threads are found on the same topic:

1. **Sort by date** (oldest to newest)
2. **Read each thread fully** - look for phrases like "this changed in X.Y", "we no longer do this", "ignore the old advice", or simply a newer answer that contradicts an older one without referencing it
3. **Build a timeline chain**: Thread A (2024-03) -> Thread B (2025-01, contradicts A) -> Thread C (2025-09, confirms B)
4. **Mark superseded threads explicitly**: tag with "SUPERSEDED by [newer thread link/date]"
5. **Only the most recent non-superseded finding gets used** as the active finding; superseded ones are shown for context in the timeline but marked as inactive

Supersession indicators to watch for:
- Explicit: "this was fixed in X.Y", "we changed this behavior", "the old approach no longer works"
- Implicit: a newer thread from a higher-authority source gives a different answer to the same question
- Version-bound: older advice tied to a specific version that the customer has moved past

### Step 7: Pass 2 - Conflict and Consensus Check (if needed)

If Pass 1 found relevant results, run a second search pass to:

1. **Check for conflicting opinions**: Search for the same topic with different keywords to see if other threads disagree.
2. **Check for newer information**: If findings are Aging/Stale, search with `after:` for more recent discussion.
3. **Check for version context**: If the finding mentions a specific version, search for the same topic + newer version numbers.

Skip Pass 2 if Pass 1 returned zero relevant results.

### Step 8: Confidence Mapping

Map each finding to the project's confidence framework:

| Slack Signal | Confidence | Verification Level | Condition |
|-------------|------------|-------------------|-----------|
| CH engineer + aligned with docs/rules | **HIGH** | Level 1 (elevated) | Engineer confirms what docs say - strengthens existing guidance |
| CH engineer + docs silent | **MEDIUM** | Level 2 | Engineering-confirmed but undocumented - flag as "not in docs" |
| CH SA/SE + docs silent | **MEDIUM** | Level 2 | Field-confirmed guidance - flag as "field experience, not documented" |
| CH engineer + stale (>18mo) | **MEDIUM with caveat** | Level 2 | Flag: "Verify for current version - guidance is [N] months old" |
| Non-engineer or community | **LOW** | Level 5 | Flag: "Unverified - verify independently before using" |
| Conflicting findings | **CONTESTED** | N/A | Flag the conflict, present both sides, do NOT pick a winner |
| Situational advice | **SITUATIONAL** | Level 2-3 | Flag: "Given for specific context: [context]. May not generalize" |

**Hard rule**: A Slack-only finding (docs silent) can NEVER reach HIGH confidence. Only when a Slack finding corroborates existing docs/rules can it be tagged HIGH.

### Step 9: Synthesize Output

Produce the output using the template below. **Split findings into two sections**: verified (corroborated by docs) and unverified (docs silent). This is the most important structural decision - the SA needs to immediately see what requires extra scrutiny.

---

## Output Template

```markdown
# Supplementary Slack Research: $ARGUMENTS

**Prerequisite:** This research supplements a prior `/researching-clickhouse-docs` pass. Findings below address documentation gaps only.

**Slack MCP:** CONNECTED
**Search scope:** [Public only / Public + Private (with SA consent)]

---

## Documentation Gaps Targeted

[List the specific gaps from the prior docs research that this Slack search targeted]

1. [Gap from docs research]
2. [Gap from docs research]

---

## Search Strategy

### Channels Searched
| Channel | Tier | Rationale |
|---------|------|-----------|
| #[channel-name] | A/B/C | [Why this channel is relevant] |

### Search Passes
| Pass | Gap # | Query | Results | Relevant |
|------|-------|-------|---------|----------|
| 1 | 1 | [query text] | [N hits] | [N relevant] |
| 1 | 1 | [query text] | [N hits] | [N relevant] |
| 2 | 1 | [conflict check query] | [N hits] | [N relevant] |

---

## Section 1: Verified Against Docs

Slack findings that **corroborate or extend** what official docs already say. These strengthen existing guidance.

### Gap 1: [Description]

#### Finding 1.1
- **Summary:** [What was said, in 1-3 sentences]
- **[Source: Slack - Level 2]** | #[channel] | [thread link or channel_id/message_ts] | [date]
- **Author:** [Name] | [Title/Role] | Authority: [A/B/C/D/E]
- **Signal Quality:**
  | Authority | Recency | Context | Consensus | Corroboration |
  |-----------|---------|---------|-----------|---------------|
  | [A-E] | [Fresh/Aging/Stale] | [General/Situational] | [Confirmed/Unconfirmed/Disputed] | Aligned |
- **Confidence:** HIGH - corroborates [doc URL or rule name]
- **Caveats:** [Any version dependency, scale considerations, etc.]

---

## Section 2: Unverified - SA Review Required

> **WARNING: NOT VERIFIED AGAINST OFFICIAL DOCS**
> The following findings come exclusively from Slack. They could not be
> corroborated with official documentation. Review carefully before using
> in customer-facing output. Check for version applicability and context
> specificity. These findings are tagged MEDIUM or LOW confidence and
> must not be presented to customers as authoritative.

### Gap 2: [Description]

#### Finding 2.1
- **Summary:** [What was said, in 1-3 sentences]
- **[Source: Slack - unverified]** | #[channel] | [thread link or channel_id/message_ts] | [date]
- **Author:** [Name] | [Title/Role] | Authority: [A/B/C/D/E]
- **Signal Quality:**
  | Authority | Recency | Context | Consensus | Corroboration |
  |-----------|---------|---------|-----------|---------------|
  | [A-E] | [Fresh/Aging/Stale] | [General/Situational] | [Confirmed/Unconfirmed/Disputed] | Neutral |
- **Confidence:** MEDIUM - Level 2 (engineering-confirmed, not in docs)
- **Caveats:** [Age warning, situation-specificity, version dependency, etc.]

---

## Supersession Timeline

[Include this section when multiple threads were found on the same topic across time]

### [Topic]
| Date | Thread | Author | Authority | Status |
|------|--------|--------|-----------|--------|
| 2024-03 | [link] | [Name] | [A-E] | SUPERSEDED by thread below |
| 2025-01 | [link] | [Name] | [A-E] | SUPERSEDED by thread below |
| 2025-09 | [link] | [Name] | [A-E] | **ACTIVE** - most recent |

**Supersession reason:** [e.g., "Behavior changed in v24.8 - older advice applied to v23.x only"]

---

## Conflicts Detected

[Include this section when findings contradict each other or contradict official docs]

| Topic | Position A | Position B | Resolution |
|-------|-----------|-----------|------------|
| [Topic] | [View + author + date] | [View + author + date] | **Unresolved - SA must decide** |

---

## Summary

| Gap | Findings | Best Signal | Verified? | Recommendation |
|-----|----------|------------|-----------|----------------|
| [Gap 1] | [N] | [Authority A, Fresh] | Yes - aligned with [doc/rule] | Safe to use |
| [Gap 2] | [N] | [Authority C, Aging] | No - docs silent | Use with caveat / SA review required |
| [Gap 3] | 0 | N/A | N/A | No Slack coverage found |
```

---

## Downstream Provenance Rule

When any downstream skill (assessment, email, Slack response) incorporates a finding from this skill, it MUST:

- Tag the recommendation with `[Source: Slack - Level 2]` or `[Source: Slack - unverified]`
- Include the thread link so the SA can check context
- Never present a Slack-only finding at HIGH confidence
- If the finding was from Section 2 (unverified), carry the warning forward

---

## Checklist Before Completing

- [ ] Verified docs research was done first (Step 0.1)
- [ ] Slack MCP connectivity confirmed (Step 0.2)
- [ ] Documentation gaps explicitly listed as search targets
- [ ] Channel discovery performed - not just blind keyword search
- [ ] Full threads read for every included finding (not just search snippets)
- [ ] Author profile looked up for every included finding
- [ ] Signal quality scored on all 5 dimensions for every finding
- [ ] Supersession detection performed when multiple threads found on same topic
- [ ] Findings split into Verified vs Unverified sections
- [ ] Unverified section has prominent warning banner
- [ ] Every finding tagged with `[Source: Slack]` for downstream traceability
- [ ] Confidence mapped per the framework (no Slack-only finding marked HIGH)
- [ ] Conflicts detected and presented without resolution
- [ ] Stale findings (>18 months) flagged
- [ ] Situational findings flagged with original context
- [ ] Zone C findings flagged for SA approval

---

## Example Search Strategies

### Example 1: Undocumented mutation behavior

Docs gap: "No documentation on max_dynamic_paths interaction with ALTER TABLE on tables >1B rows"

Pass 1 queries:
- `"max_dynamic_paths" "ALTER TABLE" in:#[engineering-channel]`
- `"max_dynamic_paths mutation" after:2025-01-01`
- `"How does max_dynamic_paths affect mutations on large tables?"`

Pass 2 (if results found):
- `"max_dynamic_paths" "billion rows"` (consensus check)
- `"dynamic paths" "ALTER" after:2025-06-01` (recency check)

### Example 2: ClickHouse Cloud networking edge case

Docs gap: "MSK connectivity in ca-central-1 not documented, only us-east-1 examples"

Pass 1 queries:
- `"MSK" "ca-central-1" in:#[support-channel]`
- `"MSK PrivateLink" "ClickHouse Cloud" after:2025-06-01`
- `"Kafka managed streaming" "connection timeout" in:#[engineering-channel]`

Pass 2:
- `"ca-central-1" "ClickHouse Cloud" "networking"` (broader region check)

### Example 3: Feature behavior across versions

Docs gap: "Docs describe lightweight deletes but not interaction with projections"

Pass 1 queries:
- `"lightweight delete" "projection" in:#[engineering-channel]`
- `"DELETE FROM" "projection" after:2025-01-01`
- `"Does lightweight delete work with projections?"`

Pass 2:
- `"lightweight delete" "known limitation"` (check for known issues)
- `"projection" "mutation" "delete"` (alternative terminology)
