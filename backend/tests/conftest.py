"""
Shared pytest fixtures.

- `client`: a TestClient whose Neo4j driver dependency is replaced by a dummy object.
  Router tests replace the service functions as well, so no database is needed.
- `neo4j_driver`: a real driver for integration tests. If Neo4j is not reachable
  (e.g. in CI), every test that uses it is SKIPPED instead of failing.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from neo4j import Driver, GraphDatabase
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from app.database import get_driver
from app.main import app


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
    if imported == 0:
        driver.close()
        pytest.skip("Neo4j is running but the ESCO data is not imported")
    yield driver
    driver.close()
