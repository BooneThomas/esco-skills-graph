"""
Integration tests for occupation search and the skill gap on the real ESCO data.
Skipped automatically when Neo4j is not reachable (see conftest.neo4j_driver).

Expected numbers were checked in Neo4j on ESCO v1.2.1 (BUILD_LOG Phase 4):
"software developer" requires 24 essential and 84 optional skills.
"""

import pytest
from neo4j import Driver

from app.services import gap_service, occupation_service
from app.services.errors import NotFoundError

pytestmark = pytest.mark.integration

SOFTWARE_DEVELOPER = "http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1"
PYTHON = "http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"


def test_occupation_search_finds_software_developer_first(neo4j_driver: Driver) -> None:
    results = occupation_service.search_occupations(neo4j_driver, "software developer", 5)
    assert results[0].uri == SOFTWARE_DEVELOPER
    assert results[0].isco_group == "2512"


def test_gap_without_current_skills_lists_every_required_skill(neo4j_driver: Driver) -> None:
    gap = gap_service.compute_skill_gap(neo4j_driver, SOFTWARE_DEVELOPER, [])
    assert (gap.coverage.essential_total, gap.coverage.optional_total) == (24, 84)
    assert len(gap.missing_skills.essential) == 24
    assert gap.coverage.essential_percentage == 0.0


def test_gap_with_python_covers_one_optional_skill(neo4j_driver: Driver) -> None:
    gap = gap_service.compute_skill_gap(neo4j_driver, SOFTWARE_DEVELOPER, [PYTHON])
    assert [s.uri for s in gap.covered_skills.optional] == [PYTHON]
    assert gap.coverage.optional_covered == 1
    assert gap.coverage.optional_percentage == 1.2  # 1 / 84


def test_gap_with_all_essential_skills_is_100_percent(neo4j_driver: Driver) -> None:
    essential = [
        s.uri
        for s in gap_service.compute_skill_gap(
            neo4j_driver, SOFTWARE_DEVELOPER, []
        ).missing_skills.essential
    ]
    gap = gap_service.compute_skill_gap(neo4j_driver, SOFTWARE_DEVELOPER, essential)
    assert gap.coverage.essential_percentage == 100.0
    assert gap.missing_skills.essential == []


def test_gap_unknown_skill_is_reported(neo4j_driver: Driver) -> None:
    with pytest.raises(NotFoundError, match="http://x/unknown"):
        gap_service.compute_skill_gap(
            neo4j_driver, SOFTWARE_DEVELOPER, [PYTHON, "http://x/unknown"]
        )
