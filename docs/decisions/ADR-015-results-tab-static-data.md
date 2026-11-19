# ADR-015: Results Tab — Benchmark Files Bundled at Build Time, Plain Tables and Bars

## Status
Accepted (Phase 10)

## Context
The plan (section 5.7, Phase 10) describes a Results tab that fetches
`GET /api/v1/benchmark/results`, draws a bar chart and a line chart with Recharts, and
adds "Decisions" and "Test Results" sections. That endpoint was never built. The
student asked for:
- a small tab with only the benchmark results;
- no numbers typed by hand;
- no new backend without announcing it first;
- the limitations and conclusion visible, so the tab is not misleading;
- a note that absolute times differ per session.

## Options Considered

**Where the data comes from**
1. **A new backend endpoint** (the plan).
   - Cons: a backend change; the API image would also need the results files (Docker change); the results never change while the app runs.
2. **Copy the numbers into the frontend.**
   - Cons: typed by hand, so they can drift from the files. Rejected by the student's rule.
3. **Import the committed result files at build time** (chosen).
   - `benchmark_results.json` (Phase 6): only `metadata` and `summary`, as named imports. Vite then leaves the large `per_skill` raw samples out of the bundle; verified, the string `samples_ms` does not occur in the built JavaScript.
   - The two Phase 7 A/B summary CSVs, imported as text (`?raw`) and parsed by a tested function.

**How to draw**
1. **Recharts** (the plan).
   - Cons: a new dependency on top of a 614 kB bundle; one more library to explain.
2. **Tables with the real numbers, plus simple CSS bars** (chosen).
   - Two bars per row (Neo4j, PostgreSQL), as wide as the median relative to the slowest median in that table, the same technique as the coverage bars of Phase 9.
   - The exact numbers stay visible next to the bars.

**Which sections**
- **"Decisions" and "Test Results"** (plan): left out.
  - The student asked for one benchmark tab.
  - Test counts are not in any result file, so they would have to be typed by hand.
  - The ADRs are in `docs/decisions/`.
- **A line chart "latency vs depth"** (plan): left out. The table lists depths 1–4 in order per stratum, which shows the same thing with the exact numbers.

## Decision
- **`src/data/benchmarkData.ts`:** the only place that touches the files.
- **`src/lib/benchmark.ts`:** pure, tested functions:
  - `parseCsv`;
  - `compare` (pairs the Neo4j and PostgreSQL rows; ratio = PostgreSQL median / Neo4j median);
  - `winnerOf` (within 5% = "about equal");
  - `countWinners`, `range`, `describeRatio`.
- **`BenchmarkResults.tsx`**, in this order:
  1. what was measured (all values from `metadata`);
  2. key results computed from the data, plus the ADR-009 conclusion in words;
  3. a warm table with bars;
  4. a cold table with its small-n warning;
  5. the Phase 7 A/B table (run 1 and run 2 side by side, never across sessions), with the computed session drift of PostgreSQL;
  6. the limitations (ADR-009, BENCHMARK.md §7).
- **Docker:** the frontend build context is now the repository root (the import goes outside `frontend/`). A root `.dockerignore` allow-list lets in only `frontend/` and `benchmark/results/`; `frontend/.dockerignore` was removed. The Vite dev server gets `server.fs.allow: ['..']` (the repository root, nothing above).

## Consequences
- **Positive:**
  - Every number on the tab comes from the result files.
  - The summary sentences are computed, so a new benchmark run updates them after a rebuild.
  - No backend change and no new dependency.
  - The bundle grew from 613,848 to 639,757 bytes; the image is 74.5 MB.
- **Measured values the tab shows** (Phase 6 run):
  - warm: Neo4j faster in 1 of 15 comparisons (co-occurrence, large skills, 1.24×), PostgreSQL in 14;
  - RELATED_TO: PostgreSQL / Neo4j factor 1.50–1.95;
  - cold: PostgreSQL faster in 15 of 15;
  - in the A/B session, PostgreSQL took 52–66% of its Phase 6 time. That is why absolute times are only compared within one session.
- **Negative:**
  - After a new benchmark run the frontend has to be rebuilt.
  - The tab is not "live".
  - The conclusion sentence in words is written text, not computed. It matches the current files, and the computed lines above it show when it would not.
- **Risk:** the CSV parser assumes no quoted fields. True for the files written by `run_benchmark.py`; the format is fixed by that script.

## When I Would Choose Differently
- If benchmarks ran regularly (e.g. in CI) or results came from several machines, I would store them in a database and serve them through an API endpoint, with a chart library for history over time.
