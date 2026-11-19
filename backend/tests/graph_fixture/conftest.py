"""
A tiny, hand-made graph for end-to-end API tests against a REAL Neo4j (ADR-010).

Why a fixture graph instead of the ESCO data?
  - CI has no ESCO data (the CSVs are not in git), but can run a Neo4j container.
  - With 7 skills and 4 occupations every expected value can be computed by hand,
    so the tests check the algorithms, not just "something came back".

The graph (all URIs have the real ESCO prefix, so input validation accepts them):

  Occupations and their skills (e = essential, o = optional):
    O1 "occupation one":   A(e) B(e) C(o) G(o)
    O2 "occupation two":   A(e) B(o) G(e)
    O3 "occupation three": A(o) C(e) G(o)
    O4 "occupation four":  D(e) E(e) G(e)       <- no optional skills

  Occupations per skill: A=3 B=2 C=2 D=1 E=1 F=0 G=4

  RELATED_TO (directed, as in ESCO):  A->B (e), B->C (o), D->A (o), E->F (o)

  Hand-computed co-occurrence for A (shared >= 2, Jaccard >= 0.2):
    G: shared 3 (O1,O2,O3), Jaccard 3/(3+4-3) = 0.75
    B: shared 2 (O1,O2),    Jaccard 2/(3+2-2) = 0.667
    C: shared 2 (O1,O3),    Jaccard 2/(3+2-2) = 0.667
    D, E: share no occupation with A -> not related
  D has no co-occurring skill: it shares only O4 (1 occupation < 2) with E and G.

Where it runs: NEO4J_TEST_URI (default bolt://localhost:7688, the compose service
`neo4j-test`, profile "test"); in CI the Neo4j service container. If no test database
is reachable, all tests here are SKIPPED.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from neo4j import Driver, GraphDatabase
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from app.database import get_driver
from app.main import app

SKILL = "http://data.europa.eu/esco/skill/test-"
OCC = "http://data.europa.eu/esco/occupation/test-"

SKILLS = {
    "a": ("alpha skill", "skill/competence"),
    "b": ("beta skill", "skill/competence"),
    "c": ("gamma knowledge", "knowledge"),
    "d": ("delta skill", "skill/competence"),
    "e": ("epsilon skill", "skill/competence"),
    "f": ("zeta knowledge", "knowledge"),
    "g": ("generic skill", "skill/competence"),
}
OCCUPATIONS = {
    "1": ("occupation one", {"a": "essential", "b": "essential", "c": "optional", "g": "optional"}),
    "2": ("occupation two", {"a": "essential", "b": "optional", "g": "essential"}),
    "3": ("occupation three", {"a": "optional", "c": "essential", "g": "optional"}),
    "4": ("occupation four", {"d": "essential", "e": "essential", "g": "essential"}),
}
RELATED = [
    ("a", "b", "essential"),
    ("b", "c", "optional"),
    ("d", "a", "optional"),
    ("e", "f", "optional"),
]

MAX_SKILLS_TO_WIPE = 100  # safety: never wipe a database that holds real data

SCHEMA = [
    "CREATE CONSTRAINT occupation_uri IF NOT EXISTS FOR (o:Occupation) REQUIRE o.uri IS UNIQUE",
    "CREATE CONSTRAINT skill_uri IF NOT EXISTS FOR (s:Skill) REQUIRE s.uri IS UNIQUE",
    "CREATE FULLTEXT INDEX skill_label_fulltext IF NOT EXISTS FOR (s:Skill) ON EACH [s.preferredLabel]",
    "CREATE FULLTEXT INDEX occupation_label_fulltext IF NOT EXISTS "
    "FOR (o:Occupation) ON EACH [o.preferredLabel]",
]


def load_fixture_graph(driver: Driver) -> None:
    """Wipe the (test) database and create the graph above. Same model as the import."""
    driver.execute_query("MATCH (n) DETACH DELETE n")
    for statement in SCHEMA:
        driver.execute_query(statement)
    driver.execute_query(
        "UNWIND $rows AS row CREATE (:Skill {uri: row.uri, preferredLabel: row.label, "
        "skillType: row.type, reuseLevel: 'sector-specific'})",
        rows=[{"uri": SKILL + k, "label": lbl, "type": t} for k, (lbl, t) in SKILLS.items()],
    )
    driver.execute_query(
        "UNWIND $rows AS row CREATE (:Occupation {uri: row.uri, preferredLabel: row.label, "
        "iscoGroup: '9999'})",
        rows=[{"uri": OCC + k, "label": lbl} for k, (lbl, _) in OCCUPATIONS.items()],
    )
    driver.execute_query(
        "UNWIND $rows AS row MATCH (o:Occupation {uri: row.occ}), (s:Skill {uri: row.skill}) "
        "CREATE (o)-[:REQUIRES_SKILL {relationType: row.type}]->(s)",
        rows=[
            {"occ": OCC + k, "skill": SKILL + s, "type": t}
            for k, (_, skills) in OCCUPATIONS.items()
            for s, t in skills.items()
        ],
    )
    driver.execute_query(
        "UNWIND $rows AS row MATCH (a:Skill {uri: row.a}), (b:Skill {uri: row.b}) "
        "CREATE (a)-[:RELATED_TO {relationType: row.type}]->(b)",
        rows=[{"a": SKILL + a, "b": SKILL + b, "type": t} for a, b, t in RELATED],
    )
    driver.execute_query("CALL db.awaitIndexes(60)")  # full-text indexes fill asynchronously


@pytest.fixture(scope="session")
def fixture_driver() -> Iterator[Driver]:
    uri = os.environ.get("NEO4J_TEST_URI", "bolt://localhost:7688")
    user, password = os.environ.get("NEO4J_TEST_AUTH", "neo4j/testpassword").split("/", 1)
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
        skills = driver.execute_query("MATCH (s:Skill) RETURN count(s) AS n").records[0]["n"]
    except (ServiceUnavailable, Neo4jError, OSError) as exc:
        driver.close()
        pytest.skip(f"No test Neo4j at {uri}: {exc}")
    if skills > MAX_SKILLS_TO_WIPE:
        driver.close()
        pytest.skip(f"{uri} holds {skills} skills: refusing to wipe a database with real data")
    load_fixture_graph(driver)
    yield driver
    driver.close()


@pytest.fixture
def api(fixture_driver: Driver) -> Iterator[TestClient]:
    """The real app, with its driver dependency pointed at the fixture database."""
    app.dependency_overrides[get_driver] = lambda: fixture_driver
    yield TestClient(app)
    app.dependency_overrides.clear()
