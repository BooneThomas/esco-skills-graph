# Benchmark: Neo4j vs PostgreSQL on the ESCO Skills Graph

> Run on 2026-11-19 (UTC 16:57). All numbers come from `benchmark/results/benchmark_results.json`, produced by `scripts/run_benchmark.py`. Method and decisions: ADR-009.

## 1. Question
When is a graph database (Neo4j) faster than a relational database (PostgreSQL) for this project's queries? And when is it not?

## 2. What Was Compared
1. **Main benchmark: co-occurrence.** Skills that share occupations with a start skill, scored with Jaccard: `skill <- occupation -> skill` over 126,051 REQUIRES_SKILL relations, with shared ≥ 2 and Jaccard ≥ 0.2 (ADR-004). This is the heaviest query of the API.
2. **Secondary: ESCO RELATED_TO traversal.** Depth 1 to 4, both directions (ADR-005). Neo4j uses a variable-length pattern; PostgreSQL uses a recursive CTE.

The Cypher is taken unchanged from the API (`backend/app/services/skill_service.py`); the SQL is in `scripts/benchmark_queries.py`.
- **Line count:** co-occurrence takes 11 lines of Cypher against 29 of SQL; the traversal takes 6 against 24.
- **Correctness:** before measuring, all 45 cases (9 co-occurrence + 9 skills × 4 depths) were checked to return **identical rows** in both databases.

## 3. Method (summary of ADR-009)
- **Data:** the same data, from the same loader code. Counts verified: 13,939 skills, 3,039 occupations, 126,051 occupation-skill and 5,818 skill-skill relations.
- **Starting skills:** stratified by size, 3 per stratum, fixed seed 42 (list below).
- **Warm:** 10 discarded runs, then 100 measured runs per database and case. Neo4j and PostgreSQL alternate in turn.
- **Cold:** 3 rounds of "restart both containers, then the first execution of every case". Connections are opened first, and the case order is rotated per round.
- **Timing:** client-side wall-clock, from sending the query until all rows are received (as the API sees it).
- **Statistics:** median and p95 (min, max and mean are in the JSON). The stratum rows below pool the runs of the 3 skills.
- **PostgreSQL indexes:** primary keys plus covering reverse indexes, then `VACUUM ANALYZE`. Every lookup is an index-only scan (checked with `EXPLAIN ANALYZE`).
- **Environment:**
  - Windows 11, Docker Desktop, 12 CPUs, 7.9 GB for Docker;
  - Neo4j 5.26.33 Community (1 GB heap, 512 MB page cache);
  - PostgreSQL 16.16 (default settings: 128 MB `shared_buffers`, JIT on but never triggered);
  - Python 3.12.6, neo4j driver 5.27.0, psycopg2 2.9.10.

## 4. Results (milliseconds)

### Warm (n = 300 per row: 3 skills x 100 runs)

| Query | Stratum | Result rows | Neo4j median | Neo4j p95 | PostgreSQL median | PostgreSQL p95 | PG / Neo4j (median) | Faster |
|---|---|---|---|---|---|---|---|---|
| cooccurrence | small (2-4 occ.) | 8/0/0 | 6.70 | 8.56 | 3.42 | 4.68 | 0.51 | PostgreSQL |
| cooccurrence | medium (10-20 occ.) | 0/1/46 | 8.68 | 12.03 | 6.81 | 9.40 | 0.78 | PostgreSQL |
| cooccurrence | large (>=100 occ.) | 63/62/33 | 18.92 | 28.42 | 23.51 | 36.82 | 1.24 | Neo4j |

