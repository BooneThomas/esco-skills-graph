"""
API tests for POST /api/v1/learning-path (service replaced with monkeypatch).
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.occupation import OccupationBase
from app.models.skill import (
    LearningPathItem,
    LearningPathResponse,
    Proximity,
    ProximitySource,
    SkillBase,
)
from app.services import path_service
from app.services.errors import NotFoundError

OCC = "http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1"


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    recorded: list[tuple] = []

    def fake(driver: Any, occupation_uri: str, current: list[str]) -> LearningPathResponse:
        recorded.append((occupation_uri, current))
        if occupation_uri != OCC:
            raise NotFoundError(f"Occupation with URI '{occupation_uri}' not found")
        item = LearningPathItem(
            rank=1,
            skill=SkillBase(uri="u:m", preferred_label="M"),
            relation_type="essential",
            proximity=Proximity(
                source=ProximitySource.COOCCURRENCE, jaccard=0.5, shared_occupations=4
            ),
            closest_current_skill=SkillBase(
                uri="http://data.europa.eu/esco/skill/c", preferred_label="C"
            ),
            reason="often required together with 'C' (Jaccard 0.5, 4 shared occupations)",
        )
        return LearningPathResponse(
            occupation=OccupationBase(uri=OCC, preferred_label="software developer"),
            learning_path=[item],
            count=1,
        )

    monkeypatch.setattr(path_service, "compute_learning_path", fake)
    return recorded


def test_learning_path_returns_camelcase_items(client: TestClient, calls: list) -> None:
    response = client.post(
        "/api/v1/learning-path",
        json={"occupationUri": OCC, "currentSkillUris": ["http://data.europa.eu/esco/skill/c"]},
    )
    assert response.status_code == 200
    assert calls == [(OCC, ["http://data.europa.eu/esco/skill/c"])]
    item = response.json()["learningPath"][0]
    assert item["relationType"] == "essential"
    assert item["proximity"] == {
        "source": "cooccurrence",
        "hops": None,
        "jaccard": 0.5,
        "sharedOccupations": 4,
    }
    assert item["closestCurrentSkill"] == {
        "uri": "http://data.europa.eu/esco/skill/c",
        "preferredLabel": "C",
    }


def test_learning_path_unknown_occupation_is_404(client: TestClient, calls: list) -> None:
    response = client.post(
        "/api/v1/learning-path",
        json={"occupationUri": "http://data.europa.eu/esco/occupation/unknown"},
    )
    assert response.status_code == 404
    assert response.json()["status_code"] == 404


def test_learning_path_rejects_invalid_body(client: TestClient, calls: list) -> None:
    assert client.post("/api/v1/learning-path", json={}).status_code == 422
    assert calls == []
