"""
Unit tests for app/services/occupation_service.py, without a database (FakeDriver).
"""

from app.services import occupation_service
from tests.fakes import FakeDriver

ROW = {"uri": "u:o", "preferredLabel": "software developer", "iscoGroup": "2512"}


def test_search_sends_an_escaped_prefix_query_and_maps_rows() -> None:
    driver = FakeDriver({"occupation_label_fulltext": [ROW]})
    results = occupation_service.search_occupations(driver, "Soft dev", 5)
    assert [(r.preferred_label, r.isco_group) for r in results] == [("software developer", "2512")]
    _, params = driver.calls[0]
    assert params == {"search": "(soft OR soft*) AND (dev OR dev*)", "limit": 5}


def test_search_with_only_spaces_runs_no_query() -> None:
    driver = FakeDriver({})
    assert occupation_service.search_occupations(driver, "   ", 5) == []
    assert driver.calls == []


def test_get_occupation_by_uri_found_and_not_found() -> None:
    found = occupation_service.get_occupation_by_uri(
        FakeDriver({"MATCH (o:Occupation": [ROW]}), "u:o"
    )
    assert found is not None
    assert found.isco_group == "2512"
    assert occupation_service.get_occupation_by_uri(FakeDriver({}), "u:none") is None


def test_get_occupation_skills_passes_the_uri() -> None:
    rows = [{"uri": "u:s", "preferredLabel": "s", "relationType": "essential"}]
    driver = FakeDriver({"REQUIRES_SKILL": rows})
    assert occupation_service.get_occupation_skills(driver, "u:o") == rows
    assert driver.calls[0][1] == {"uri": "u:o"}
