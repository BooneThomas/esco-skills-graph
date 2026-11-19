"""
Unit tests for app/services/gap_service.py (skill gap), without a database.
"""

from typing import Any

import pytest

from app.services import gap_service
from app.services.errors import NotFoundError
from app.services.gap_service import partition_skills, percentage
from tests.fakes import FakeDriver

OCC = "u:occ"
GET_OCCUPATION = "RETURN o.uri AS uri"  # only in GET_OCCUPATION_QUERY
OCC_SKILLS = "r.relationType AS relationType"  # only in OCCUPATION_SKILLS_QUERY
EXISTING = "UNWIND $uris"  # only in EXISTING_SKILLS_QUERY


def req(uri: str, relation_type: str) -> dict[str, Any]:
    return {"uri": uri, "preferredLabel": uri.upper(), "relationType": relation_type}


REQUIRED = [
    req("a", "essential"),
    req("b", "essential"),
    req("c", "optional"),
    req("d", "optional"),
]


def labels(skills: list) -> list[str]:
    return [s.uri for s in skills]


# --- percentage ----------------------------------------------------------------------
@pytest.mark.parametrize(
    ("covered", "total", "expected"),
    [(0, 4, 0.0), (1, 3, 33.3), (2, 3, 66.7), (4, 4, 100.0), (0, 0, None)],
)
def test_percentage(covered: int, total: int, expected: float | None) -> None:
    assert percentage(covered, total) == expected


# --- partition_skills (the set logic) ---------------------------------------------------
def test_partition_splits_covered_and_missing_per_relation_type() -> None:
    covered, missing, coverage = partition_skills(REQUIRED, {"a", "d"})
    assert (labels(covered.essential), labels(covered.optional)) == (["a"], ["d"])
    assert (labels(missing.essential), labels(missing.optional)) == (["b"], ["c"])
    assert coverage.essential_total == 2 and coverage.essential_covered == 1
    assert coverage.essential_percentage == 50.0
    assert coverage.optional_percentage == 50.0


def test_partition_with_no_current_skills_everything_is_missing() -> None:
    covered, missing, coverage = partition_skills(REQUIRED, set())
    assert covered.essential == [] and covered.optional == []
    assert labels(missing.essential) == ["a", "b"]
    assert (coverage.essential_percentage, coverage.optional_percentage) == (0.0, 0.0)


def test_partition_with_all_skills_nothing_is_missing() -> None:
    _, missing, coverage = partition_skills(REQUIRED, {"a", "b", "c", "d"})
    assert missing.essential == [] and missing.optional == []
    assert (coverage.essential_percentage, coverage.optional_percentage) == (100.0, 100.0)


def test_partition_ignores_current_skills_the_occupation_does_not_require() -> None:
    covered, _, coverage = partition_skills(REQUIRED, {"a", "zzz"})
    assert labels(covered.essential) == ["a"]
    assert coverage.essential_covered + coverage.optional_covered == 1


def test_partition_occupation_without_optional_skills_gives_null_percentage() -> None:
    _, _, coverage = partition_skills([req("a", "essential")], {"a"})
    assert (coverage.optional_total, coverage.optional_percentage) == (0, None)


# --- compute_skill_gap (orchestration) -----------------------------------------------------
def driver_with(existing: set[str]) -> FakeDriver:
    return FakeDriver(
        {
            GET_OCCUPATION: [{"uri": OCC, "preferredLabel": "occ", "iscoGroup": "2512"}],
            EXISTING: lambda params: [{"uri": u} for u in params["uris"] if u in existing],
            OCC_SKILLS: REQUIRED,
        }
    )


def test_compute_skill_gap_happy_path() -> None:
    result = gap_service.compute_skill_gap(driver_with({"a", "c"}), OCC, ["a", "c"])
    assert result.occupation.preferred_label == "occ"
    assert labels(result.covered_skills.essential) == ["a"]
    assert labels(result.missing_skills.optional) == ["d"]


def test_duplicate_current_skills_are_counted_once() -> None:
    driver = driver_with({"a"})
    result = gap_service.compute_skill_gap(driver, OCC, ["a", "a", "a"])
    assert result.coverage.essential_covered == 1
    existing_params = next(p for q, p in driver.calls if EXISTING in q)
    assert existing_params["uris"] == ["a"]


def test_empty_current_skills_needs_no_existence_query() -> None:
    driver = driver_with(set())
    gap_service.compute_skill_gap(driver, OCC, [])
    assert not any(EXISTING in q for q, _ in driver.calls)


def test_unknown_occupation_raises_not_found() -> None:
    with pytest.raises(NotFoundError, match="Occupation"):
        gap_service.compute_skill_gap(FakeDriver({}), "u:nope", [])


def test_unknown_skill_uris_raise_not_found_and_list_them() -> None:
    with pytest.raises(NotFoundError, match="u:x, u:y"):
        gap_service.compute_skill_gap(driver_with({"a"}), OCC, ["a", "u:x", "u:y"])
