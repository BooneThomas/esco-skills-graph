"""
Unit tests for app/services/skill_service.py, without a database (FakeDriver).
"""

from typing import Any

import pytest

from app.models.skill import RelatedSource
from app.services import skill_service
from app.services.fulltext import build_fulltext_query
from app.services.skill_service import merge_related
from tests.fakes import FakeDriver

START = {"uri": "u:start", "preferredLabel": "start", "skillType": "knowledge", "reuseLevel": None}
GET_SKILL = "RETURN s.uri AS uri"  # text that only appears in GET_SKILL_QUERY


def esco(uri: str, distance: int) -> dict[str, Any]:
    return {"uri": uri, "preferredLabel": uri.upper(), "distance": distance}


def cooc(uri: str, jaccard: float, shared: int = 3) -> dict[str, Any]:
    return {"uri": uri, "preferredLabel": uri.upper(), "jaccard": jaccard, "shared": shared}


# --- build_fulltext_query ----------------------------------------------------------
def test_fulltext_query_matches_exact_or_prefix_for_every_word() -> None:
    assert build_fulltext_query("Pyth prog") == "(pyth OR pyth*) AND (prog OR prog*)"


def test_fulltext_query_escapes_lucene_special_characters() -> None:
    assert build_fulltext_query("c++") == r"(c\+\+ OR c\+\+*)"
    assert build_fulltext_query("a:b (x)") == r"(a\:b OR a\:b*) AND (\(x\) OR \(x\)*)"


def test_fulltext_query_of_only_spaces_is_empty() -> None:
    assert build_fulltext_query("   ") == ""


# --- merge_related (source=both) -----------------------------------------------------
def test_merge_puts_esco_first_then_cooccurrence_only() -> None:
    result = merge_related([esco("a", 1), esco("b", 2)], [cooc("c", 0.9), cooc("d", 0.5)], 10)
    assert [r.uri for r in result] == ["a", "b", "c", "d"]
    assert [r.source for r in result] == ["esco", "esco", "cooccurrence", "cooccurrence"]


def test_merge_marks_skill_found_by_both_and_keeps_esco_position() -> None:
    result = merge_related([esco("a", 1), esco("b", 2)], [cooc("b", 0.7654, 5), cooc("c", 0.9)], 10)
    assert [r.uri for r in result] == ["a", "b", "c"]
    both = result[1]
    assert both.source is RelatedSource.BOTH
    assert (both.distance, both.jaccard, both.shared_occupations) == (2, 0.765, 5)


def test_merge_applies_limit_after_merging() -> None:
    result = merge_related([esco("a", 1)], [cooc("b", 0.9), cooc("c", 0.8)], 2)
    assert [r.uri for r in result] == ["a", "b"]


def test_merge_with_no_results_is_empty() -> None:
    assert merge_related([], [], 10) == []


# --- get_related_skills ----------------------------------------------------------------
def test_unknown_skill_returns_none() -> None:
    assert (
        skill_service.get_related_skills(FakeDriver({}), "u:x", RelatedSource.BOTH, 2, 50) is None
    )


def test_source_esco_runs_only_the_traversal_with_the_requested_depth() -> None:
    driver = FakeDriver({GET_SKILL: [START], "RELATED_TO*1..3": [esco("a", 1)]})
    start, related = skill_service.get_related_skills(driver, "u:start", RelatedSource.ESCO, 3, 50)
    assert start.preferred_label == "start"
    assert [r.uri for r in related] == ["a"]
    queries = [q for q, _ in driver.calls]
    assert any("RELATED_TO*1..3" in q for q in queries)
    assert not any("REQUIRES_SKILL" in q for q in queries)


def test_source_cooccurrence_passes_the_adr_004_thresholds() -> None:
    driver = FakeDriver({GET_SKILL: [START], "minJaccard": [cooc("c", 0.4)]})
    _, related = skill_service.get_related_skills(
        driver, "u:start", RelatedSource.COOCCURRENCE, 2, 50
    )
    assert [(r.uri, r.source, r.distance) for r in related] == [("c", "cooccurrence", None)]
    params = next(p for q, p in driver.calls if "minJaccard" in q)
    assert (params["minShared"], params["minJaccard"]) == (2, 0.2)


def test_source_both_fetches_full_cooccurrence_list() -> None:
    driver = FakeDriver({GET_SKILL: [START]})
    skill_service.get_related_skills(driver, "u:start", RelatedSource.BOTH, 2, 5)
    params = next(p for q, p in driver.calls if "minJaccard" in q)
    assert params["limit"] == skill_service.MAX_LIMIT


@pytest.mark.parametrize("depth", [0, 5, "2"])
def test_invalid_depth_is_rejected_before_it_reaches_the_query(depth: Any) -> None:
    with pytest.raises(ValueError):
        skill_service.esco_related(FakeDriver({}), "u:start", depth, 10)


# --- get_neighbourhood ------------------------------------------------------------------
NEIGHBOUR_ROWS = [esco("b", 1), esco("d", 1), esco("c", 2)]
OCC_ROWS = [
    {"uri": "o1", "preferredLabel": "O1", "relationType": "essential"},
    {"uri": "o2", "preferredLabel": "O2", "relationType": "optional"},
]


def neighbourhood_driver() -> FakeDriver:
    return FakeDriver(
        {
            GET_SKILL: [START],
            "RELATED_TO*1..": lambda p: NEIGHBOUR_ROWS[: p["limit"]],
            "MATCH (o:Occupation)-[r:REQUIRES_SKILL]": lambda p: OCC_ROWS[: p["limit"]],
            "WHERE a.uri IN $uris": [
                {"source": "u:start", "target": "b", "relationType": "essential"}
            ],
        }
    )


def test_neighbourhood_fills_skills_first_then_occupations() -> None:
    result = skill_service.get_neighbourhood(neighbourhood_driver(), "u:start", 2, 50)
    assert [(n.id, n.type, n.is_center) for n in result.nodes] == [
        ("u:start", "Skill", True),
        ("b", "Skill", False),
        ("d", "Skill", False),
        ("c", "Skill", False),
        ("o1", "Occupation", False),
        ("o2", "Occupation", False),
    ]
    assert [(e.source, e.target, e.type) for e in result.edges] == [
        ("u:start", "b", "RELATED_TO"),
        ("o1", "u:start", "REQUIRES_SKILL"),
        ("o2", "u:start", "REQUIRES_SKILL"),
    ]


def test_neighbourhood_node_budget_includes_the_centre() -> None:
    driver = neighbourhood_driver()
    result = skill_service.get_neighbourhood(driver, "u:start", 1, 3)
    related_params = next(p for q, p in driver.calls if "RELATED_TO*1.." in q)
    assert related_params["limit"] == 2  # 3 nodes minus the centre
    assert [n.id for n in result.nodes] == ["u:start", "b", "d"]
    # budget used up by skills: the occupation query is not even sent
    assert not any("MATCH (o:Occupation)-[r:REQUIRES_SKILL]" in q for q, _ in driver.calls)


def test_neighbourhood_of_unknown_skill_is_none() -> None:
    assert skill_service.get_neighbourhood(FakeDriver({}), "u:none", 1, 50) is None
