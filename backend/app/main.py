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

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.config import settings
from app.database import create_driver
from app.routers import learning_path, occupations, skill_gap, skills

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
    Startup creates the single Neo4j driver (a connection pool) and stores it on
    app.state, where the get_driver dependency finds it. Shutdown closes it.
    """
    # --- startup ---
    logger.info("Skills Graph API starting up (version %s)", settings.api_version)
    logger.info("Neo4j URI: %s", settings.neo4j_uri)
    app.state.driver = create_driver()

    yield  # application runs here

    # --- shutdown ---
    app.state.driver.close()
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
# Standard error response (PROJECT_PLAN section 5): {"detail": ..., "status_code": ...}
# FastAPI's default only returns {"detail": ...}. We handle Starlette's HTTPException,
# the base class of FastAPI's, so unknown routes (404 from the router) get the same
# format as our own errors. Validation errors (422) keep
# FastAPI's default format, which lists every invalid field; Phase 7 reviews this.
# ---------------------------------------------------------------------------
@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code},
    )


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(skills.router)
app.include_router(occupations.router)
app.include_router(skill_gap.router)
app.include_router(learning_path.router)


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
