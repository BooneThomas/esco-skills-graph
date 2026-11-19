"""
Occupation queries: search, lookup by URI, and the skills an occupation requires.
"""

from typing import Any

from neo4j import Driver

from app.database import read
from app.models.occupation import OccupationSummary
from app.services.fulltext import build_fulltext_query

SEARCH_QUERY = """
CALL db.index.fulltext.queryNodes('occupation_label_fulltext', $search) YIELD node, score
RETURN node.uri AS uri, node.preferredLabel AS preferredLabel, node.iscoGroup AS iscoGroup
ORDER BY score DESC, size(node.preferredLabel), node.preferredLabel
LIMIT $limit
"""

GET_OCCUPATION_QUERY = """
MATCH (o:Occupation {uri: $uri})
RETURN o.uri AS uri, o.preferredLabel AS preferredLabel, o.iscoGroup AS iscoGroup
"""

# All required skills with their relationType (essential/optional), PROJECT_PLAN 6.2.
OCCUPATION_SKILLS_QUERY = """
MATCH (:Occupation {uri: $uri})-[r:REQUIRES_SKILL]->(s:Skill)
RETURN s.uri AS uri, s.preferredLabel AS preferredLabel, r.relationType AS relationType
ORDER BY s.preferredLabel
"""


def search_occupations(driver: Driver, text: str, limit: int) -> list[OccupationSummary]:
    search = build_fulltext_query(text)
    if not search:
        return []
    rows = read(driver, SEARCH_QUERY, search=search, limit=limit)
    return [OccupationSummary.model_validate(row) for row in rows]


def get_occupation_by_uri(driver: Driver, uri: str) -> OccupationSummary | None:
    rows = read(driver, GET_OCCUPATION_QUERY, uri=uri)
    return OccupationSummary.model_validate(rows[0]) if rows else None


def get_occupation_skills(driver: Driver, uri: str) -> list[dict[str, Any]]:
    """Rows with uri, preferredLabel, relationType; sorted by label."""
    return read(driver, OCCUPATION_SKILLS_QUERY, uri=uri)
