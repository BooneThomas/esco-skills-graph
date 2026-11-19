"""Benchmark Neo4j (Cypher) against PostgreSQL (SQL) on the same ESCO data (ADR-009).

Two benchmarks:
  1. cooccurrence      - skill <- occupation -> skill with Jaccard (main benchmark)
  2. related_depth_N   - ESCO RELATED_TO traversal, depth 1..4 (secondary)

Method (ADR-009):
  - Starting skills are chosen per size stratum with a fixed seed (reproducible):
      cooccurrence: by number of occupations: small 2-4, medium 10-20, large >= 100
      related:      inside the largest RELATED_TO component, by number of ESCO
                    relations: low 1, medium 3-5, high >= 15
  - Correctness first: for every (query, skill, depth) both databases must return
    exactly the same rows, otherwise the script stops (exit 1).
  - Warm: `--warmup` discarded runs, then `--runs` measured runs per database,
    interleaved (Neo4j, PostgreSQL, PostgreSQL, Neo4j, ...) so slow drift on the
    machine affects both equally.
  - Cold: `--cold-rounds` times: restart both containers, then time the FIRST
    execution of every case. Case order is rotated per round.
  - Timing is client-side wall-clock (time.perf_counter) around "send query + receive
    all rows", as the API experiences it.
  - Reported per case and per stratum: median, p95, min, max, mean.

Usage (from the repository root; Neo4j and PostgreSQL running and imported):
    python scripts/run_benchmark.py                 # full run (a few minutes incl. cold)
    python scripts/run_benchmark.py --quick         # harness test: tiny run, no cold
Results: benchmark/results/benchmark_results.json and .csv
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import benchmark_queries as q
import neo4j
import psycopg2
from import_neo4j import connect as connect_neo4j
from import_postgres import connect_postgres
from neo4j import Driver, RoutingControl

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "benchmark" / "results"
SEED = 42
NEO4J_CALL = "execute_query"  # set from --neo4j-call in main()
SKILLS_PER_STRATUM = 3

COOC_STRATA = {
    "small (2-4 occ.)": (2, 4),
    "medium (10-20 occ.)": (10, 20),
    "large (>=100 occ.)": (100, 10**9),
}
RELATED_STRATA = {
    "low (1 rel.)": (1, 1),
    "medium (3-5 rel.)": (3, 5),
    "high (>=15 rel.)": (15, 10**9),
}


@dataclass
class Case:
    """One thing to measure: a query family, a depth, and a starting skill."""

    query: str  # "cooccurrence" or "related_depth_N"
    depth: int | None
    stratum: str
    uri: str
    label: str
    rows: int = 0  # result size (identical in both databases)


# --------------------------------------------------------------------------------------
# Running one query on each database, with normalised results for comparison
# --------------------------------------------------------------------------------------
def neo4j_runner(driver: Driver, case: Case) -> Callable[[], list[tuple]]:
    if case.query == "cooccurrence":
        query, params = (
            q.CYPHER_COOCCURRENCE,
            {
                "uri": case.uri,
                "minShared": q.MIN_SHARED,
                "minJaccard": q.MIN_JACCARD,
                "limit": q.LIMIT,
            },
        )
    else:
        query, params = q.cypher_related(case.depth or 1), {"uri": case.uri, "limit": q.LIMIT}

    if NEO4J_CALL == "session_run":
        # Auto-commit transaction, as the API does since Phase 7 (ADR-011).
        def run() -> list[tuple]:
            with driver.session(default_access_mode=neo4j.READ_ACCESS) as session:
                return [tuple(r.values()) for r in session.run(query, params)]

        return run

    # Managed transaction, as the API did until Phase 6 (the committed results).
    def run_managed() -> list[tuple]:
        records, _, _ = driver.execute_query(query, params, routing_=RoutingControl.READ)
        return [tuple(r.values()) for r in records]

    return run_managed


def postgres_runner(conn: Any, case: Case) -> Callable[[], list[tuple]]:
    if case.query == "cooccurrence":
        query, params = (
            q.SQL_COOCCURRENCE,
            {
                "uri": case.uri,
                "min_shared": q.MIN_SHARED,
                "min_jaccard": q.MIN_JACCARD,
                "limit": q.LIMIT,
            },
        )
    else:
        query, params = q.SQL_RELATED, {"uri": case.uri, "depth": case.depth, "limit": q.LIMIT}

    def run() -> list[tuple]:
        with conn.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()

    return run


def normalise(rows: list[tuple]) -> list[tuple]:
    """Make rows comparable: ints as int, floats rounded (float division may differ in
    the last bits between the two engines)."""
    return [tuple(round(v, 9) if isinstance(v, float) else v for v in row) for row in rows]


def timed(run: Callable[[], list[tuple]]) -> float:
    start = time.perf_counter()
    run()
    return (time.perf_counter() - start) * 1000  # milliseconds


# --------------------------------------------------------------------------------------
# Choosing the starting skills (stratified, fixed seed)
# --------------------------------------------------------------------------------------
def pick(rng: random.Random, candidates: dict[str, int], low: int, high: int, n: int) -> list[str]:
    pool = sorted(uri for uri, size in candidates.items() if low <= size <= high)
    return rng.sample(pool, min(n, len(pool)))


def largest_component(edges: list[tuple[str, str]]) -> set[str]:
    neighbours: dict[str, set[str]] = defaultdict(set)
    for a, b in edges:
        neighbours[a].add(b)
        neighbours[b].add(a)
    seen: set[str] = set()
    best: set[str] = set()
    for node in neighbours:
        if node in seen:
            continue
        component, stack = {node}, [node]
        while stack:  # depth-first search over the undirected edges
            for nxt in neighbours[stack.pop()]:
                if nxt not in component:
                    component.add(nxt)
                    stack.append(nxt)
        seen |= component
        best = max(best, component, key=len)
    return best


def select_cases(conn: Any, per_stratum: int) -> list[Case]:
    rng = random.Random(SEED)
    with conn.cursor() as cursor:
        cursor.execute("SELECT uri, preferred_label FROM skills")
        labels = dict(cursor.fetchall())
        cursor.execute(
            "SELECT skill_uri, count(*) FROM occupation_skill_relations GROUP BY skill_uri"
        )
        occupations = dict(cursor.fetchall())
        cursor.execute("SELECT source_skill_uri, target_skill_uri FROM skill_skill_relations")
        edges = cursor.fetchall()

    cases: list[Case] = []
    for stratum, (low, high) in COOC_STRATA.items():
        for uri in pick(rng, occupations, low, high, per_stratum):
            cases.append(Case("cooccurrence", None, stratum, uri, labels[uri]))

    component = largest_component(edges)
    degree: dict[str, int] = defaultdict(int)
    for a, b in edges:
        degree[a] += 1
        degree[b] += 1
    in_component = {uri: d for uri, d in degree.items() if uri in component}
    for stratum, (low, high) in RELATED_STRATA.items():
        for uri in pick(rng, in_component, low, high, per_stratum):
            for depth in (1, 2, 3, 4):
                cases.append(Case(f"related_depth_{depth}", depth, stratum, uri, labels[uri]))
    return cases


# --------------------------------------------------------------------------------------
# Measurements
# --------------------------------------------------------------------------------------
def check_identical(driver: Driver, conn: Any, cases: list[Case]) -> None:
    """Both databases must return exactly the same rows, in the same order."""
    for case in cases:
        graph = normalise(neo4j_runner(driver, case)())
        sql = normalise(postgres_runner(conn, case)())
        if graph != sql:
            raise SystemExit(
                f"RESULT MISMATCH for {case.query} {case.uri}: {len(graph)} vs {len(sql)} rows"
            )
        if len(graph) >= q.LIMIT:
            raise SystemExit(f"Result hit LIMIT {q.LIMIT} for {case.query} {case.uri}; raise LIMIT")
        case.rows = len(graph)
    print(f"Correctness: all {len(cases)} cases return identical rows in both databases.")


def measure_warm(
    driver: Driver, conn: Any, cases: list[Case], warmup: int, runs: int
) -> list[dict]:
    samples: list[dict] = []
    for index, case in enumerate(cases, start=1):
        runners = {"neo4j": neo4j_runner(driver, case), "postgres": postgres_runner(conn, case)}
        for _ in range(warmup):  # discarded: fills caches, compiles query plans
            for run in runners.values():
                run()
        times: dict[str, list[float]] = {"neo4j": [], "postgres": []}
        for i in range(runs):
            order = ("neo4j", "postgres") if i % 2 == 0 else ("postgres", "neo4j")
            for db in order:  # alternate who goes first, so neither always benefits
                times[db].append(timed(runners[db]))
        for db, values in times.items():
            samples.append(record(case, db, "warm", values))
        print(
            f"  warm {index:>2}/{len(cases)} {case.query:<16} {case.stratum:<20} "
            f"neo4j {statistics.median(times['neo4j']):7.2f} ms  "
            f"postgres {statistics.median(times['postgres']):7.2f} ms"
        )
    return samples


def restart_databases() -> tuple[Driver, Any]:
    """Restart both containers (empty database caches) and wait until both answer."""
    subprocess.run(
        ["docker", "compose", "restart", "neo4j", "postgres"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
    )
    deadline = time.time() + 180
    while True:
        try:
            driver = connect_neo4j()
            conn = connect_postgres()
            conn.autocommit = True
            # Connection set-up is not part of the cold measurement: open both first.
            driver.execute_query("RETURN 1")
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1")
            return driver, conn
        except (neo4j.exceptions.ServiceUnavailable, psycopg2.OperationalError, OSError):
            if time.time() > deadline:
                raise
            time.sleep(2)


def measure_cold(cases: list[Case], rounds: int) -> list[dict]:
    times: dict[tuple[int, str], list[float]] = defaultdict(list)
    for r in range(rounds):
        driver, conn = restart_databases()
        offset = (r * len(cases)) // max(rounds, 1)  # rotate the order per round
        ordered = list(enumerate(cases))[offset:] + list(enumerate(cases))[:offset]
        for index, case in ordered:
            times[(index, "neo4j")].append(timed(neo4j_runner(driver, case)))
            times[(index, "postgres")].append(timed(postgres_runner(conn, case)))
        driver.close()
        conn.close()
        print(f"  cold round {r + 1}/{rounds} done")
    return [record(cases[i], db, "cold", values) for (i, db), values in sorted(times.items())]


# --------------------------------------------------------------------------------------
# Statistics and output
# --------------------------------------------------------------------------------------
def stats(values: list[float]) -> dict[str, float]:
    p95 = (
        statistics.quantiles(values, n=100, method="inclusive")[94]
        if len(values) > 1
        else values[0]
    )
    return {
        "n": len(values),
        "median_ms": round(statistics.median(values), 3),
        "p95_ms": round(p95, 3),
        "min_ms": round(min(values), 3),
        "max_ms": round(max(values), 3),
        "mean_ms": round(statistics.mean(values), 3),
    }


def record(case: Case, db: str, mode: str, values: list[float]) -> dict:
    return {
        "query": case.query,
        "depth": case.depth,
        "stratum": case.stratum,
        "skill_uri": case.uri,
        "skill_label": case.label,
        "rows": case.rows,
        "database": db,
        "mode": mode,
        **stats(values),
        "samples_ms": [round(v, 3) for v in values],
    }


def summarise(samples: list[dict]) -> list[dict]:
    """Pool the runs of all skills in a stratum: median and p95 per (query, stratum, db, mode)."""
    pooled: dict[tuple, list[float]] = defaultdict(list)
    rows: dict[tuple, list[int]] = defaultdict(list)
    for s in samples:
        key = (s["query"], s["stratum"], s["mode"], s["database"])
        pooled[key] += s["samples_ms"]
        rows[key].append(s["rows"])
    summary = []
    for (query, stratum, mode, db), values in sorted(pooled.items()):
        summary.append(
            {
                "query": query,
                "stratum": stratum,
                "mode": mode,
                "database": db,
                "result_rows": rows[(query, stratum, mode, db)],
                **stats(values),
            }
        )
    return summary


def metadata(args: argparse.Namespace, driver: Driver, conn: Any) -> dict:
    with conn.cursor() as cursor:
        cursor.execute("SHOW server_version")
        pg_version = cursor.fetchone()[0]
        cursor.execute(
            "SELECT name, setting, unit FROM pg_settings WHERE name IN "
            "('shared_buffers','work_mem','effective_cache_size','jit')"
        )
        pg_settings = {name: f"{setting}{unit or ''}" for name, setting, unit in cursor.fetchall()}
    neo_version = driver.execute_query(
        "CALL dbms.components() YIELD versions RETURN versions[0]"
    ).records[0][0]
    return {
        "timestamp_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "esco_version": "v1.2.1",
        "neo4j_version": neo_version,
        "neo4j_memory": {"heap_max": "1G", "pagecache": "512M"},
        "postgres_version": pg_version,
        "postgres_settings": pg_settings,
        "python": platform.python_version(),
        "neo4j_driver": neo4j.__version__,
        "neo4j_call": NEO4J_CALL,
        "psycopg2": psycopg2.__version__,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "thresholds": {"min_shared": q.MIN_SHARED, "min_jaccard": q.MIN_JACCARD, "limit": q.LIMIT},
        "warmup_runs": args.warmup,
        "measured_runs": args.runs,
        "cold_rounds": args.cold_rounds,
        "seed": SEED,
        "skills_per_stratum": args.per_stratum,
        "timing": "client-side wall-clock, query sent until all rows received",
    }


def write_outputs(out: Path, meta: dict, cases: list[Case], samples: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    summary = summarise(samples)
    skills = sorted({(c.query.split("_depth")[0], c.stratum, c.uri, c.label) for c in cases})
    payload = {
        "metadata": meta,
        "skills": [
            {"benchmark": b, "stratum": s, "uri": u, "label": lbl} for b, s, u, lbl in skills
        ],
        "summary": summary,
        "per_skill": samples,
    }
    (out / "benchmark_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    columns = [
        "query",
        "stratum",
        "mode",
        "database",
        "n",
        "median_ms",
        "p95_ms",
        "min_ms",
        "max_ms",
        "mean_ms",
    ]
    with (out / "benchmark_results.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(summary)
    print(f"\nResults written to {out}")


def print_summary(samples: list[dict]) -> None:
    summary = {(s["query"], s["stratum"], s["mode"], s["database"]): s for s in summarise(samples)}
    print(
        f"\n{'query':<16} {'stratum':<20} {'mode':<5} {'neo4j med/p95 ms':>18} {'postgres med/p95 ms':>20} {'pg/neo':>7}"
    )
    for (query, stratum, mode, db), s in summary.items():
        if db != "neo4j":
            continue
        p = summary[(query, stratum, mode, "postgres")]
        print(
            f"{query:<16} {stratum:<20} {mode:<5} {s['median_ms']:>8.2f} / {s['p95_ms']:>7.2f} "
            f"{p['median_ms']:>9.2f} / {p['p95_ms']:>8.2f} {p['median_ms'] / s['median_ms']:>7.2f}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--runs", type=int, default=100)
    parser.add_argument("--cold-rounds", type=int, default=3)
    parser.add_argument("--per-stratum", type=int, default=SKILLS_PER_STRATUM)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--quick", action="store_true", help="harness test: 1 skill/stratum, 2+5 runs, no cold"
    )
    parser.add_argument(
        "--neo4j-call",
        choices=["execute_query", "session_run"],
        default="execute_query",
        help="how the Neo4j driver runs a query (Phase 6 results: execute_query; API since "
        "Phase 7: session_run)",
    )
    args = parser.parse_args()
    global NEO4J_CALL
    NEO4J_CALL = args.neo4j_call
    if args.quick:
        args.warmup, args.runs, args.cold_rounds, args.per_stratum = 2, 5, 0, 1

    driver = connect_neo4j()
    conn = connect_postgres()
    conn.autocommit = True  # every query is its own statement, like the API
    cases = select_cases(conn, args.per_stratum)
    print(f"{len(cases)} cases ({args.per_stratum} skill(s) per stratum)")
    check_identical(driver, conn, cases)
    meta = metadata(args, driver, conn)

    print("Warm measurements")
    samples = measure_warm(driver, conn, cases, args.warmup, args.runs)
    driver.close()
    conn.close()
    if args.cold_rounds:
        print("Cold measurements (restarting containers)")
        samples += measure_cold(cases, args.cold_rounds)

    print_summary(samples)
    write_outputs(args.out, meta, cases, samples)
    return 0


if __name__ == "__main__":
    sys.exit(main())
