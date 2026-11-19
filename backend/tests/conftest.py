"""
Shared pytest fixtures.

- `client`: a TestClient whose Neo4j driver dependency is replaced by a dummy object.
  Router tests replace the service functions as well, so no database is needed.
- `neo4j_driver`: a real driver to the database with the full ESCO import, for the
  tests in tests/integration/. If Neo4j is not reachable or does not hold the ESCO
  data (e.g. in CI), every test that uses it is SKIPPED instead of failing.

The small hand-made fixture graph has its own fixtures in tests/graph_fixture/
(ADR-010).
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from neo4j import Driver, GraphDatabase
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from app.database import get_driver
from app.main import app

ESCO_MIN_SKILLS = 13_000  # ESCO v1.2.1 has 13,939 skills


@pytest.fixture
def client() -> Iterator[TestClient]:
    # TestClient without `with` does not run the lifespan, so no real driver is made.
    app.dependency_overrides[get_driver] = lambda: object()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def neo4j_driver() -> Iterator[Driver]:
    uri = os.environ.get("NEO4J_URI_LOCAL", "bolt://localhost:7687")
    user, password = os.environ.get("NEO4J_AUTH", "neo4j/skillsgraph").split("/", 1)
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        driver.verify_connectivity()
        imported = driver.execute_query("MATCH (s:Skill) RETURN count(s) AS n").records[0]["n"]
    except (ServiceUnavailable, Neo4jError, OSError) as exc:
        driver.close()
        pytest.skip(f"Neo4j not available for integration tests: {exc}")
    if imported < ESCO_MIN_SKILLS:
        # Empty, or the small fixture graph (e.g. the Neo4j service container in CI).
        driver.close()
        pytest.skip(f"Neo4j has {imported} skills: the ESCO data is not imported")
    yield driver
    driver.close()
