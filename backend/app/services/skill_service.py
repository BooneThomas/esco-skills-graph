"""
Skill queries: search, lookup by URI, and related skills (PROJECT_PLAN section 6.1).

Structure:
  - Cypher strings are module constants, so they are easy to read and to test.
  - `read()` (= app.database.read) runs one read query and returns plain dicts.
  - Pure Python helpers (`build_fulltext_query`, `merge_related`) hold the logic that
    is not Cypher, so they can be unit-tested without a database.

All queries use parameters ($uri, $limit, ...) and never paste user input into the
query text. The one exception is the traversal depth, see ESCO_RELATED_QUERY.
"""

from typing import Any

from neo4j import Driver

from app.config import settings
from app.database import read
from app.models.skill import (
    GraphEdge,
    GraphNode,
    NeighbourhoodResponse,
    RelatedSkill,
    RelatedSource,
    SkillBase,
    SkillSummary,
)
from app.services.fulltext import build_fulltext_query

MIN_DEPTH, MAX_DEPTH = 1, 4
MAX_LIMIT = 200  # also the API maximum for `limit`

SEARCH_QUERY = """
CALL db.index.fulltext.queryNodes('skill_label_fulltext', $search) YIELD node, score
RETURN node.uri AS uri, node.preferredLabel AS preferredLabel,
       node.skillType AS skillType, node.reuseLevel AS reuseLevel
ORDER BY score DESC, size(node.preferredLabel), node.preferredLabel
LIMIT $limit
"""

GET_SKILL_QUERY = """
MATCH (s:Skill {uri: $uri})
RETURN s.uri AS uri, s.preferredLabel AS preferredLabel,
       s.skillType AS skillType, s.reuseLevel AS reuseLevel
"""

# Variable-length bounds (*1..N) cannot be query parameters in Cypher, so the depth is
# formatted into the text. Safe: get_related_skills only accepts an int from 1 to 4.
# The pattern has no arrow: RELATED_TO is traversed in both directions (ADR-005).
ESCO_RELATED_QUERY = """
MATCH path = (start:Skill {{uri: $uri}})-[:RELATED_TO*1..{depth}]-(related:Skill)
WHERE related <> start
WITH related, min(length(path)) AS distance
RETURN related.uri AS uri, related.preferredLabel AS preferredLabel, distance
ORDER BY distance, preferredLabel
LIMIT $limit
"""

# Co-occurrence, computed at query time (ADR-004):
#   shared  = occupations that require both skills (one path per shared occupation)
#   jaccard = shared / (occupations(s) + occupations(other) - shared)
# COUNT { ... } reads a node's number of REQUIRES_SKILL relationships.
COOCCURRENCE_QUERY = """
MATCH (s:Skill {uri: $uri})<-[:REQUIRES_SKILL]-(:Occupation)-[:REQUIRES_SKILL]->(other:Skill)
WHERE other <> s
WITH s, other, count(*) AS shared
WHERE shared >= $minShared
WITH other, shared,
     toFloat(shared) / (COUNT { (s)<-[:REQUIRES_SKILL]-() }
                        + COUNT { (other)<-[:REQUIRES_SKILL]-() } - shared) AS jaccard
WHERE jaccard >= $minJaccard
RETURN other.uri AS uri, other.preferredLabel AS preferredLabel, shared, jaccard
ORDER BY jaccard DESC, shared DESC, preferredLabel
LIMIT $limit
"""


def search_skills(driver: Driver, text: str, limit: int) -> list[SkillSummary]:
    search = build_fulltext_query(text)
    if not search:
        return []
    rows = read(driver, SEARCH_QUERY, search=search, limit=limit)
    return [SkillSummary.model_validate(row) for row in rows]


def get_skill_by_uri(driver: Driver, uri: str) -> SkillSummary | None:
    rows = read(driver, GET_SKILL_QUERY, uri=uri)
    return SkillSummary.model_validate(rows[0]) if rows else None


def esco_related(driver: Driver, uri: str, depth: int, limit: int) -> list[dict[str, Any]]:
    if not (isinstance(depth, int) and MIN_DEPTH <= depth <= MAX_DEPTH):
        raise ValueError(f"depth must be an int between {MIN_DEPTH} and {MAX_DEPTH}")
    return read(driver, ESCO_RELATED_QUERY.format(depth=depth), uri=uri, limit=limit)


def cooccurring(driver: Driver, uri: str, limit: int) -> list[dict[str, Any]]:
    return read(
        driver,
        COOCCURRENCE_QUERY,
        uri=uri,
        minShared=settings.cooccurrence_min_shared,
        minJaccard=settings.cooccurrence_min_jaccard,
        limit=limit,
    )


