---
name: researching-clickhouse-docs
description: Perform thorough multi-pass documentation research with gap analysis for ClickHouse questions. Use when a customer asks a complex ClickHouse question, when you need to verify behavior against official docs, when a single search is insufficient, or when researching features, privileges, or compatibility across versions.
arguments: question
compatibility: Requires ClickHouse Docs MCP (mcp__clickhouse-docs). Mandatory connectivity check before research begins.
model: sonnet
---

# ClickHouse Documentation Research

Perform comprehensive documentation research for: **$ARGUMENTS**

## Purpose

This skill enforces a systematic multi-pass search approach to:
- Find documented facts across multiple related topics
- Identify documentation gaps explicitly
- Distinguish between documented facts and inferences
- Discover related concepts that single queries miss

## Instructions

### Step 0: MCP Connectivity Check (MANDATORY)

Before doing ANY research, run a single test query using `mcp__clickhouse-docs__search_clickhouse_knowledge_sources` with the query `"ClickHouse MergeTree"`.

- **If the call succeeds** (returns results): Proceed to Step 1.
- **If the call fails, errors, or times out**: **STOP and warn the user:**
  > **MCP DISCONNECTED** — The ClickHouse docs MCP server is not responding. You may need to re-authenticate. Run `claude mcp list` (Claude Code) or `codex mcp list` (Codex) to check status.
  >
  > I can continue with web search, but results will NOT come from the official docs corpus and may be outdated. Proceed? (y/n)

  **Wait for the user to respond** before continuing. Do NOT silently fall back to web search.

### Step 1: Complexity Triage

Before decomposing, classify the query complexity:

**Tier 1 - Quick Lookup**: The query targets a single concept and asks for a single fact (default value, syntax, yes/no, function signature, term definition). Can be answered with 1-2 direct searches.

Examples: "What is the default value of max_threads?", "MergeTree", "Does ClickHouse support QUALIFY?", "DETACH vs DROP syntax"

**Tier 2 - Deep Research**: The query involves multiple concepts, cross-feature interaction, version differences, architecture decisions, troubleshooting, or was invoked by another skill. Use the full decomposition workflow.

Examples: "How do mutations interact with max_dynamic_paths on a 2B-row table?", "MSK networking options for ClickHouse Cloud", "What privilege hierarchy governs ALTER TABLE DROP PARTITION?"

State your classification: **Triage: Tier [1/2] - [one-line reason]**

Then follow the corresponding path below.

**Escalation**: If Tier 1 search returns thin, contradictory, or ambiguous results, escalate:
> **Escalated from Tier 1 to Tier 2 - [reason]**

---

## Tier 1 Path: Quick Lookup

### Step 2: Targeted Search

Formulate 1-2 direct search queries from the question. Execute via `mcp__clickhouse-docs__search_clickhouse_knowledge_sources` (parallel if 2 queries). Do NOT decompose into sub-questions.

### Step 3: Quick Answer

Produce the compact output using the **Quick Lookup Output Template** below. No gap analysis, no follow-up searches. Still tag sources and include URLs.

### Quick Lookup Output Template

```markdown
# Quick Lookup: $ARGUMENTS

**Triage: Tier 1 - [one-line reason]**

| Source | Status |
|--------|--------|
| ClickHouse Docs MCP | [CONNECTED / DISCONNECTED] |

## Answer

**Confidence: [High / Medium / Low]**

[Direct answer, 1-5 sentences]

> [Key excerpt from docs]
> - Source: [MCP / Web] - [URL]

### Verification
- [How to verify if applicable]
```

---

## Tier 2 Path: Deep Research

### Step 2: Decompose the Question

Break down the question into 4-5 specific sub-questions. ALWAYS include:

1. **Direct query**: The literal question being asked
2. **Privilege/Permission query**: Related access control or privileges (if applicable)
3. **Alternative approaches**: Other ways to accomplish the same goal
4. **Settings/Configuration**: Relevant server or session settings
5. **Version-specific behavior**: Version requirements or behavioral changes

**Example decomposition** for "What privilege is required for ALTER TABLE DROP PARTITION?":
- "DROP PARTITION privilege ClickHouse"
- "ALTER TABLE privileges hierarchy ClickHouse"
- "DETACH PARTITION vs DROP PARTITION ClickHouse"
- "partition management permissions ClickHouse"
- "ALTER privilege requirements ClickHouse"

