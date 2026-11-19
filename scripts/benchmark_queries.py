"""The queries compared in the benchmark (ADR-009).

Cypher: imported unchanged from the API (backend/app/services/skill_service.py), so the
benchmark measures exactly what the application runs.

SQL: written to return exactly the same rows as the Cypher, with the same thresholds
(ADR-004) and the same ordering. run_benchmark.py checks that the results are identical
before it measures anything.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make the backend package importable from scripts/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.config import settings  # noqa: E402
from app.services.skill_service import COOCCURRENCE_QUERY, ESCO_RELATED_QUERY  # noqa: E402

MIN_SHARED = settings.cooccurrence_min_shared  # 2
MIN_JACCARD = settings.cooccurrence_min_jaccard  # 0.2
LIMIT = 200  # the API maximum; larger than any result in this benchmark (checked)

CYPHER_COOCCURRENCE = COOCCURRENCE_QUERY


def cypher_related(depth: int) -> str:
    """The API's RELATED_TO traversal; depth is formatted in, as in the API."""
    return ESCO_RELATED_QUERY.format(depth=depth)


# Co-occurrence in SQL, step by step (same logic as the Cypher):
#   start_occ: the occupations that require the start skill
#   pairs:     every other skill of those occupations, with the number of shared
#              occupations (= Cypher's count(*) per `other`), kept if >= min_shared
#   scored:    Jaccard = shared / (|occ(start)| + |occ(other)| - shared)
#              (= Cypher's COUNT { ... } subqueries)
SQL_COOCCURRENCE = """
WITH start_occ AS (
    SELECT occupation_uri
    FROM occupation_skill_relations
    WHERE skill_uri = %(uri)s
),
pairs AS (
    SELECT osr.skill_uri AS other, count(*) AS shared
    FROM start_occ so
    JOIN occupation_skill_relations osr ON osr.occupation_uri = so.occupation_uri
    WHERE osr.skill_uri <> %(uri)s
    GROUP BY osr.skill_uri
    HAVING count(*) >= %(min_shared)s
),
scored AS (
    SELECT p.other, p.shared,
           p.shared::float8 / (
               (SELECT count(*) FROM start_occ)
             + (SELECT count(*) FROM occupation_skill_relations d WHERE d.skill_uri = p.other)
             - p.shared
           ) AS jaccard
    FROM pairs p
)
SELECT sc.other AS uri,
       (SELECT s.preferred_label FROM skills s WHERE s.uri = sc.other) AS preferred_label,
       sc.shared, sc.jaccard
FROM scored sc
WHERE sc.jaccard >= %(min_jaccard)s
ORDER BY sc.jaccard DESC, sc.shared DESC, preferred_label
LIMIT %(limit)s
"""
# Label lookup as a scalar subquery (one primary-key lookup per RESULT row) instead of
# `JOIN skills`: with the join, the planner overestimated the rows and chose a
# sequential scan + hash join over all 13,939 skills. Same rows, measured up to 33%
# faster for large skills (BUILD_LOG Phase 6, "fair SQL").

# RELATED_TO traversal in SQL: a recursive CTE (PROJECT_PLAN section 7).
#   edges: every relation in both directions (= Cypher's pattern without an arrow).
#          NOT MATERIALIZED makes PostgreSQL inline it, so the join below can use the
#          primary key (source) and idx_ssr_target_source (target) instead of scanning
#          a temporary copy of all edges.
#   walk:  breadth-first by level. UNION (not UNION ALL) removes duplicate (uri, depth)
#          rows, so a skill reached by several paths at the same depth is kept once.
#   final: min(depth) per skill = shortest distance (= Cypher's min(length(path))),
#          then the label per result row.
SQL_RELATED = """
WITH RECURSIVE edges AS NOT MATERIALIZED (
    SELECT source_skill_uri AS a, target_skill_uri AS b FROM skill_skill_relations
    UNION ALL
    SELECT target_skill_uri AS a, source_skill_uri AS b FROM skill_skill_relations
),
walk (uri, depth) AS (
    SELECT e.b, 1 FROM edges e WHERE e.a = %(uri)s
    UNION
    SELECT e.b, w.depth + 1
    FROM walk w
    JOIN edges e ON e.a = w.uri
    WHERE w.depth < %(depth)s
)
SELECT d.uri,
       (SELECT s.preferred_label FROM skills s WHERE s.uri = d.uri) AS preferred_label,
       d.distance
FROM (
    SELECT uri, min(depth) AS distance
    FROM walk
    WHERE uri <> %(uri)s
    GROUP BY uri
) d
ORDER BY d.distance, preferred_label
LIMIT %(limit)s
"""
# Group first, then look up the label per result row. The planner cannot estimate how
# many rows a recursive CTE produces (it guessed ~50,000 for 41 real rows), so with a
# plain `JOIN skills` it chose a sequential scan + hash join over all skills: ~11 ms
# fixed cost. This version returns the same rows in 2.5-5 ms (BUILD_LOG Phase 6).
