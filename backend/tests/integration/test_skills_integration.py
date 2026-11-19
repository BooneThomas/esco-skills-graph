"""
Integration tests: the real Cypher queries against the imported ESCO data.

Skipped automatically when Neo4j is not reachable (see conftest.neo4j_driver), so
CI stays green without a database. Run locally with Neo4j up and the data imported:
    pytest tests/integration -v

Expected values come from Phase 1/2 measurements on ESCO v1.2.1 (BUILD_LOG).
"""

import pytest
from neo4j import Driver

from app.models.skill import RelatedSource
from app.services import skill_service

pytestmark = pytest.mark.integration

PYTHON_URI = "http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"


def test_search_finds_python_first(neo4j_driver: Driver) -> None:
    results = skill_service.search_skills(neo4j_driver, "python", 5)
    assert results[0].uri == PYTHON_URI


def test_search_with_special_characters_does_not_fail(neo4j_driver: Driver) -> None:
    labels = [r.preferred_label for r in skill_service.search_skills(neo4j_driver, "c++", 10)]
    assert "C++" in labels


def test_esco_related_depth_1_is_the_single_esco_relation(neo4j_driver: Driver) -> None:
    _, related = skill_service.get_related_skills(
        neo4j_driver, PYTHON_URI, RelatedSource.ESCO, 1, 50
    )
    assert [(r.preferred_label, r.distance) for r in related] == [("use scripting programming", 1)]


def test_esco_distances_never_exceed_depth_and_are_sorted(neo4j_driver: Driver) -> None:
    _, related = skill_service.get_related_skills(
        neo4j_driver, PYTHON_URI, RelatedSource.ESCO, 4, 200
    )
    distances = [r.distance for r in related]
    assert distances == sorted(distances)
    assert max(distances) <= 4


def test_cooccurrence_matches_phase_2_analysis(neo4j_driver: Driver) -> None:
    _, related = skill_service.get_related_skills(
        neo4j_driver, PYTHON_URI, RelatedSource.COOCCURRENCE, 2, 50
    )
    top = related[0]
    assert (top.preferred_label, top.shared_occupations, top.jaccard) == ("C++", 46, 0.92)
    assert all(r.jaccard >= 0.2 and r.shared_occupations >= 2 for r in related)


def test_both_contains_esco_first_and_marks_overlap(neo4j_driver: Driver) -> None:
    _, related = skill_service.get_related_skills(
        neo4j_driver, PYTHON_URI, RelatedSource.BOTH, 2, 200
    )
    sources = [r.source for r in related]
    first_cooc_only = sources.index(RelatedSource.COOCCURRENCE)
    assert RelatedSource.COOCCURRENCE not in sources[:first_cooc_only]
    assert all(s is RelatedSource.COOCCURRENCE for s in sources[first_cooc_only:])
    assert RelatedSource.BOTH in sources


def test_unknown_skill_returns_none(neo4j_driver: Driver) -> None:
    assert (
        skill_service.get_related_skills(neo4j_driver, "http://x/none", RelatedSource.BOTH, 2, 5)
        is None
    )