| Query | Stratum | Result rows | Neo4j median | Neo4j p95 | PostgreSQL median | PostgreSQL p95 | PG / Neo4j (median) | Faster |
|---|---|---|---|---|---|---|---|---|
| related_depth_1 | low (1 rel.) | 1/1/1 | 5.02 | 6.37 | 2.75 | 3.51 | 0.55 | PostgreSQL |
| related_depth_1 | medium (3-5 rel.) | 3/3/5 | 5.07 | 6.15 | 2.82 | 3.47 | 0.56 | PostgreSQL |
| related_depth_1 | high (>=15 rel.) | 16/17/20 | 6.12 | 7.30 | 4.08 | 4.89 | 0.67 | PostgreSQL |
| related_depth_2 | low (1 rel.) | 6/4/2 | 5.63 | 7.07 | 2.94 | 3.89 | 0.52 | PostgreSQL |
| related_depth_2 | medium (3-5 rel.) | 5/15/10 | 5.23 | 6.53 | 2.92 | 3.56 | 0.56 | PostgreSQL |
| related_depth_2 | high (>=15 rel.) | 25/25/37 | 6.74 | 8.40 | 4.41 | 5.26 | 0.65 | PostgreSQL |
| related_depth_3 | low (1 rel.) | 13/14/7 | 5.52 | 6.90 | 3.02 | 3.68 | 0.55 | PostgreSQL |
| related_depth_3 | medium (3-5 rel.) | 11/25/19 | 5.88 | 7.12 | 3.22 | 3.76 | 0.55 | PostgreSQL |
| related_depth_3 | high (>=15 rel.) | 46/47/57 | 7.86 | 9.44 | 4.87 | 6.01 | 0.62 | PostgreSQL |
| related_depth_4 | low (1 rel.) | 25/25/27 | 6.61 | 7.74 | 3.39 | 4.03 | 0.51 | PostgreSQL |
| related_depth_4 | medium (3-5 rel.) | 16/49/27 | 6.75 | 10.42 | 3.58 | 5.29 | 0.53 | PostgreSQL |
| related_depth_4 | high (>=15 rel.) | 62/65/85 | 9.00 | 12.42 | 5.55 | 7.18 | 0.62 | PostgreSQL |

### Cold (n = 9 per row: 3 skills x 3 restarts; p95 of 9 values is close to the maximum)

| Query | Stratum | Result rows | Neo4j median | Neo4j p95 | PostgreSQL median | PostgreSQL p95 | PG / Neo4j (median) | Faster |
|---|---|---|---|---|---|---|---|---|
| cooccurrence | small (2-4 occ.) | 8/0/0 | 27.56 | 1237.29 | 3.77 | 17.00 | 0.14 | PostgreSQL |
| cooccurrence | medium (10-20 occ.) | 0/1/46 | 37.10 | 115.63 | 17.67 | 40.52 | 0.48 | PostgreSQL |
| cooccurrence | large (>=100 occ.) | 63/62/33 | 55.82 | 109.14 | 45.59 | 120.44 | 0.82 | PostgreSQL |

| Query | Stratum | Result rows | Neo4j median | Neo4j p95 | PostgreSQL median | PostgreSQL p95 | PG / Neo4j (median) | Faster |
|---|---|---|---|---|---|---|---|---|
| related_depth_1 | low (1 rel.) | 1/1/1 | 12.84 | 355.19 | 2.95 | 6.51 | 0.23 | PostgreSQL |
| related_depth_1 | medium (3-5 rel.) | 3/3/5 | 16.48 | 19.82 | 3.56 | 4.58 | 0.22 | PostgreSQL |
| related_depth_1 | high (>=15 rel.) | 16/17/20 | 20.77 | 311.49 | 4.97 | 14.55 | 0.24 | PostgreSQL |
| related_depth_2 | low (1 rel.) | 6/4/2 | 13.62 | 277.65 | 3.50 | 4.69 | 0.26 | PostgreSQL |
| related_depth_2 | medium (3-5 rel.) | 5/15/10 | 16.53 | 740.70 | 5.00 | 11.14 | 0.30 | PostgreSQL |
| related_depth_2 | high (>=15 rel.) | 25/25/37 | 18.89 | 33.97 | 6.07 | 9.80 | 0.32 | PostgreSQL |
| related_depth_3 | low (1 rel.) | 13/14/7 | 15.21 | 827.61 | 3.94 | 11.41 | 0.26 | PostgreSQL |
| related_depth_3 | medium (3-5 rel.) | 11/25/19 | 20.54 | 186.96 | 4.58 | 7.31 | 0.22 | PostgreSQL |
| related_depth_3 | high (>=15 rel.) | 46/47/57 | 22.82 | 36.90 | 6.43 | 8.53 | 0.28 | PostgreSQL |
| related_depth_4 | low (1 rel.) | 25/25/27 | 19.44 | 279.39 | 5.58 | 8.24 | 0.29 | PostgreSQL |
| related_depth_4 | medium (3-5 rel.) | 16/49/27 | 23.40 | 205.56 | 5.06 | 10.00 | 0.22 | PostgreSQL |
| related_depth_4 | high (>=15 rel.) | 62/65/85 | 24.18 | 39.90 | 6.50 | 8.55 | 0.27 | PostgreSQL |

### Starting skills (seed 42)

