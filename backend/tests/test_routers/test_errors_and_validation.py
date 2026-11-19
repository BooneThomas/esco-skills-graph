"""
Error format and input-validation edge cases for all endpoints (Phase 7).

Every error must have the same shape: {"detail": str, "status_code": int}, and 422
also lists the invalid fields. Services are replaced, so no database is needed.
"""

import logging
from typing import Any
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable

from app.database import get_driver
from app.main import app
from app.services import gap_service, skill_service
from app.services.errors import NotFoundError

SKILL = "http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"
OCC = "http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1"


def related_url(uri: str, what: str = "related") -> str:
    return f"/api/v1/skills/{quote(uri, safe='')}/{what}"


def assert_error(response: Any, status: int) -> dict:
    assert response.status_code == status
    body = response.json()
    assert body["status_code"] == status
    assert isinstance(body["detail"], str) and body["detail"]
    return body


@pytest.fixture
def no_service_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Fail loudly if validation lets a bad request through to a service."""
    called: list[str] = []
    for name in ("search_skills", "get_related_skills", "get_neighbourhood"):
        monkeypatch.setattr(skill_service, name, lambda *a, n=name, **k: called.append(n))
    monkeypatch.setattr(gap_service, "compute_skill_gap", lambda *a, **k: called.append("gap"))
    return called


# --- 422: invalid input, same format, nothing reaches the service -----------------------
@pytest.mark.parametrize(
    ("url", "params", "field"),
    [
        (related_url("http://example.com/skill/1"), {}, "path.skill_uri"),  # wrong prefix
        (
            related_url("http://data.europa.eu/esco/occupation/x"),
            {},
            "path.skill_uri",
        ),  # wrong type
        (
            related_url("http://data.europa.eu/esco/skill/" + "x" * 300),
            {},
            "path.skill_uri",
        ),  # too long
        (related_url("http://data.europa.eu/esco/skill/a b"), {}, "path.skill_uri"),  # whitespace
        (related_url(SKILL), {"depth": 0}, "query.depth"),
        (related_url(SKILL), {"depth": -1}, "query.depth"),
        (related_url(SKILL), {"limit": 0}, "query.limit"),
        (related_url(SKILL), {"depth": "two"}, "query.depth"),
        (related_url(SKILL, "neighbourhood"), {"depth": 3}, "query.depth"),
        (related_url(SKILL, "neighbourhood"), {"limit": 101}, "query.limit"),
        ("/api/v1/skills/search", {"q": " "}, "query.q"),
        ("/api/v1/skills/search", {"q": "x" * 101}, "query.q"),
    ],
)
def test_invalid_get_requests_give_422(
    client: TestClient, no_service_calls: list, url: str, params: dict, field: str
) -> None:
    body = assert_error(client.get(url, params=params), 422)
    assert field in [e["field"] for e in body["errors"]]
    assert body["detail"].startswith("Invalid request:")
    assert no_service_calls == []


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"occupationUri": ""}, "body.occupationUri"),
        ({"occupationUri": "software developer"}, "body.occupationUri"),
        ({"occupationUri": SKILL}, "body.occupationUri"),  # a skill URI is not an occupation
        ({"occupationUri": OCC, "currentSkillUris": [OCC]}, "body.currentSkillUris.0"),
        ({"occupationUri": OCC, "currentSkillUris": [SKILL, ""]}, "body.currentSkillUris.1"),
        ({"occupationUri": OCC, "currentSkillUris": [SKILL] * 501}, "body.currentSkillUris"),
        ({"occupationUri": OCC, "currentSkillUris": None}, "body.currentSkillUris"),
    ],
)
@pytest.mark.parametrize("endpoint", ["/api/v1/skill-gap", "/api/v1/learning-path"])
def test_invalid_bodies_give_422(
    client: TestClient, no_service_calls: list, endpoint: str, body: dict, field: str
) -> None:
    result = assert_error(client.post(endpoint, json=body), 422)
    assert field in [e["field"] for e in result["errors"]]
    assert no_service_calls == []


def test_body_that_is_not_json_gives_422(client: TestClient, no_service_calls: list) -> None:
    response = client.post(
        "/api/v1/skill-gap", content="not json", headers={"Content-Type": "application/json"}
    )
    assert_error(response, 422)


def test_500_skill_lists_up_to_the_limit_are_accepted(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    received: list[int] = []

    def fake(driver: Any, occupation: str, current: list[str]) -> None:
        received.append(len(current))
        raise NotFoundError("stop here: only the validation is tested")

    monkeypatch.setattr(gap_service, "compute_skill_gap", fake)
    body = {"occupationUri": OCC, "currentSkillUris": [SKILL] * 500}
    assert client.post("/api/v1/skill-gap", json=body).status_code == 404  # passed validation
    assert received == [500]


# --- 404 / 405 -------------------------------------------------------------------------------
def test_unknown_route_has_standard_404(client: TestClient) -> None:
    assert assert_error(client.get("/api/v1/nothing"), 404)["detail"] == "Not Found"


def test_wrong_method_has_standard_405(client: TestClient) -> None:
    assert_error(client.get("/api/v1/learning-path"), 405)


# --- 503 / 500: database down and unexpected errors ---------------------------------------------
def test_database_unavailable_gives_503(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(*args: Any, **kwargs: Any) -> None:
        raise ServiceUnavailable("connection refused")

    monkeypatch.setattr(skill_service, "search_skills", down)
    body = assert_error(client.get("/api/v1/skills/search", params={"q": "python"}), 503)
    assert body["detail"] == "Database unavailable, please try again later"


def test_unexpected_error_gives_500_without_internals(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(skill_service, "search_skills", boom)
    app.dependency_overrides[get_driver] = lambda: object()
    try:
        # raise_server_exceptions=False: behave like a real server (return the 500)
        client = TestClient(app, raise_server_exceptions=False)
        with caplog.at_level(logging.ERROR, logger="app"):
            body = assert_error(client.get("/api/v1/skills/search", params={"q": "python"}), 500)
    finally:
        app.dependency_overrides.clear()
    assert body["detail"] == "Internal server error"
    assert "secret" not in str(body)
    assert "unhandled error" in caplog.text  # but it IS logged, with the traceback


# --- logging ------------------------------------------------------------------------------------
def test_every_request_is_logged_with_status_and_duration(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="app"):
        client.get("/api/v1/health")
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("request "))
    assert "method=GET path=/api/v1/health status=200 duration_ms=" in line
