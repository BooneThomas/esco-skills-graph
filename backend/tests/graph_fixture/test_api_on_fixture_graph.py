"""
End-to-end tests: HTTP request -> router -> service -> real Cypher on a real Neo4j ->
JSON response, on the hand-made graph of conftest.py. Every expected value below is
computed by hand from the graph described there.
"""

from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from tests.graph_fixture.conftest import OCC, SKILL

pytestmark = pytest.mark.fixture_db

A, B, C, D, G = (SKILL + k for k in "abcdg")
O1, O4 = OCC + "1", OCC + "4"


def path(uri: str) -> str:
    return quote(uri, safe="")


def labels(items: list[dict], key: str = "preferredLabel") -> list[str]:
    return [i[key] for i in items]


# --- search ----------------------------------------------------------------------------
def test_skill_search_by_prefix(api: TestClient) -> None:
    results = api.get("/api/v1/skills/search", params={"q": "alp"}).json()["results"]
    assert labels(results) == ["alpha skill"]


def test_occupation_search_by_two_prefixes(api: TestClient) -> None:
    results = api.get("/api/v1/occupations/search", params={"q": "occupation fo"}).json()["results"]
    assert labels(results) == ["occupation four"]


# --- related skills -------------------------------------------------------------------------
def test_esco_related_ignores_direction_and_counts_hops(api: TestClient) -> None:
    # A->B and D->A are 1 hop (D->A is followed backwards); C is reached via B (2 hops).
    body = api.get(
        f"/api/v1/skills/{path(A)}/related", params={"source": "esco", "depth": 2}
    ).json()
    got = [(r["preferredLabel"], r["distance"]) for r in body["relatedSkills"]]
    assert got == [("beta skill", 1), ("delta skill", 1), ("gamma knowledge", 2)]


def test_cooccurrence_scores_match_hand_calculation(api: TestClient) -> None:
    body = api.get(f"/api/v1/skills/{path(A)}/related", params={"source": "cooccurrence"}).json()
    got = [
        (r["preferredLabel"], r["sharedOccupations"], r["jaccard"]) for r in body["relatedSkills"]
    ]
    # G: 3/(3+4-3)=0.75; B and C: 2/(3+2-2)=0.667 (tie -> label order)
    assert got == [
        ("generic skill", 3, 0.75),
        ("beta skill", 2, 0.667),
        ("gamma knowledge", 2, 0.667),
    ]


def test_cooccurrence_requires_two_shared_occupations(api: TestClient) -> None:
    # D shares only occupation four with E and G: 1 < 2, so nothing qualifies.
    body = api.get(f"/api/v1/skills/{path(D)}/related", params={"source": "cooccurrence"}).json()
    assert body["relatedSkills"] == []


def test_both_puts_esco_first_and_marks_overlap(api: TestClient) -> None:
    body = api.get(
        f"/api/v1/skills/{path(A)}/related", params={"source": "both", "depth": 1}
    ).json()
    got = [(r["preferredLabel"], r["source"]) for r in body["relatedSkills"]]
    assert got == [
        ("beta skill", "both"),  # ESCO 1 hop AND co-occurring
        ("delta skill", "esco"),
        ("generic skill", "cooccurrence"),
        ("gamma knowledge", "cooccurrence"),
    ]


def test_related_unknown_but_well_formed_skill_is_404(api: TestClient) -> None:
    response = api.get(f"/api/v1/skills/{path(SKILL + 'zzz')}/related")
    assert response.status_code == 404
    assert response.json()["status_code"] == 404


# --- skill gap ---------------------------------------------------------------------------------
def test_skill_gap_coverage(api: TestClient) -> None:
    body = api.post("/api/v1/skill-gap", json={"occupationUri": O1, "currentSkillUris": [A]}).json()
    assert body["coverage"] == {
        "essentialTotal": 2,  # A, B
        "essentialCovered": 1,  # A
        "essentialPercentage": 50.0,
        "optionalTotal": 2,  # C, G
        "optionalCovered": 0,
        "optionalPercentage": 0.0,
    }
    assert labels(body["missingSkills"]["essential"]) == ["beta skill"]


def test_skill_gap_occupation_without_optional_skills_gives_null(api: TestClient) -> None:
    body = api.post("/api/v1/skill-gap", json={"occupationUri": O4}).json()
    assert body["coverage"]["optionalTotal"] == 0
    assert body["coverage"]["optionalPercentage"] is None


# --- learning path ------------------------------------------------------------------------------
def test_learning_path_order_and_reasons(api: TestClient) -> None:
    # Missing for O1 when you know A: B (essential), C and G (optional).
    #   B: 1 ESCO hop from A          -> tier esco, hops 1
    #   C: C-B-A = 2 ESCO hops         -> tier esco, hops 2
    #   G: no ESCO path; Jaccard with A 0.75 (3 shared) -> tier cooccurrence
    # Order: essential first (B), then optional by tier (C before G).
    body = api.post(
        "/api/v1/learning-path", json={"occupationUri": O1, "currentSkillUris": [A]}
    ).json()
    got = [
        (
            i["rank"],
            i["skill"]["preferredLabel"],
            i["proximity"]["source"],
            i["proximity"]["hops"],
            i["proximity"]["jaccard"],
        )
        for i in body["learningPath"]
    ]
    assert got == [
        (1, "beta skill", "esco", 1, None),
        (2, "gamma knowledge", "esco", 2, None),
        (3, "generic skill", "cooccurrence", None, 0.75),
    ]
    assert body["learningPath"][2]["reason"] == (
        "often required together with 'alpha skill' (Jaccard 0.75, 3 shared occupations)"
    )


# --- neighbourhood ---------------------------------------------------------------------------------
def test_neighbourhood_nodes_and_edges(api: TestClient) -> None:
    body = api.get(
        f"/api/v1/skills/{path(A)}/neighbourhood", params={"depth": 1, "limit": 10}
    ).json()
    assert [(n["label"], n["type"], n["isCenter"]) for n in body["nodes"]] == [
        ("alpha skill", "Skill", True),
        ("beta skill", "Skill", False),
        ("delta skill", "Skill", False),
        ("occupation one", "Occupation", False),  # essential first, then by label
        ("occupation two", "Occupation", False),
        ("occupation three", "Occupation", False),  # optional
    ]
    edges = {(e["source"][-6:], e["target"][-6:], e["type"]) for e in body["edges"]}
    assert edges == {
        ("test-a", "test-b", "RELATED_TO"),  # stored direction kept
        ("test-d", "test-a", "RELATED_TO"),
        ("test-1", "test-a", "REQUIRES_SKILL"),
        ("test-2", "test-a", "REQUIRES_SKILL"),
        ("test-3", "test-a", "REQUIRES_SKILL"),
    }


def test_neighbourhood_respects_node_limit(api: TestClient) -> None:
    body = api.get(f"/api/v1/skills/{path(A)}/neighbourhood", params={"limit": 2}).json()
    assert [n["label"] for n in body["nodes"]] == ["alpha skill", "beta skill"]
    assert [(e["type"], e["source"][-6:], e["target"][-6:]) for e in body["edges"]] == [
        ("RELATED_TO", "test-a", "test-b")
    ]