| Benchmark | Stratum | Skill |
|---|---|---|
| cooccurrence | large (>=100 occ.) | record production data for quality control |
| cooccurrence | large (>=100 occ.) | assessment processes |
| cooccurrence | large (>=100 occ.) | promote the participation of citizens in scientific and research activities |
| cooccurrence | medium (10-20 occ.) | participate in editorial meetings |
| cooccurrence | medium (10-20 occ.) | provide testimony in court hearings |
| cooccurrence | medium (10-20 occ.) | apply systemic design thinking |
| cooccurrence | small (2-4 occ.) | conduct quality assurance inspections on fuel operations |
| cooccurrence | small (2-4 occ.) | use dairy test materials |
| cooccurrence | small (2-4 occ.) | use mathematical tools for managing vehicles |
| related | high (>=15 rel.) | identify support mechanisms to develop your professional practice |
| related | high (>=15 rel.) | variety of tobacco leaves |
| related | high (>=15 rel.) | logistics |
| related | low (1 rel.) | buffing motions |
| related | low (1 rel.) | counselling methods |
| related | low (1 rel.) | run preventive simulations |
| related | medium (3-5 rel.) | cued speech |
| related | medium (3-5 rel.) | identity aquaculture species |
| related | medium (3-5 rel.) | hardware testing methods |

### Fixed cost per query (warm, 300 runs of an empty query)

| Call | Median | p95 |
|---|---|---|
| Neo4j `driver.execute_query("RETURN 1")` (what the API uses) | 4.45 | 6.52 |
| Neo4j `session.run("RETURN 1")` (auto-commit) | 2.68 | 3.68 |
| PostgreSQL `SELECT 1` | 1.12 | 1.42 |

### Reproducibility
A second warm run (same seed and cases, cold measurement skipped) gave medians within about ±20% of the first. The winner was the same in all 15 comparisons. For example, the co-occurrence/large ratio was 1.24 in run 1 and 1.21 in run 2.

## 5. Analysis

**Co-occurrence: Neo4j wins only for large skills.**
- For skills required by ≥ 100 occupations, Neo4j is 1.24× faster at the median (18.9 vs 23.5 ms), and its p95 is also lower (28.4 vs 36.8 ms).
- For small and medium skills, PostgreSQL is faster (0.51× and 0.78×).
- Why: the amount of graph work grows with the number of occupations × skills per occupation. For the most generic skill (340 occupations), `EXPLAIN ANALYZE` showed PostgreSQL joining 13,350 occupation-skill rows through index lookups before the GROUP BY. Neo4j follows relationship pointers from node to node.
- Subtracting the fixed cost of an empty query gives a rough estimate of the pure work: about 14.5 ms (Neo4j) against 22.4 ms (PostgreSQL). This is an approximation, not a separate measurement.

**RELATED_TO: PostgreSQL wins at every depth (1.5–2×).**
- The hypothesis in the plan ("Neo4j faster from depth 2–3") did **not** hold on this data.
- The ESCO RELATED_TO graph is sparse: the largest result at depth 4 is 85 rows. The recursive CTE therefore never has much to do.
- The measured gap (about 2–3.5 ms) is roughly the difference in fixed cost per query (4.45 − 1.12 ≈ 3.3 ms). Without that cost, the two engines do about the same work. Example, depth 4 / high: about 4.5 ms (Neo4j) against 4.4 ms (PostgreSQL).
- Depth matters little for both: from depth 1 to depth 4 the median rises by about 1.5–3 ms.

**Cold start: PostgreSQL is far more predictable.**
- Neo4j's first query after a restart took 0.2–1.7 s: the JVM is not optimised yet and the query plans still have to be compiled. After that, the first run of each new query text cost a few hundred ms (for example 209–381 ms for the first depth 1–4 queries in round 1). Each depth is a different query text, so each one is planned separately.
- PostgreSQL's cold medians stayed between 3 and 46 ms.

**The SQL needed care.**
- The first, natural SQL version (`JOIN skills` at the end) was 2.6–4.6× slower on RELATED_TO. The planner estimated about 50,000 rows for a recursive CTE that produced 41, and chose a full table scan.
- Looking up the label per result row fixed it. The benchmark uses the fixed version, so PostgreSQL is not handicapped.
- The Cypher needed no such tuning.

## 6. Where PostgreSQL Wins
- Small and medium co-occurrence queries, and every RELATED_TO traversal on this sparse graph.
- Cold start: by an order of magnitude.
- Fixed cost per query: 1.1 ms against 4.5 ms with the API's driver call.

## 7. Limitations
- **Machine:** one laptop with Docker Desktop on Windows (WSL2 VM), one client, no concurrency. Background load causes noise (hence the p95 and the repeat run).
- **Cold measurement:**
  - "Cold" is not fully cold: the Docker VM's OS file cache survives a container restart.
  - There are only 3 cold rounds. Cases later in a round may profit from earlier ones; the rotation reduces this but does not remove it.
