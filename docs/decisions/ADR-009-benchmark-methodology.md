# ADR-009: Benchmark Methodology and Conclusions — Neo4j vs PostgreSQL

## Status
Accepted. The benchmark choice is the student's: co-occurrence as the main benchmark,
RELATED_TO depth 1–4 as the secondary one. It was run on 2026-11-19 and the results
are in `benchmark/results/`.

## Context
The project claims that a graph database fits this problem. That claim needs evidence
from our own data and queries, not from marketing. The benchmark must be fair (same
data, same results, reasonable indexes on both sides), reproducible, and honest when
PostgreSQL wins.

## Options Considered (method)
1. **Database-internal timings** (`PROFILE` / `EXPLAIN ANALYZE`).
   - Pros: isolates the engine.
   - Cons: ignores the protocol and driver cost, which the API pays on every request.
2. **Client-side wall-clock time** (chosen, as in the plan). We measure what the API
   experiences. `EXPLAIN ANALYZE` was used only to check the PostgreSQL plans.
3. **One random skill, or 10 random skills.**
   - Cons: the cost of these queries depends strongly on the skill's size, so a random
     sample would hide that effect.
4. **Stratified skills** (chosen): 3 skills per size class, picked with a fixed seed of 42.
   - Co-occurrence, by number of occupations: small 2–4, medium 10–20, large ≥ 100.
   - RELATED_TO, inside the largest component, by number of ESCO relations: low 1,
     medium 3–5, high ≥ 15.
5. **A SQL version written by hand once, then measured.**
   - Cons: unfair if that SQL is accidentally slow.
6. **The best reasonable SQL, checked for identical results** (chosen). Every case is
   compared row by row before measuring. The PostgreSQL plans were inspected and one
   bad plan was fixed (see Decision).

## Decision
- **Same data:** PostgreSQL is filled with the same loader functions as Neo4j. Counts
  were verified: 13,939 / 3,039 / 126,051 / 5,818.
- **Same queries:** the Cypher is imported unchanged from the API. The SQL uses the same
  ADR-004 thresholds (shared ≥ 2, Jaccard ≥ 0.2), the same ordering, and `LIMIT 200`
  (never reached).
- **Same results:** all 45 cases return identical rows, checked before every run (the
  script stops on a mismatch).
- **Fair indexes:**
  - primary keys `(occupation_uri, skill_uri)` and `(source, target)`;
  - covering reverse indexes `(skill_uri, occupation_uri)` and `(target, source)`;
  - `VACUUM ANALYZE` after loading.
  - All lookups are index-only scans.
- **Fair SQL:** the first SQL version joined `skills` at the end. The planner
  overestimated the rows of the recursive CTE (~50,000 instead of 41) and chose a
  sequential scan, which cost 2.6–4.6× extra on RELATED_TO. The final SQL looks up the
  label per result row: same rows, much faster. The benchmark uses the faster version.
- **Warm:** 10 discarded runs, then 100 measured runs per database and case. The order
  alternates (Neo4j–PostgreSQL, PostgreSQL–Neo4j). We report the median and p95, plus
  min, max and mean.
- **Cold:** 3 rounds of "restart both containers, then the first execution of every
  case". Connections are opened before timing. The case order is rotated per round.
- **Configuration:**
  - both databases on default settings, without `mem_limit`;
  - Neo4j 5.26.33 with a 1 GB heap and a 512 MB page cache;
  - PostgreSQL 16.16 with 128 MB `shared_buffers` and JIT on (never triggered);
  - both datasets fit in memory.

## Results (medians in ms; full table in `docs/BENCHMARK.md`)

| Benchmark | Stratum | Neo4j warm | PostgreSQL warm | PostgreSQL / Neo4j |
|---|---|---|---|---|
| Co-occurrence | large (≥ 100 occ.) | 18.9 | 23.5 | 1.24 (Neo4j faster) |
| Co-occurrence | medium (10–20) | 8.7 | 6.8 | 0.78 |
| Co-occurrence | small (2–4) | 6.7 | 3.4 | 0.51 |
| RELATED_TO depth 1–4 | all strata | 5.0–9.0 | 2.8–5.6 | 0.51–0.67 (PostgreSQL faster) |