### Step 3: Execute Parallel Searches

**MANDATORY**: Use the MCP tool `mcp__clickhouse-docs__search_clickhouse_knowledge_sources` to run ALL sub-questions **simultaneously** (parallel tool calls).

Record the number of results for each query.

### Step 4: Analyze Results for Gaps

After receiving search results, explicitly check:

- [ ] Is the direct answer documented?
- [ ] Are privilege requirements clearly stated?
- [ ] Is there a hierarchy or inheritance documented?
- [ ] Are there undocumented assumptions?
- [ ] What related topics are mentioned but not explained?

### Step 5: Follow-up Searches

Run additional searches for:
- Concepts mentioned in initial results that need clarification
- Alternative terminology discovered
- Related settings or features referenced

### Step 6: Synthesize Findings

Categorize all findings into:
- **Documented** (high confidence) - Direct quotes/references with URLs
- **Inferred** (medium confidence) - Logical deductions from documented facts
- **Gaps** (unknown) - Questions that cannot be answered from docs

### Deep Research Output Template

```markdown
# Documentation Research: $ARGUMENTS

**Triage: Tier 2 - Deep Research - [one-line reason]**

## Search Strategy

### Sub-questions Generated
| # | Query | Results |
|---|-------|---------|
| 1 | [Query text] | [# results or "no results"] |
| 2 | [Query text] | [# results or "no results"] |
| 3 | [Query text] | [# results or "no results"] |
| 4 | [Query text] | [# results or "no results"] |
| 5 | [Query text] | [# results or "no results"] |

---

## Source Status

| Source | Status |
|--------|--------|
| ClickHouse Docs MCP | [CONNECTED / DISCONNECTED - if disconnected, note that results below are from web search] |
| Web Search | [USED / NOT USED] |
| General Knowledge | [USED / NOT USED] |

> If MCP was disconnected, a warning was shown and the user approved continuing with alternative sources.

---

## Documented Facts (High Confidence)

These findings come directly from official documentation:

| Finding | Source | URL |
|---------|--------|-----|
| [Fact 1] | [MCP / Web / General] | [URL or "N/A"] |
| [Fact 2] | [MCP / Web / General] | [URL or "N/A"] |

### Key Documentation Excerpts

> [Direct quote from docs]
> - Source: [MCP / Web] - [URL]

---

## Inferences (Medium Confidence)

Logical deductions based on documented patterns:

| Inference | Reasoning | Based on |
|-----------|-----------|----------|
| [Inference 1] | Based on [documented fact], we can infer... | [Source + URL] |
| [Inference 2] | By analogy with [similar feature]... | [Source + URL] |

---

## Documentation Gaps

Information that **cannot be found** in official documentation:

- [ ] [Gap 1: What's missing and why it matters]
- [ ] [Gap 2: What's missing and why it matters]

### Recommendations for Gaps
- [How to work around or verify the gap - e.g., test in dev, check source code, ask community]

---

## Follow-up Searches

Additional searches triggered by initial findings:

| Discovered Concept | Query | Results |
|-------------------|-------|---------|
| [Concept] | [Query] | [Summary of findings] |

---

## Answer

### Confidence Level: [High / Medium / Low]

[Clear answer to the original question]

### Caveats
- [Any limitations or version dependencies]
- [Gaps that affect the answer]

### Verification Steps
- [How to verify this answer in practice]
```

---

## When to Use This Skill

- Complex documentation questions where a single search is insufficient
- Questions involving privileges, permissions, or access control
- Questions about feature interactions or compatibility
- Any question where the first search didn't provide a complete answer
- When performing customer assessments (invoked automatically by `/drafting-technical-assessment`)
- Simple single-fact lookups (will be triaged to Tier 1 automatically)

## Checklist Before Completing

- [ ] Ran MCP connectivity check (Step 0)
- [ ] If MCP was down: warned the user and got explicit approval before using web search
- [ ] Performed complexity triage and stated tier with reason
- [ ] Tier 1: ran 1-2 targeted searches; Tier 2: generated at least 4 sub-questions and ran parallel searches
- [ ] **Every finding has a source tag (MCP / Web / General) and a URL**
- [ ] Source Status table is filled in at the top of the output
- [ ] Tier 2 only: explicitly identified documentation gaps; distinguished documented facts from inferences
- [ ] Provided confidence level for the answer
- [ ] Included verification steps
