"""
Neo4j driver setup and the FastAPI dependency that hands it to the routers.

One driver per application:
  The Neo4j driver manages a pool of connections and is thread-safe. Creating it is
  relatively expensive, so we create it ONCE at startup (in main.py's lifespan),
  store it on `app.state`, and close it at shutdown. Every request borrows a
  connection from the pool through the driver.

Why a dependency function (`get_driver`)?
  Routers declare `driver: Driver = Depends(get_driver)`. FastAPI calls get_driver
  for each request. In tests we replace it with `app.dependency_overrides`, so the
  routers can be tested without a database.

Note: GraphDatabase.driver() does not open a connection yet; the first query does.
So the API also starts when Neo4j is still booting.
"""

from typing import Any

from fastapi import HTTPException, Request
from neo4j import Driver, GraphDatabase, RoutingControl

from app.config import settings


def read(driver: Driver, query: str, **params: Any) -> list[dict[str, Any]]:
    """Run one read query and return the records as plain dicts.

    execute_query runs the query in a managed transaction (retried on transient
    errors). READ routing sends it to a reader in a cluster; on our single instance
    it just states the intent. All services read through this one function.
    """
    records, _, _ = driver.execute_query(query, params, routing_=RoutingControl.READ)
    return [record.data() for record in records]


def create_driver() -> Driver:
    """Create the (sync) Neo4j driver from the settings."""
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_username, settings.neo4j_password),
    )


def get_driver(request: Request) -> Driver:
    """FastAPI dependency: return the driver created at startup."""
    driver: Driver | None = getattr(request.app.state, "driver", None)
    if driver is None:
        # Only happens if the app was started without its lifespan (misconfiguration).
        raise HTTPException(status_code=503, detail="Database driver not initialised")
    return driver
