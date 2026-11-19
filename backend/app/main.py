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
import time
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from neo4j.exceptions import ServiceUnavailable, SessionExpired
from starlette.exceptions import HTTPException

from app.config import settings
from app.database import create_driver
from app.routers import learning_path, occupations, skill_gap, skills

# Structured logging with the standard library (no extra dependency): every line has
# the same key=value fields, so it is easy to read in `docker compose logs` and easy
# to parse (grep, log tools). The level comes from LOG_LEVEL (default INFO).
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s level=%(levelname)s logger=%(name)s %(message)s",
)
logger = logging.getLogger("app")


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
# Request logging: one line per request with method, path, status and duration.
# Query strings are not logged (they only hold search text and options).
# ---------------------------------------------------------------------------
@app.middleware("http")
async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "request method=%s path=%s status=%d duration_ms=%.1f",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


# ---------------------------------------------------------------------------
# Error handling: EVERY error has the same JSON shape (PROJECT_PLAN section 5):
#   {"detail": "<message>", "status_code": <code>}   (422 also has "errors": [...])
#
#   404/405/...  HTTPException (ours, and Starlette's for unknown routes)
#   422          invalid input (Pydantic / Query / Path validation)
#   503          Neo4j unreachable (container down or restarting)
#   500          anything unexpected: logged with traceback, no internals leaked
# ---------------------------------------------------------------------------
def error_response(status_code: int, detail: str, **extra: object) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"detail": detail, "status_code": status_code, **extra}
    )


@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return error_response(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # e.g. loc ("query", "depth") -> "query.depth"; one readable line plus the list.
    errors = [
        {"field": ".".join(str(part) for part in err["loc"]), "message": err["msg"]}
        for err in exc.errors()
    ]
    summary = "; ".join(f"{e['field']}: {e['message']}" for e in errors)
    return error_response(422, f"Invalid request: {summary}", errors=errors)


@app.exception_handler(ServiceUnavailable)
@app.exception_handler(SessionExpired)
def database_unavailable_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.warning("database unavailable path=%s error=%s", request.url.path, exc)
    return error_response(503, "Database unavailable, please try again later")


@app.exception_handler(Exception)
def unexpected_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error path=%s", request.url.path)
    return error_response(500, "Internal server error")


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