- **Size:** 9 skills per benchmark, and a small dataset (156,336 relationships). Nothing about larger or denser graphs can be concluded.
- **Configuration:**
  - default configurations, no tuning;
  - PostgreSQL uses TEXT URI keys; integer surrogate keys would probably be faster;
  - no prepared statements: PostgreSQL plans every query, about 0.5–1 ms included in its times.
- **Protocols:** client-side times include different protocols and drivers (Bolt vs the PostgreSQL wire protocol). The API's `execute_query` adds about 1.8 ms compared with an auto-commit `session.run`.

## 8. Conclusion: When to Use a Graph Database
- **PostgreSQL** is the better choice for shallow lookups, sparse graphs, many small queries, cold-start-sensitive deployments, and data that is mainly tabular or already in PostgreSQL.
- **Neo4j** pays off when the work per query grows with the neighbourhood: here, co-occurrence for skills with ≥ 100 occupations. It also pays off for variable-length or path queries that are hard to write and plan in SQL (11 vs 29 lines, and no planner trap).
- **For this project:** both databases answer every warm query in under 25 ms (median). Neo4j is chosen for the expressiveness of the graph queries and for the co-occurrence workload, **not** because it is faster in general. On this dataset it often is not.

## 9. Addendum (Phase 7): `session.run` in the API

After Phase 6 the API switched from `driver.execute_query` (managed transaction) to `session.run` (auto-commit transaction), to cut the fixed cost per query (ADR-011). To measure the effect fairly, the warm benchmark was run **twice back to back** on 2026-11-19 (17:46–17:48 UTC), once with each call style, with the same cases, seed and run counts.

The summaries are in `benchmark/results/phase7_ab_execute_query.csv` and `phase7_ab_session_run.csv`. To reproduce: `python scripts/run_benchmark.py --cold-rounds 0 --neo4j-call session_run`.

**Important:** in this session the whole machine was faster than during the Phase 6 run. PostgreSQL, which did not change, also dropped, e.g. co-occurrence small from 3.42 to about 1.77 ms. Only compare the two columns of this table with each other, not with the Phase 6 tables above.

| Query | Stratum | Neo4j execute_query | Neo4j session.run | PostgreSQL (median of both runs) | PG / Neo4j with session.run |
|---|---|---|---|---|---|
| cooccurrence | large (>=100 occ.) | 10.11 | 9.39 | 13.93 | 1.48 |
| cooccurrence | medium (10-20 occ.) | 4.19 | 3.97 | 4.05 | 1.02 |
| cooccurrence | small (2-4 occ.) | 2.96 | 2.06 | 1.76 | 0.86 |
| related_depth_1 | high (>=15 rel.) | 3.30 | 2.38 | 2.39 | 1.00 |
| related_depth_1 | low (1 rel.) | 2.75 | 1.73 | 1.66 | 0.96 |
| related_depth_1 | medium (3-5 rel.) | 2.87 | 1.96 | 1.72 | 0.88 |
| related_depth_2 | high (>=15 rel.) | 3.84 | 2.79 | 2.69 | 0.96 |
| related_depth_2 | low (1 rel.) | 2.80 | 1.88 | 1.75 | 0.93 |
| related_depth_2 | medium (3-5 rel.) | 3.11 | 2.09 | 1.83 | 0.88 |
| related_depth_3 | high (>=15 rel.) | 4.48 | 3.75 | 3.09 | 0.82 |
| related_depth_3 | low (1 rel.) | 3.12 | 2.20 | 1.86 | 0.84 |
| related_depth_3 | medium (3-5 rel.) | 3.34 | 2.44 | 1.99 | 0.81 |
| related_depth_4 | high (>=15 rel.) | 5.16 | 4.03 | 3.37 | 0.84 |
| related_depth_4 | low (1 rel.) | 3.85 | 2.74 | 2.14 | 0.78 |
| related_depth_4 | medium (3-5 rel.) | 3.74 | 2.90 | 2.17 | 0.75 |

**What changed:**
- Neo4j became 0.2–1.1 ms faster per query (median).
- With `session.run`, PostgreSQL is still faster on every RELATED_TO depth, but only by 1.0–1.3× (it was 1.5–2×).
- Co-occurrence for medium skills is now a tie.
- Neo4j's lead on co-occurrence for large skills stays (1.48× in this session).

The conclusions of section 8 keep their direction; the margins are smaller.

