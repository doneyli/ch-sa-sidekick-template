---
name: drafting-slack-response
description: Generate a concise, customer-friendly Slack response. Use when replying to a customer in Slack, when drafting a quick technical answer, when an internal Slack response is needed for an account team, or when any Slack message needs to be customer-appropriate and concise.
arguments: optional customer-name or topic
model: sonnet
---

# ClickHouse Slack Response

Generate a concise Slack response for: **$ARGUMENTS**

## Instructions

0. **If the response involves a technical recommendation** (not just logistics/scheduling):
   - Invoke `/clickhouse-best-practices` FIRST to check applicable rules
   - Invoke `/researching-clickhouse-docs` (Tier 1 quick lookup) to corroborate and fill gaps
   - If either returns documentation gaps, flag them in the response
1. If a full assessment exists, summarize key points
2. Keep response under 500 words (ideal: 200-300)
3. Lead with the answer/recommendation
4. Include copy-paste SQL when relevant
5. End with clear next steps

## Voice

This is a **customer-facing deliverable**. Follow `@sa-persona.md` — deliverable voice, **Slack channel**.

- **Mirror the customer's tone** — if they're casual, match it. If they opened with "hey", respond with "Hey [Name]!"
- **Pick up their language** — if they said "our ingestion pipeline is choking", use "pipeline" and "choking" in your response, not "data loading process is experiencing issues"
- **Casual by default** — Slack is a conversation, not a document. No sign-off needed.

## Response Template

```markdown
Hey [Name]!

[1-2 sentence TL;DR — the answer, not the preamble]

**Confidence:** [High/Medium/Low] - [basis: rule name, doc URL, or "general knowledge"]

**Why it happens**: [Root cause in plain terms, ClickHouse jargon is fine]

**The fix**: [What to do, with context on why]

**Tradeoff**: [If design decision: what you gain vs. what you give up]

**Alternative**: [If relevant: brief note on when you'd choose differently]

```sql
-- Copy-paste ready, not fragments
ALTER TABLE ...
```

**Verify it's working**:
```sql
EXPLAIN indexes=1 SELECT ...
```

[If version-dependent]: Note: This requires ClickHouse X.X+

**Quick checklist**:
- [ ] [Action item]
- [ ] [Action item]

[If need more info]:
To nail this down, could you share:
- [Specific question]
- [Specific question]

Happy to dig deeper / Let me know if you want to hop on a call.
```

## Slack-Specific Structure

- Keep response under 500 words (ideal: 200-300)
- Lead with TL;DR, the answer, not the preamble
- Include copy-paste SQL when relevant
- End with clear next steps or engagement offer

## Slack Formatting Rules (Hard Requirements)

Slack's mrkdwn parser does NOT render Markdown tables. Pasting `| col1 | col2 |` syntax shows up as literal pipe characters and breaks readability. Always convert comparative or tabular data to bullets.

- **Never use Markdown tables** (`|---|---|` syntax). Always use bullets instead.
- **Comparative data**: format as `- key: value A vs value B (N% difference / Nx speedup)` on one bullet per row.
- **Multi-column tables**: collapse to bullets with inline key/value pairs. Example: `- limit=100: default 6.4s vs fields="core" 750ms (8.5x speedup)` instead of a three-column table.
- **Code blocks render fine** in Slack and should be used for SQL, Python, JSON, and shell commands.
- **Bullet lists render fine** with `-` or `•`. Indent with two spaces for nesting.
- **Bold** (`*text*` in mrkdwn, but `**text**` Markdown auto-converts on paste) and inline code (backticks) render correctly.
- **Markdown links** `[text](url)` auto-convert to Slack's `<url|text>` format on paste in most clients, so they're safe to use in drafts.
- **Em dashes**: do not use. Use regular dashes, colons, or reword.

When the source material (a research output, an assessment) is in table form, convert before pasting. Do NOT leave tables in the response draft.

## Common Patterns

### Quick Schema Advice
```markdown
Hey [Name]! For [use case], I'd recommend:

```sql
ORDER BY (col1, col2, col3)
```

This works because [brief explanation]. Per `schema-pk-*` best practices, [key point].
```

### Query Optimization
```markdown
The slow performance is due to [root cause].

Try this instead:
```sql
-- Optimized query
```

This avoids [problem] by [solution]. Verify with:
```sql
EXPLAIN indexes=1 SELECT ...
```
```

### Need More Info
```markdown
Hey [Name]! To nail this down I need a bit more context:

1. What's your ClickHouse version? (Cloud or self-managed?)
2. Can you share the table DDL (`SHOW CREATE TABLE`)?
3. What's your typical query pattern?

In the meantime, the general guidance is [brief answer with caveat].
```

## Checklist

- [ ] Response is under 500 words
- [ ] SQL examples are copy-paste ready
- [ ] Clear next steps provided
- [ ] Version requirements noted if applicable
- [ ] Voice matches `@sa-persona.md` deliverable voice
- [ ] Technical claims verified against best-practices rules or docs
- [ ] Confidence level stated for technical recommendations
- [ ] Tradeoffs noted if response involves a design choice
- [ ] **No Markdown tables** in the response body (Slack doesn't render them on paste). Comparative data lives in bullets.
- [ ] No em dashes

## Review Before Sending

- [ ] SA has reviewed all technical claims and can explain each from memory
- [ ] Confidence levels accurate (not inflated)
- [ ] Any Zone B/C content flagged for extra review
- [ ] Verified response renders cleanly when pasted into Slack (no broken tables, no em dashes, links convert correctly)
