"""
Integration tests for the learning path on the real ESCO data.
Skipped automatically when Neo4j is not reachable (see conftest.neo4j_driver).

Profile used (BUILD_LOG Phase 5): a person who knows Python, JavaScript, SQL and
"computer programming" and wants to become a "software developer".
"""

import pytest
from neo4j import Driver

from app.models.skill import ProximitySource
from app.services import path_service
from app.services.path_service import sort_key

pytestmark = pytest.mark.integration

SOFTWARE_DEVELOPER = "http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1"
PROFILE_LABELS = ["Python (computer programming)", "JavaScript", "SQL", "computer programming"]


@pytest.fixture(scope="module")
def profile(neo4j_driver: Driver) -> list[str]:
    records = neo4j_driver.execute_query(
        "MATCH (s:Skill) WHERE s.preferredLabel IN $labels RETURN s.uri AS uri",
        labels=PROFILE_LABELS,
    ).records
    return [r["uri"] for r in records]


def test_path_contains_every_missing_skill_once(neo4j_driver: Driver, profile: list[str]) -> None:
    result = path_service.compute_learning_path(neo4j_driver, SOFTWARE_DEVELOPER, profile)
    uris = [i.skill.uri for i in result.learning_path]
    assert len(uris) == len(set(uris)) == result.count == 108 - 4  # 4 of 108 are covered
    assert not set(profile) & set(uris)


def test_path_is_sorted_by_the_documented_priority(
    neo4j_driver: Driver, profile: list[str]
) -> None:
    items = path_service.compute_learning_path(
        neo4j_driver, SOFTWARE_DEVELOPER, profile
    ).learning_path
    assert [sort_key(i) for i in items] == sorted(sort_key(i) for i in items)
    assert [i.rank for i in items] == list(range(1, len(items) + 1))


def test_path_uses_both_sources(neo4j_driver: Driver, profile: list[str]) -> None:
    items = path_service.compute_learning_path(
        neo4j_driver, SOFTWARE_DEVELOPER, profile
    ).learning_path
    sources = {i.proximity.source for i in items}
    assert {ProximitySource.ESCO, ProximitySource.COOCCURRENCE} <= sources
    for item in items:
        if item.proximity.source is ProximitySource.ESCO:
            assert 1 <= item.proximity.hops <= 2
        if item.proximity.source is ProximitySource.COOCCURRENCE:
            assert item.proximity.jaccard >= 0.2 and item.proximity.shared_occupations >= 2


def test_path_is_deterministic(neo4j_driver: Driver, profile: list[str]) -> None:
    first = path_service.compute_learning_path(neo4j_driver, SOFTWARE_DEVELOPER, profile)
    second = path_service.compute_learning_path(neo4j_driver, SOFTWARE_DEVELOPER, profile)
    assert first == second