- **Repeat run (warm only):** medians within about ±20%. The winner was the same in all
  15 comparisons, and the co-occurrence/large ratio was 1.21.
- **Fixed cost per query** (warm, empty query):
  - Neo4j `execute_query("RETURN 1")`: median 4.45 ms;
  - Neo4j `session.run`: 2.68 ms;
  - PostgreSQL `SELECT 1`: 1.12 ms.
- **Cold:**
  - Neo4j's first query after a restart took 0.2–1.7 s: the JVM warming up and the
    query plan being compiled. After that, the first run of each new query text cost
    a few hundred ms.
  - PostgreSQL's cold medians stayed at 3–46 ms.

## Conclusions
1. **Neo4j wins only where the graph work grows: co-occurrence for large skills**
   (1.24× end-to-end).
   - Subtracting the fixed cost of an empty query gives a rough estimate of the database
     work: about 14.5 ms (Neo4j) against 22.4 ms (PostgreSQL), so roughly 1.5× in favour
     of Neo4j.
   - This is an approximation, not a separate measurement.
2. **PostgreSQL wins every RELATED_TO depth (1–4), by a factor of 1.5–2.**
   - The hypothesis in the plan ("Neo4j faster from depth 2–3") did not hold on this
     data. ESCO's RELATED_TO graph is sparse: at most 85 results at depth 4, so the
     recursive CTE never explodes.
   - The difference is mostly the fixed per-query cost (about 3.3 ms). Minus that cost,
     both engines do roughly the same amount of work, e.g. about 4.5 ms each at
     depth 4 / high.
3. **PostgreSQL wins small queries,** because its protocol cost per query is lower.
4. **Cold start clearly favours PostgreSQL.**
5. **SQL is more fragile.** The same results needed 24–29 lines of SQL against 6–11
   lines of Cypher (traversal / co-occurrence), and one planner misestimate made the
   first SQL version 2.6–4.6× slower. The Cypher had no such problem.

## When to Choose Which (based on these numbers)
- **Choose PostgreSQL when:**
  - queries are shallow (one or two joins) or the graph is sparse;
  - many small, latency-sensitive queries dominate;
  - cold starts matter (serverless, short-lived containers);
  - the data is mainly tabular, reported on with aggregations, or already lives in
    PostgreSQL;
  - one database is preferred for operations.
- **Choose Neo4j when:**
  - the work per query grows with the size of a neighbourhood (here: co-occurrence for
    skills with ≥ 100 occupations);
  - queries are variable-length or path-shaped and hard to write and plan in SQL;
  - the model keeps evolving as a graph.

  The advantage grows with denser data and deeper patterns, which this dataset barely
  has.
- **For this project at this size:** both are fast enough. Every warm median is under
  25 ms. The choice of Neo4j (ADR-001) is justified by query expressiveness and by the
  co-occurrence workload, **not** by raw speed on shallow traversals. We say this
  openly.

## Consequences
- **Positive:**
  - Honest, reproducible evidence, including where the graph database loses.
  - The fairness steps (identical results, inspected plans) are documented.
- **Negative:** the claim "graph DB = faster" cannot be made for this dataset in general.
- **Possible follow-up (not done):** the API could use auto-commit `session.run` instead
  of `execute_query` to save about 1.8 ms of fixed cost per query. To be considered in
  Phase 7.

## Limitations
- One laptop, Docker Desktop on Windows (WSL2 VM), one client, no concurrency.
  Background load causes noise.
- "Cold" is not fully cold: the Docker VM's OS file cache survives a container restart.
  Only 3 cold rounds per case, so the cold p95 over 9 values is close to the maximum.
- 9 skills per benchmark; ESCO is small (156,336 relationships). Nothing about scale
  can be concluded.
- Default configurations, no tuning. PostgreSQL uses TEXT URIs as keys; integer
  surrogate keys would probably make it faster. No prepared statements, so PostgreSQL
  plans every execution (about 0.5–1 ms, included in its times).
- Client-side times include different protocols (Bolt vs the PostgreSQL wire
  protocol) and drivers.

## When I Would Choose Differently
- For a production decision I would benchmark on the target hardware, with concurrent
  clients, tuned configurations and integer keys in PostgreSQL. I would also test a
  denser or larger graph (e.g. user-skill data with millions of edges), because that is
  where index-free adjacency should matter.
