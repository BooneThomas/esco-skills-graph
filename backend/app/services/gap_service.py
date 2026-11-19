"""
Skill gap: which skills of a target occupation does a person have, and which not?
(PROJECT_PLAN section 6.2, ADR-007)

Split of responsibilities:
  - Cypher fetches data: the occupation, its required skills, and which of the
    given skill URIs exist.
  - Python does the set logic (`partition_skills`): covered = required ∩ current,
    missing = required − current. A pure function, so it is easy to test.
"""

from typing import Any

from neo4j import Driver

from app.database import read
from app.models.occupation import OccupationBase
from app.models.skill import CoverageStats, SkillBase, SkillGapResponse, SkillsByRelation
from app.services import occupation_service
from app.services.errors import NotFoundError

RELATION_TYPES = ("essential", "optional")

# Which of the given URIs are existing skills? (One query for the whole list.)
EXISTING_SKILLS_QUERY = """
UNWIND $uris AS uri
MATCH (s:Skill {uri: uri})
RETURN s.uri AS uri
"""


def find_unknown_skill_uris(driver: Driver, uris: list[str]) -> list[str]:
    """URIs from the list that are not Skill nodes, in input order."""
    if not uris:
        return []
    existing = {row["uri"] for row in read(driver, EXISTING_SKILLS_QUERY, uris=uris)}
    return [uri for uri in uris if uri not in existing]


def percentage(covered: int, total: int) -> float | None:
    """Covered share in % with 1 decimal; None when there is nothing to cover (ADR-007)."""
    return round(100 * covered / total, 1) if total else None


def partition_skills(
    required: list[dict[str, Any]], current_uris: set[str]
) -> tuple[SkillsByRelation, SkillsByRelation, CoverageStats]:
    """Split the required skills into covered and missing, per relationType.

    `required` rows have uri, preferredLabel, relationType. The order of `required`
    (alphabetical from the query) is kept in both lists.
    """
    covered: dict[str, list[SkillBase]] = {rt: [] for rt in RELATION_TYPES}
    missing: dict[str, list[SkillBase]] = {rt: [] for rt in RELATION_TYPES}
    for row in required:
        skill = SkillBase(uri=row["uri"], preferred_label=row["preferredLabel"])
        target = covered if row["uri"] in current_uris else missing
        target[row["relationType"]].append(skill)

    def total(rt: str) -> int:
        return len(covered[rt]) + len(missing[rt])

    coverage = CoverageStats(
        essential_total=total("essential"),
        essential_covered=len(covered["essential"]),
        essential_percentage=percentage(len(covered["essential"]), total("essential")),
        optional_total=total("optional"),
        optional_covered=len(covered["optional"]),
        optional_percentage=percentage(len(covered["optional"]), total("optional")),
    )
    return SkillsByRelation(**covered), SkillsByRelation(**missing), coverage


def compute_skill_gap(
    driver: Driver, occupation_uri: str, current_skill_uris: list[str]
) -> SkillGapResponse:
    """Full skill gap. Raises NotFoundError for an unknown occupation or skill URI."""
    occupation = occupation_service.get_occupation_by_uri(driver, occupation_uri)
    if occupation is None:
        raise NotFoundError(f"Occupation with URI '{occupation_uri}' not found")

    current = list(dict.fromkeys(current_skill_uris))  # drop duplicates, keep order
    unknown = find_unknown_skill_uris(driver, current)
    if unknown:
        raise NotFoundError(f"Skill URI(s) not found: {', '.join(unknown)}")

    required = occupation_service.get_occupation_skills(driver, occupation_uri)
    covered, missing, coverage = partition_skills(required, set(current))
    return SkillGapResponse(
        occupation=OccupationBase(uri=occupation.uri, preferred_label=occupation.preferred_label),
        covered_skills=covered,
        missing_skills=missing,
        coverage=coverage,
    )
