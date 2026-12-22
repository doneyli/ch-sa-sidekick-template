# Anti-Pattern: ORDER BY on Unique/High-Cardinality IDs

**Rule(s):** `schema-pk-cardinality-order`, `schema-pk-prioritize-filters`
**Severity:** Critical
**Frequency:** Very common — appears in nearly every new customer schema review

## The Problem

Using unique or high-cardinality columns (UUIDs, auto-increment IDs, snowflake IDs) as the first column in the MergeTree `ORDER BY` key.

```sql
-- What it looks like in customer code
CREATE TABLE events (
    event_id UUID,
    tenant_id UInt32,
    event_date Date,
    event_type LowCardinality(String),
    payload String
) ENGINE = MergeTree()
ORDER BY (event_id, tenant_id, event_date)  -- ← event_id first
```

## Why It's Bad

ClickHouse's sparse index stores one entry per `index_granularity` rows (default: 8192). The first ORDER BY column determines how data is sorted and how the sparse index partitions granules.

When the first column is unique (UUID, auto-increment):
- **Every granule contains unique values** — the sparse index can't skip anything
- **Range queries on other columns scan all granules** — `WHERE tenant_id = 5` hits every granule because tenant_id values are randomly scattered
- **No data locality** — rows for the same tenant/date/type are spread across the entire table
- **PREWHERE can't help** — the scan is already full-table

The sparse index effectively becomes useless. You're running a columnar full-table scan on every query.

## How to Detect

```sql
-- Check if first ORDER BY column is high-cardinality
SELECT
    table,
    sorting_key,
    -- Look at first column in sorting key
    extractAllGroups(sorting_key, '(\w+)')[1][1] AS first_sort_col
FROM system.tables
WHERE database = currentDatabase()
  AND engine LIKE '%MergeTree%'
  AND sorting_key != '';

-- Then check cardinality of that column
SELECT uniqExact(first_sort_column) AS cardinality, count() AS total_rows
FROM your_table;
-- If cardinality ≈ total_rows, this is the anti-pattern
```

## The Fix

Move high-cardinality columns **last** in the ORDER BY. Lead with the columns you actually filter on, ordered from low to high cardinality.

```sql
-- Before (bad) — unique ID first
CREATE TABLE events (
    event_id UUID,
    tenant_id UInt32,
    event_date Date,
    event_type LowCardinality(String),
    payload String
) ENGINE = MergeTree()
ORDER BY (event_id, tenant_id, event_date);

-- After (good) — filter columns first, low→high cardinality
CREATE TABLE events (
    event_id UUID,
    tenant_id UInt32,
    event_date Date,
    event_type LowCardinality(String),
    payload String
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(event_date)
ORDER BY (tenant_id, event_date, event_type, event_id);
```

**Why this order works:**
1. `tenant_id` (low cardinality) — most queries filter by tenant
2. `event_date` (medium cardinality) — date range filters are common
3. `event_type` (low cardinality) — further narrows within tenant+date
4. `event_id` (unique) — last position, provides uniqueness without hurting index

## Verify the Fix

```sql
-- EXPLAIN should show index granules skipped
EXPLAIN indexes = 1
SELECT * FROM events
WHERE tenant_id = 5 AND event_date = '2024-01-15';

-- Look for:
--   Keys: tenant_id, event_date
--   Parts: X/Y (Y total, only X read)
--   Granules: X/Y (significant skip ratio)

-- Compare read_rows before and after via query_log
SELECT
    query,
    read_rows,
    read_bytes,
    result_rows
FROM system.query_log
WHERE query LIKE '%tenant_id = 5%'
  AND type = 'QueryFinish'
ORDER BY event_time DESC
LIMIT 5;
```

## References

- Rule: `schema-pk-cardinality-order` — ORDER BY columns should go from low to high cardinality
- Rule: `schema-pk-prioritize-filters` — Lead ORDER BY with columns used in WHERE clauses
- Based on ClickHouse architecture: Sparse index stores min/max per granule; unique first columns mean every granule's range overlaps every query
