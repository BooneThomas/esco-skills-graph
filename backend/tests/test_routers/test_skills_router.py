"""
API tests for /api/v1/skills: status codes, validation, response schema.

The service functions are replaced with monkeypatch, so these tests check only the
HTTP layer (routing, Query validation, camelCase JSON, 404 format).
"""

from typing import Any
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from app.models.skill import RelatedSkill, RelatedSource, SkillBase, SkillSummary
from app.services import skill_service

URI = "http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"
RELATED_URL = f"/api/v1/skills/{quote(URI, safe='')}/related"


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Replace the service with fakes and record the arguments they receive."""
    recorded: list[dict[str, Any]] = []

    def fake_search(driver: Any, text: str, limit: int) -> list[SkillSummary]:
        recorded.append({"text": text, "limit": limit})
        return [SkillSummary(uri=URI, preferred_label="Python", skill_type="knowledge")]

    def fake_related(driver: Any, uri: str, source: RelatedSource, depth: int, limit: int):
        recorded.append({"uri": uri, "source": source, "depth": depth, "limit": limit})
        if uri != URI:
            return None
        related = [
            RelatedSkill(uri="u:a", preferred_label="A", source=RelatedSource.ESCO, distance=1),
            RelatedSkill(
                uri="u:b",
                preferred_label="B",
                source=RelatedSource.COOCCURRENCE,
                jaccard=0.5,
                shared_occupations=4,
            ),
        ]
        return SkillBase(uri=URI, preferred_label="Python"), related

    monkeypatch.setattr(skill_service, "search_skills", fake_search)
    monkeypatch.setattr(skill_service, "get_related_skills", fake_related)
    return recorded


# --- search ------------------------------------------------------------------------
def test_search_returns_camelcase_results(client: TestClient, calls: list) -> None:
    response = client.get("/api/v1/skills/search", params={"q": "python"})
    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "python"
    assert body["count"] == 1
    assert body["results"][0] == {
        "uri": URI,
        "preferredLabel": "Python",
        "skillType": "knowledge",
        "reuseLevel": None,
    }
    assert calls == [{"text": "python", "limit": 20}]


@pytest.mark.parametrize(
    "params", [{"q": "p"}, {}, {"q": "python", "limit": 0}, {"q": "py", "limit": 101}]
)
def test_search_rejects_invalid_input(client: TestClient, calls: list, params: dict) -> None:
    assert client.get("/api/v1/skills/search", params=params).status_code == 422
    assert calls == []


# --- related -------------------------------------------------------------------------
def test_related_uses_defaults_and_decodes_the_uri(client: TestClient, calls: list) -> None:
    response = client.get(RELATED_URL)
    assert response.status_code == 200
    assert calls == [{"uri": URI, "source": RelatedSource.BOTH, "depth": 2, "limit": 50}]
    body = response.json()
    assert body["startSkill"] == {"uri": URI, "preferredLabel": "Python"}
    assert (body["source"], body["depth"], body["count"]) == ("both", 2, 2)
    assert body["relatedSkills"][1] == {
        "uri": "u:b",
        "preferredLabel": "B",
        "source": "cooccurrence",
        "distance": None,
        "jaccard": 0.5,
        "sharedOccupations": 4,
    }


@pytest.mark.parametrize("source", ["esco", "cooccurrence", "both"])
def test_related_accepts_every_source(client: TestClient, calls: list, source: str) -> None:
    response = client.get(RELATED_URL, params={"source": source, "depth": 4, "limit": 200})
    assert response.status_code == 200
    assert calls[0]["source"] == RelatedSource(source)


@pytest.mark.parametrize(
    "params",
    [{"depth": 0}, {"depth": 5}, {"limit": 0}, {"limit": 201}, {"source": "graph"}],
)
def test_related_rejects_invalid_params(client: TestClient, calls: list, params: dict) -> None:
    assert client.get(RELATED_URL, params=params).status_code == 422
    assert calls == []


def test_related_unknown_skill_gives_404_in_standard_format(
    client: TestClient, calls: list
) -> None:
    response = client.get(
        f"/api/v1/skills/{quote('http://data.europa.eu/esco/skill/unknown', safe='')}/related"
    )
    assert response.status_code == 404
    assert response.json() == {
        "detail": "Skill with URI 'http://data.europa.eu/esco/skill/unknown' not found",
        "status_code": 404,
    }


# --- neighbourhood --------------------------------------------------------------------------
def test_neighbourhood_defaults_and_camelcase(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.models.skill import GraphEdge, GraphNode, NeighbourhoodResponse

    seen: list[tuple] = []

    def fake(driver: Any, uri: str, depth: int, limit: int) -> NeighbourhoodResponse:
        seen.append((uri, depth, limit))
        return NeighbourhoodResponse(
            nodes=[GraphNode(id=uri, label="Python", type="Skill", is_center=True)],
            edges=[
                GraphEdge(source="o", target=uri, type="REQUIRES_SKILL", relation_type="optional")
            ],
        )

    monkeypatch.setattr(skill_service, "get_neighbourhood", fake)
    body = client.get(f"/api/v1/skills/{quote(URI, safe='')}/neighbourhood").json()
    assert seen == [(URI, 1, 50)]
    assert body["nodes"][0]["isCenter"] is True
    assert body["edges"][0]["relationType"] == "optional"


def test_neighbourhood_unknown_skill_is_404(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(skill_service, "get_neighbourhood", lambda *a: None)
    response = client.get(f"/api/v1/skills/{quote(URI, safe='')}/neighbourhood")
    assert response.status_code == 404