def merge_related(
    esco_rows: list[dict[str, Any]], cooc_rows: list[dict[str, Any]], limit: int
) -> list[RelatedSkill]:
    """Combine both sources (source=both), PROJECT_PLAN section 6.1 C.

    1. ESCO results first, in their order (distance, label): curated statements.
    2. Then co-occurrence-only results, in their order (Jaccard descending).
    3. A skill found by both gets source "both" and both scores, at its ESCO position.
    4. Cut to `limit` after merging.
    """
    cooc_by_uri = {row["uri"]: row for row in cooc_rows}
    merged: list[RelatedSkill] = []
    for row in esco_rows:
        cooc = cooc_by_uri.get(row["uri"])
        merged.append(
            RelatedSkill(
                uri=row["uri"],
                preferred_label=row["preferredLabel"],
                source=RelatedSource.BOTH if cooc else RelatedSource.ESCO,
                distance=row["distance"],
                jaccard=round(cooc["jaccard"], 3) if cooc else None,
                shared_occupations=cooc["shared"] if cooc else None,
            )
        )
    esco_uris = {row["uri"] for row in esco_rows}
    merged.extend(_cooc_skill(row) for row in cooc_rows if row["uri"] not in esco_uris)
    return merged[:limit]


def _cooc_skill(row: dict[str, Any]) -> RelatedSkill:
    return RelatedSkill(
        uri=row["uri"],
        preferred_label=row["preferredLabel"],
        source=RelatedSource.COOCCURRENCE,
        jaccard=round(row["jaccard"], 3),
        shared_occupations=row["shared"],
    )


def get_related_skills(
    driver: Driver, uri: str, source: RelatedSource, depth: int, limit: int
) -> tuple[SkillBase, list[RelatedSkill]] | None:
    """Related skills of `uri`, or None if the skill does not exist."""
    start = get_skill_by_uri(driver, uri)
    if start is None:
        return None
    base = SkillBase(uri=start.uri, preferred_label=start.preferred_label)

    if source is RelatedSource.ESCO:
        rows = esco_related(driver, uri, depth, limit)
        return base, merge_related(rows, [], limit)
    if source is RelatedSource.COOCCURRENCE:
        return base, [_cooc_skill(row) for row in cooccurring(driver, uri, limit)]

    # both: fetch the co-occurrence list with the maximum limit, so that every ESCO
    # result that also co-occurs is recognised as "both". This is cheap: with the
    # ADR-004 thresholds no skill has more than 87 co-occurring skills.
    esco_rows = esco_related(driver, uri, depth, limit)
    cooc_rows = cooccurring(driver, uri, MAX_LIMIT)
    return base, merge_related(esco_rows, cooc_rows, limit)


# --- Graph neighbourhood (PROJECT_PLAN section 5.6) --------------------------------------
# Occupations that require the skill; essential first ('essential' < 'optional').
REQUIRING_OCCUPATIONS_QUERY = """
MATCH (o:Occupation)-[r:REQUIRES_SKILL]->(:Skill {uri: $uri})
RETURN o.uri AS uri, o.preferredLabel AS preferredLabel, r.relationType AS relationType
ORDER BY r.relationType, o.preferredLabel
LIMIT $limit
"""

# The stored RELATED_TO edges between the selected skills, in their real direction.
EDGES_BETWEEN_SKILLS_QUERY = """
MATCH (a:Skill)-[r:RELATED_TO]->(b:Skill)
WHERE a.uri IN $uris AND b.uri IN $uris
RETURN a.uri AS source, b.uri AS target, r.relationType AS relationType
ORDER BY source, target
"""


def get_neighbourhood(
    driver: Driver, uri: str, depth: int, limit: int
) -> NeighbourhoodResponse | None:
    """A bounded subgraph around a skill, for the frontend graph view.

    Node budget `limit` (centre included), filled in this order:
      1. ESCO-related skills up to `depth` hops, nearest first (same query as /related);
      2. occupations that require the centre skill, essential first.
    Edges: only relationships that exist in the database (no co-occurrence).
    """
    center = get_skill_by_uri(driver, uri)
    if center is None:
        return None
    nodes = [GraphNode(id=center.uri, label=center.preferred_label, type="Skill", is_center=True)]

    related = esco_related(driver, uri, depth, limit - 1) if limit > 1 else []
    nodes += [GraphNode(id=r["uri"], label=r["preferredLabel"], type="Skill") for r in related]

    remaining = limit - len(nodes)
    occupations = (
        read(driver, REQUIRING_OCCUPATIONS_QUERY, uri=uri, limit=remaining) if remaining > 0 else []
    )
    nodes += [
        GraphNode(id=o["uri"], label=o["preferredLabel"], type="Occupation") for o in occupations
    ]

    skill_uris = [n.id for n in nodes if n.type == "Skill"]
    edges = [
        GraphEdge(
            source=e["source"],
            target=e["target"],
            type="RELATED_TO",
            relation_type=e["relationType"],
        )
        for e in read(driver, EDGES_BETWEEN_SKILLS_QUERY, uris=skill_uris)
    ]
    edges += [
        GraphEdge(
            source=o["uri"], target=uri, type="REQUIRES_SKILL", relation_type=o["relationType"]
        )
        for o in occupations
    ]
    return NeighbourhoodResponse(nodes=nodes, edges=edges)
