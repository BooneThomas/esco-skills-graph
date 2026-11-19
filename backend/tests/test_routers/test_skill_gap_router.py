"""
API tests for POST /api/v1/skill-gap and GET /api/v1/occupations/search.
The services are replaced with monkeypatch: only the HTTP layer is tested.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.occupation import OccupationBase, OccupationSummary
from app.models.skill import CoverageStats, SkillBase, SkillGapResponse, SkillsByRelation
from app.services import gap_service, occupation_service
from app.services.errors import NotFoundError

OCC = "http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1"


def fake_gap(driver: Any, occupation_uri: str, current: list[str]) -> SkillGapResponse:
    if occupation_uri != OCC:
        raise NotFoundError(f"Occupation with URI '{occupation_uri}' not found")
    skill = SkillBase(uri="http://data.europa.eu/esco/skill/a", preferred_label="A")
    return SkillGapResponse(
        occupation=OccupationBase(uri=OCC, preferred_label="software developer"),
        covered_skills=SkillsByRelation(essential=[skill], optional=[]),
        missing_skills=SkillsByRelation(essential=[], optional=[]),
        coverage=CoverageStats(
            essential_total=1,
            essential_covered=1,
            essential_percentage=100.0,
            optional_total=0,
            optional_covered=0,
            optional_percentage=None,
        ),
    )


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    recorded: list[tuple] = []

    def gap(driver: Any, occupation_uri: str, current: list[str]) -> SkillGapResponse:
        recorded.append((occupation_uri, current))
        return fake_gap(driver, occupation_uri, current)

    def search(driver: Any, text: str, limit: int) -> list[OccupationSummary]:
        recorded.append((text, limit))
        return [OccupationSummary(uri=OCC, preferred_label="software developer", isco_group="2512")]

    monkeypatch.setattr(gap_service, "compute_skill_gap", gap)
    monkeypatch.setattr(occupation_service, "search_occupations", search)
    return recorded


# --- skill gap -------------------------------------------------------------------------
def test_skill_gap_accepts_camelcase_body_and_returns_camelcase(
    client: TestClient, calls: list
) -> None:
    body = {"occupationUri": OCC, "currentSkillUris": ["http://data.europa.eu/esco/skill/a"]}
    response = client.post("/api/v1/skill-gap", json=body)
    assert response.status_code == 200
    assert calls == [(OCC, ["http://data.europa.eu/esco/skill/a"])]
    data = response.json()
    assert data["occupation"] == {"uri": OCC, "preferredLabel": "software developer"}
    assert data["coveredSkills"]["essential"] == [
        {"uri": "http://data.europa.eu/esco/skill/a", "preferredLabel": "A"}
    ]
    assert data["coverage"]["optionalPercentage"] is None
    assert data["coverage"]["essentialPercentage"] == 100.0


def test_skill_gap_current_skills_default_to_empty_list(client: TestClient, calls: list) -> None:
    assert client.post("/api/v1/skill-gap", json={"occupationUri": OCC}).status_code == 200
    assert calls == [(OCC, [])]


def test_skill_gap_unknown_occupation_is_404(client: TestClient, calls: list) -> None:
    response = client.post(
        "/api/v1/skill-gap", json={"occupationUri": "http://data.europa.eu/esco/occupation/unknown"}
    )
    assert response.status_code == 404
    assert response.json() == {
        "detail": "Occupation with URI 'http://data.europa.eu/esco/occupation/unknown' not found",
        "status_code": 404,
    }


@pytest.mark.parametrize(
    "body",
    [
        {},  # occupationUri missing
        {"occupationUri": ""},  # empty
        {"occupationUri": OCC, "currentSkillUris": "u:a"},  # not a list
        {"occupationUri": OCC, "currentSkillUris": ["u"] * 501},  # too many
    ],
)
def test_skill_gap_rejects_invalid_body(client: TestClient, calls: list, body: dict) -> None:
    assert client.post("/api/v1/skill-gap", json=body).status_code == 422
    assert calls == []


def test_skill_gap_get_is_not_allowed(client: TestClient, calls: list) -> None:
    assert client.get("/api/v1/skill-gap").status_code == 405


# --- occupation search -------------------------------------------------------------------
def test_occupation_search_returns_isco_group(client: TestClient, calls: list) -> None:
    response = client.get("/api/v1/occupations/search", params={"q": "software"})
    assert response.status_code == 200
    assert response.json()["results"][0]["iscoGroup"] == "2512"
    assert calls == [("software", 20)]


def test_occupation_search_rejects_short_query(client: TestClient, calls: list) -> None:
    assert client.get("/api/v1/occupations/search", params={"q": "s"}).status_code == 422
