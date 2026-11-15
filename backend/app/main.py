"""
FastAPI application entry point.

This file:
1. Creates the FastAPI app with metadata (title, version, docs URL).
2. Registers all routers (each router handles a group of related endpoints).
3. Provides a lifespan context manager for startup/shutdown hooks.
4. Defines the /api/v1/health endpoint directly here (it's simple enough).

Why lifespan instead of @app.on_event?
  @app.on_event("startup") is deprecated in FastAPI >= 0.93.
  The lifespan pattern is the modern replacement: a single async context manager
  whose code before `yield` runs at startup, and after `yield` at shutdown.
  This makes it easier to share state (like a DB connection) between startup
  and shutdown without global variables.
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

# Configure logging as early as possible so all subsequent imports can log.
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Lifespan context manager: code before yield = startup, after yield = shutdown.
    The Neo4j driver is initialised lazily per-request (in Phase 3), so here
    we only log that the application is starting up.
    """
    # --- startup ---
    logger.info("Skills Graph API starting up (version %s)", settings.api_version)
    logger.info("Neo4j URI: %s", settings.neo4j_uri)

    yield  # application runs here

    # --- shutdown ---
    logger.info("Skills Graph API shutting down")


app = FastAPI(
    title="Skills Graph API",
    description=(
        "Skill gap analysis and learning path recommendations "
        "built on the ESCO dataset and Neo4j."
    ),
    version=settings.api_version,
    lifespan=lifespan,
    docs_url="/docs",  # Swagger UI at http://localhost:8000/docs
    redoc_url="/redoc",  # ReDoc UI at http://localhost:8000/redoc
)

# ---------------------------------------------------------------------------
# CORS — allow the React dev server (port 5173) to call the API.
# In production this should be locked down to the actual frontend origin.
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Health endpoint — registered directly on the app (no separate router needed)
# ---------------------------------------------------------------------------
@app.get("/api/v1/health", tags=["meta"])
def health_check() -> dict:
    """
    Returns a simple health status.
    Used by Docker Compose and monitoring tools to know the API is running.
    """
    return {
        "status": "healthy",
        "version": settings.api_version,
        "neo4j_uri": settings.neo4j_uri,
    }
