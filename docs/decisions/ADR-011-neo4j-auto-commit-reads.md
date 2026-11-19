# ADR-011: Auto-Commit Transactions (`session.run`) for API Reads

## Status
Accepted (Phase 7). Proposed after the benchmark (ADR-009); approved by the student.

## Context
The benchmark showed a fixed cost per query of 4.45 ms for Neo4j `driver.execute_query`,
against 2.68 ms for `session.run` and 1.12 ms for PostgreSQL `SELECT 1`. On this
small, sparse dataset that fixed cost was most of the difference between the databases.
Every API request runs 1 to 5 read queries, all through one function
(`app.database.read`).

## Options Considered
1. **Keep `driver.execute_query`** (managed transaction).
   - Pros: the driver retries automatically on transient errors (e.g. a leader switch in a cluster).
   - Cons: an extra BEGIN/COMMIT exchange for every query.
2. **`session.run`** (auto-commit transaction) (chosen).
   - Pros: the query and the request for its results go together; fewer round trips.
   - Cons: no automatic retry.
3. **Explicit `session.execute_read(fn)`** (managed, several queries in one transaction).
   - Pros: retries, and one transaction for several queries.
   - Cons: more code in every service, and our queries are independent.

## Decision
`app.database.read` uses `driver.session(default_access_mode=READ_ACCESS)` with
`session.run(query, params)`. All services keep calling `read()`; no other code changed.

Why losing the retry is acceptable:
- Every query is short and read-only.
- We run a single Neo4j instance (no cluster leader changes).
- If Neo4j is unreachable, the API answers `503 "Database unavailable, please try again
  later"` (handler in `main.py`), so the client can retry.

## Consequences
**Measured** on the same warm benchmark, run back to back with both call styles on
2026-11-19 (`benchmark/results/phase7_ab_*.csv`):
- Neo4j medians dropped by 0.2–1.1 ms per query:
  - co-occurrence, small skills: 2.96 → 2.06 ms;
  - RELATED_TO depth 1, low: 2.75 → 1.73 ms;
  - co-occurrence, large skills: 10.11 → 9.39 ms.
- The API-level read function (`database.read`), measured on its own:

  | Query | Before | After |
  |---|---|---|
  | Lookup | 3.01 ms | 1.72 ms |
  | Related, depth 2 | 3.04 ms | 2.32 ms |
  | Co-occurrence | 9.03 ms | 8.43 ms |

- The benchmark conclusions keep their direction, with smaller margins:
  - PostgreSQL is now 1.0–1.3× faster on RELATED_TO (was 1.5–2× with `execute_query`);
  - co-occurrence medium is a tie (1.04);
  - Neo4j stays faster for large co-occurrence (1.48×).
- **Negative:** no automatic retry on transient errors. Unit tests needed a new fake (`FakeDriver.session().run()`).

## When I Would Choose Differently
- In a Neo4j cluster (leader elections, rolling restarts), or for write queries, I would use managed transactions (`execute_read` / `execute_write`) for their automatic retries. That is what the import script does for its writes.
