# Anti-Pattern: GROUPING SETS Blocks Projection Usage

**Rule(s):** Real customer engagement lesson — no formal rule yet
**Severity:** High
**Frequency:** Moderate — appears in analytics dashboards that need multiple aggregation levels in a single query

## The Problem

Queries using `GROUPING SETS`, `ROLLUP`, or `CUBE` cannot use projections. ClickHouse's query optimizer bypasses projections entirely when these operators are present, falling back to full table scans.

```sql
-- What it looks like in customer code

-- Projection exists for this exact aggregation pattern:
ALTER TABLE events ADD PROJECTION proj_daily_metrics (
    SELECT
        tenant_id,
        event_date,
        count() AS cnt,
        sum(amount) AS total
    GROUP BY tenant_id, event_date
);

-- But this query does NOT use the projection:
SELECT
    tenant_id,
    event_date,
    count() AS cnt,
    sum(amount) AS total
FROM events
GROUP BY GROUPING SETS (
    (tenant_id, event_date),
    (tenant_id),
    ()
);
```

## Why It's Bad

- **Projections are the primary pre-aggregation mechanism** — They store physically pre-aggregated data, reducing scans from billions of rows to thousands.
- **GROUPING SETS bypasses this entirely** — The query reads raw data and aggregates from scratch, even when a matching projection exists.
- **False sense of optimization** — The customer creates projections expecting speedup, but queries still scan full parts because GROUPING SETS triggers a different code path.
- **Silent performance degradation** — No error or warning. The query runs, just 10-100x slower than it should be.

## How to Detect

```sql
-- Check if a query is using projections
EXPLAIN indexes = 1
SELECT tenant_id, event_date, count(), sum(amount)
FROM events
GROUP BY GROUPING SETS ((tenant_id, event_date), (tenant_id), ());

-- Look for: "Projection" in the output
-- If absent despite a matching projection existing, GROUPING SETS is blocking it

-- Verify the projection exists
SELECT name, sorting_key, type
FROM system.projection_parts
WHERE table = 'events' AND active;

-- Compare read_rows: projection query vs GROUPING SETS query
-- The GROUPING SETS version will read orders of magnitude more rows
```

## The Fix

Split the `GROUPING SETS` query into separate queries per grouping level, each of which CAN use projections.

```sql
-- Before (bad) — GROUPING SETS blocks projection
SELECT
    tenant_id,
    event_date,
    count() AS cnt,
    sum(amount) AS total
FROM events
GROUP BY GROUPING SETS (
    (tenant_id, event_date),
    (tenant_id),
    ()
);

-- After (good) — separate queries, each can use projections
-- Level 1: tenant_id + event_date
SELECT
    tenant_id,
    event_date,
    count() AS cnt,
    sum(amount) AS total
FROM events
GROUP BY tenant_id, event_date

UNION ALL

-- Level 2: tenant_id only
SELECT
    tenant_id,
    NULL AS event_date,
    count() AS cnt,
    sum(amount) AS total
FROM events
GROUP BY tenant_id

UNION ALL

-- Level 3: grand total
SELECT
    NULL AS tenant_id,
    NULL AS event_date,
    count() AS cnt,
    sum(amount) AS total
FROM events;
```

### Alternative: Use Materialized Views Instead of Projections

If the application requires a single-query result with grouping levels, consider MVs that pre-compute each level:

```sql
-- MV for tenant+date level
CREATE MATERIALIZED VIEW mv_by_tenant_date
ENGINE = SummingMergeTree()
ORDER BY (tenant_id, event_date)
AS SELECT tenant_id, event_date, count() AS cnt, sum(amount) AS total
FROM events GROUP BY tenant_id, event_date;

-- MV for tenant level
CREATE MATERIALIZED VIEW mv_by_tenant
ENGINE = SummingMergeTree()
ORDER BY tenant_id
AS SELECT tenant_id, count() AS cnt, sum(amount) AS total
FROM events GROUP BY tenant_id;

-- Application reads from MVs with UNION ALL
SELECT tenant_id, event_date, cnt, total FROM mv_by_tenant_date
UNION ALL
SELECT tenant_id, NULL, cnt, total FROM mv_by_tenant
UNION ALL
SELECT NULL, NULL, sum(cnt), sum(total) FROM mv_by_tenant;
```

## Verify the Fix

```sql
-- EXPLAIN the split queries — should show "Projection" in output
EXPLAIN indexes = 1
SELECT tenant_id, event_date, count(), sum(amount)
FROM events
GROUP BY tenant_id, event_date;

-- Compare read_rows
SELECT
    query,
    read_rows,
    query_duration_ms,
    ProfileEvents['SelectedRows'] AS selected_rows
FROM system.query_log
WHERE type = 'QueryFinish'
  AND (query LIKE '%GROUPING SETS%' OR query LIKE '%UNION ALL%')
ORDER BY event_time DESC
LIMIT 10;

-- The UNION ALL version should show dramatically fewer read_rows
-- if projections are being utilized
```

## References

- Real customer engagement: GROUPING SETS queries were 50x slower than expected despite matching projections existing; fixed by splitting into UNION ALL
- Based on ClickHouse architecture: Projections are selected during query planning; GROUPING SETS triggers a code path that doesn't consider projection candidates
- Note: This behavior may change in future ClickHouse versions — check release notes for projection + GROUPING SETS support
