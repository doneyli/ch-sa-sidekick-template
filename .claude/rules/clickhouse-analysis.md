---
paths:
  - "customers/**"
---

# ClickHouse Analysis Workflow

**Voice reminder**: All customer-facing analysis outputs should reflect the principal SA's voice — direct, methodology-grounded, casual-professional. See CLAUDE.md for voice guide.

## Priority Order

1. **Run `/clickhouse-best-practices`** — Check applicable rules FIRST. ClickHouse-specific behaviors (columnar storage, sparse indexes, merge tree mechanics) mean general DB intuition is often wrong.
2. **Corroborate with docs** — Use `/researching-clickhouse-docs` for thorough multi-pass research. Use raw `mcp__clickhouse-docs__search_clickhouse_knowledge_sources` only for quick single-fact lookups.
3. **General knowledge** — Connect concepts, handle edge cases not covered by rules.
4. **Web search** — Only for very recent features or gaps in other sources.

## Standard Questions (ask/verify before analysis)

- **ClickHouse version** — Affects available features and syntax
- **Cloud vs self-managed** — Affects recommendations and available settings
- **Data volume and growth rate** — Informs partitioning and retention strategies
- **Query latency requirements** — SLA targets for optimization decisions
- **Current bottleneck** — CPU, memory, disk I/O, or network

## Problem-Type Quick Reference

| Problem Type | Rules to Check | Key Questions |
|---|---|---|
| Schema Design | `schema-pk-*`, `schema-types-*`, `schema-partition-*` | Query patterns? Cardinality? |
| Query Performance | `query-join-*`, `query-index-*`, `query-mv-*` | EXPLAIN output? Data volume? |
| Insert/Update | `insert-batch-*`, `insert-mutation-*`, `insert-async-*` | Rate? Batch size? Update frequency? |
| Incidents | Buffer, merge, replication rules | Timeline? Metrics? What changed? |

## Verification Requirements by Output Type

Every customer-facing skill must meet minimum verification gates. This table is the source of truth.

| Output Type | Best Practices | Docs Research | Confidence Levels | Tradeoffs |
|---|:---:|:---:|:---:|:---:|
| Slack response | YES | YES (Tier 1 min) | YES | If design decision |
| Email response | YES | YES | YES | If design decision |
| Technical assessment | YES | YES (Tier 2 deep) | YES | YES |
| Architecture review | YES | YES (Tier 2 deep) | YES | YES |
| Migration guide | YES | YES | YES | YES |
| Query review | YES | YES | YES | If multiple paths |
| Benchmark assessment | YES | YES (baseline claims) | YES | YES |
| Config review | YES | YES | YES | If multiple valid configs |
| SQL conversion | YES | YES (CH-specific functions) | YES | N/A |

## Documentation Gap Protocol

When docs research returns gaps (findings with no official documentation):

1. **State what is NOT documented** - explicitly name the gap
2. **Assign LOW confidence** to any recommendation in the gap area
3. **Search Slack for engineering guidance** - invoke `/researching-slack` with the specific gaps to search internal Slack for engineering-confirmed answers. If Slack MCP is unavailable, fall back to: test in dev, check GitHub issues, consult engineering directly
4. **Escalate if Zone C** - if the gap is in petabyte-scale, edge-case, or rapidly-changing territory, recommend expert consultation. Do not guess.
