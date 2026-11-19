"""
Unit tests for app/services/path_service.py (learning path), without a database.

The skill gap part is replaced with monkeypatch (it has its own tests); the proximity
queries are answered by FakeDriver.
"""

from typing import Any

import pytest

from app.models.occupation import OccupationBase
from app.models.skill import (
    CoverageStats,
    ProximitySource,
    SkillBase,
    SkillGapResponse,
    SkillsByRelation,
)
from app.services import gap_service, path_service
from app.services.path_service import best_per_missing, make_item, rank
from tests.fakes import FakeDriver

ESCO_Q = "RELATED_TO*1..2"  # only in ESCO_PROXIMITY_QUERY
COOC_Q = "minJaccard"  # only in COOCCURRENCE_PROXIMITY_QUERY


def skill(uri: str) -> SkillBase:
    return SkillBase(uri=uri, preferred_label=uri.upper())


def esco_row(missing: str, current: str, hops: int) -> dict[str, Any]:
    return {
        "missingUri": missing,
        "currentUri": current,
        "currentLabel": current.upper(),
        "hops": hops,
    }


def cooc_row(missing: str, current: str, jaccard: float, shared: int = 3) -> dict[str, Any]:
    return {
        "missingUri": missing,
        "currentUri": current,
        "currentLabel": current.upper(),
        "jaccard": jaccard,
        "shared": shared,
    }


@pytest.fixture
def gap(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skill gap with missing essential e1, e2, e3 and optional o1, o2."""

    def fake_gap(driver: Any, occupation_uri: str, current: list[str]) -> SkillGapResponse:
        return SkillGapResponse(
            occupation=OccupationBase(uri=occupation_uri, preferred_label="occ"),
            covered_skills=SkillsByRelation(essential=[], optional=[]),
            missing_skills=SkillsByRelation(
                essential=[skill("e1"), skill("e2"), skill("e3")],
                optional=[skill("o1"), skill("o2")],
            ),
            coverage=CoverageStats(
                essential_total=3,
                essential_covered=0,
                essential_percentage=0.0,
                optional_total=2,
                optional_covered=0,
                optional_percentage=0.0,
            ),
        )

    monkeypatch.setattr(gap_service, "compute_skill_gap", fake_gap)


# --- best_per_missing ------------------------------------------------------------------
def test_best_per_missing_keeps_the_smallest_key_per_missing_skill() -> None:
    rows = [esco_row("m", "b", 2), esco_row("m", "a", 1), esco_row("n", "c", 2)]
    best = best_per_missing(rows, key=lambda r: (r["hops"], r["currentLabel"]))
    assert best["m"]["currentUri"] == "a"
    assert best["n"]["currentUri"] == "c"


# --- make_item ---------------------------------------------------------------------------
def test_make_item_prefers_esco_over_cooccurrence() -> None:
    item = make_item(skill("m"), "essential", esco_row("m", "a", 1), cooc_row("m", "b", 0.9))
    assert item.proximity.source is ProximitySource.ESCO
    assert item.closest_current_skill.uri == "a"
    assert item.reason == "1 hop from 'A' via ESCO relation"


def test_make_item_cooccurrence_reason_and_scores() -> None:
    item = make_item(skill("m"), "optional", None, cooc_row("m", "b", 0.34567, 5))
    assert (item.proximity.jaccard, item.proximity.shared_occupations) == (0.346, 5)
    assert "Jaccard 0.346, 5 shared occupations" in item.reason


def test_make_item_none_has_no_closest_skill() -> None:
    item = make_item(skill("m"), "optional", None, None)
    assert item.proximity.source is ProximitySource.NONE
    assert item.closest_current_skill is None


# --- rank (the documented priority) ---------------------------------------------------------
def test_rank_order_essential_then_tier_then_score_then_label() -> None:
    items = [
        make_item(skill("o_esco"), "optional", esco_row("o_esco", "a", 1), None),
        make_item(skill("e_none"), "essential", None, None),
        make_item(skill("e_cooc_low"), "essential", None, cooc_row("x", "a", 0.3)),
        make_item(skill("e_cooc_high"), "essential", None, cooc_row("x", "a", 0.8)),
        make_item(skill("e_esco_2"), "essential", esco_row("x", "a", 2), None),
        make_item(skill("e_esco_1"), "essential", esco_row("x", "a", 1), None),
    ]
    ranked = rank(items)
    assert [i.skill.uri for i in ranked] == [
        "e_esco_1",
        "e_esco_2",
        "e_cooc_high",
        "e_cooc_low",
        "e_none",
        "o_esco",  # an optional ESCO skill still comes after every essential skill
    ]
    assert [i.rank for i in ranked] == [1, 2, 3, 4, 5, 6]


def test_rank_is_alphabetical_within_equal_scores() -> None:
    items = [make_item(skill(u), "essential", None, None) for u in ("c", "a", "b")]
    assert [i.skill.uri for i in rank(items)] == ["a", "b", "c"]


# --- compute_learning_path (orchestration) ---------------------------------------------------
def test_learning_path_uses_both_tiers_and_only_asks_tier_2_for_the_rest(gap: None) -> None:
    driver = FakeDriver(
        {
            ESCO_Q: [esco_row("e2", "cur", 1), esco_row("e2", "cur2", 2)],
            COOC_Q: [cooc_row("e1", "cur", 0.5), cooc_row("o1", "cur", 0.4)],
        }
    )
    result = path_service.compute_learning_path(driver, "u:occ", ["cur", "cur2"])
    assert [i.skill.uri for i in result.learning_path] == ["e2", "e1", "e3", "o1", "o2"]
    assert result.learning_path[0].proximity.hops == 1  # closest of the two ESCO paths
    assert result.count == 5
    cooc_params = next(p for q, p in driver.calls if COOC_Q in q)
    assert "e2" not in cooc_params["missingUris"]  # already placed by tier 1
    assert (cooc_params["minShared"], cooc_params["minJaccard"]) == (2, 0.2)


def test_learning_path_without_current_skills_runs_no_proximity_query(gap: None) -> None:
    driver = FakeDriver({})
    result = path_service.compute_learning_path(driver, "u:occ", [])
    assert driver.calls == []
    assert {i.proximity.source for i in result.learning_path} == {ProximitySource.NONE}
    assert result.learning_path[0].reason == path_service.NO_CURRENT_SKILLS


def test_learning_path_skips_tier_2_when_tier_1_places_everything(gap: None) -> None:
    rows = [esco_row(m, "cur", 1) for m in ("e1", "e2", "e3", "o1", "o2")]
    driver = FakeDriver({ESCO_Q: rows})
    path_service.compute_learning_path(driver, "u:occ", ["cur"])
    assert not any(COOC_Q in q for q, _ in driver.calls)
