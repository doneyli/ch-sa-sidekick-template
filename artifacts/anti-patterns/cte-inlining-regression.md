# Anti-Pattern: CTE Inlining Regression

**Rule(s):** Real customer engagement lesson — no formal rule yet
**Severity:** High
**Frequency:** Common in complex analytics queries — especially dashboards with shared intermediate results

## The Problem

ClickHouse inlines Common Table Expressions (CTEs) at each reference point. Unlike Postgres or Snowflake (which may materialize CTEs), ClickHouse re-executes the full CTE subquery every time it's referenced.

```sql
-- What it looks like in customer code
WITH heavy_cte AS (
    SELECT
        tenant_id,
        sumMerge(total_revenue) AS revenue,
        uniqMerge(user_count) AS users
    FROM aggregated_metrics
    WHERE event_date BETWEEN '2024-01-01' AND '2024-12-31'
    GROUP BY tenant_id
)
SELECT
    a.tenant_id,
    a.revenue,
    a.users,
    a.revenue / b.revenue AS yoy_ratio
FROM heavy_cte a
JOIN heavy_cte b ON a.tenant_id = b.tenant_id  -- ← heavy_cte executes TWICE
```

## Why It's Bad

- **2x execution minimum** — Each reference to the CTE runs the full query again. Two references = two full scans + aggregations.
- **Cascading with chained CTEs** — If CTE_B references CTE_A twice, and CTE_C references CTE_B twice, you get 4x execution of CTE_A. Three levels deep with dual references = 8x. It compounds exponentially.
- **10x+ regression observed** — In a real customer engagement, a chain of 4 CTEs each referenced 2x caused a ~16x regression vs. the expected single-pass cost.
- **Not visible in EXPLAIN** — The query plan shows the CTE logic duplicated, but it's easy to miss the compounding effect without benchmarking.

## How to Detect

```sql
-- Check for CTEs referenced multiple times
-- Look for the pattern: WITH name AS (...) ... name ... name
-- In EXPLAIN output, look for duplicate subquery trees

EXPLAIN PLAN
WITH heavy_cte AS (SELECT ...)
SELECT ... FROM heavy_cte a JOIN heavy_cte b ...;

-- Count how many times each CTE name appears in the query text
-- (manual check — no system query for this)
-- Rule of thumb: if a CTE name appears 2+ times outside the WITH clause, investigate
```

## The Fix

### Option 1: Materialize as Temporary Table

```sql
-- Before (bad) — CTE referenced twice, executes twice
WITH heavy_cte AS (
    SELECT tenant_id, sum(revenue) AS revenue
    FROM metrics
    GROUP BY tenant_id
)
SELECT a.*, a.revenue / b.revenue
FROM heavy_cte a
JOIN heavy_cte b ON a.tenant_id = b.tenant_id;

-- After (good) — materialize once, read twice
CREATE TEMPORARY TABLE tmp_heavy AS
SELECT tenant_id, sum(revenue) AS revenue
FROM metrics
GROUP BY tenant_id;

SELECT a.*, a.revenue / b.revenue
FROM tmp_heavy a
JOIN tmp_heavy b ON a.tenant_id = b.tenant_id;

-- Cleanup (temp tables auto-drop on session end, but explicit is better)
DROP TABLE IF EXISTS tmp_heavy;
```

### Option 2: Restructure as Linear Chain

```sql
-- Before (bad) — CTE chain with multiple references
WITH base AS (...),
     enriched AS (SELECT ... FROM base JOIN base ...),  -- base runs 2x
     final AS (SELECT ... FROM enriched JOIN enriched ...)  -- enriched runs 2x → base runs 4x
SELECT * FROM final;

-- After (good) — linear chain, each CTE referenced once
WITH base AS (...),
     self_joined_base AS (
         SELECT a.*, b.other_col
         FROM base a
         JOIN (SELECT ... FROM metrics GROUP BY ...) b  -- inline instead of re-referencing
         ON a.id = b.id
     ),
     final AS (SELECT ... FROM self_joined_base)
SELECT * FROM final;
```

### Option 3: Use a Materialized View for Repeated Base Queries

If the heavy CTE represents a common aggregation pattern, consider a Materialized View:

```sql
-- Permanent solution for frequently-used base aggregations
CREATE MATERIALIZED VIEW mv_tenant_revenue
ENGINE = SummingMergeTree()
ORDER BY tenant_id
AS SELECT tenant_id, sum(revenue) AS revenue
FROM metrics
GROUP BY tenant_id;

-- Now queries read from the MV instead of re-aggregating
SELECT a.*, a.revenue / b.revenue
FROM mv_tenant_revenue a
JOIN mv_tenant_revenue b ON a.tenant_id = b.tenant_id;
```

## Verify the Fix

```sql
-- Compare read_rows and query_duration between CTE and materialized versions
SELECT
    query,
    read_rows,
    read_bytes,
    memory_usage,
    query_duration_ms
FROM system.query_log
WHERE type = 'QueryFinish'
  AND query LIKE '%tenant_revenue%'
ORDER BY event_time DESC
LIMIT 10;

-- read_rows should drop by ~Nx where N = number of duplicate CTE references eliminated
```

## References

- Real customer engagement: 4-level CTE chain caused 16x regression; fixed by materializing intermediate results as temporary tables
- Based on ClickHouse architecture: CTEs are syntactic sugar — the optimizer inlines them, unlike Postgres which can fence/materialize CTEs
- Note: There is an open feature request for CTE materialization hints in ClickHouse, but as of 24.x it's not implemented
