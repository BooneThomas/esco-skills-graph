# ADR-002: API Framework — FastAPI

## Status
Accepted

## Context
We need a Python web framework to build the REST API. The framework must: handle request validation, produce JSON responses, provide OpenAPI documentation (useful for interview demos), and work well with the Neo4j Python driver.

## Options Considered

1. **FastAPI** — modern async Python framework, built on Starlette and Pydantic. Auto-generates OpenAPI/Swagger docs.
   - Pros: automatic request validation via Pydantic, interactive Swagger UI at `/docs`, type hints throughout, excellent documentation, async support, widely used in the Python ecosystem.
   - Cons: async is opt-in and requires async-compatible drivers everywhere; for simplicity we use sync mode.

2. **Flask** — lightweight micro-framework, the original Python REST framework.
   - Pros: simple, very widely known.
   - Cons: no built-in validation, no auto-generated docs, requires extra libraries (marshmallow, flask-restx) to match FastAPI's features out of the box.

3. **Django REST Framework (DRF)** — full-featured REST framework built on Django.
   - Pros: mature, batteries-included, excellent for complex projects with authentication, permissions, ORM integration.
   - Cons: very heavyweight for this project. We don't need Django's ORM, admin panel, or template engine. The overhead is not justified.

## Decision
We chose **FastAPI** because it provides the validation (Pydantic), documentation (Swagger), and type safety we need with minimal configuration. The student can demonstrate the API live at `/docs` in an interview, which is a strong talking point.

## Consequences
- **Positive:** Auto-generated Swagger docs at `/docs`. Pydantic validates all inputs automatically. Type hints make the code self-documenting.
- **Negative:** FastAPI's dependency injection pattern has a learning curve. `@app.on_event("startup")` is deprecated in newer versions. (Correction: the code never used it. `main.py` uses the `lifespan` context manager, which creates the Neo4j driver at startup and closes it at shutdown.)
- **Sync mode in practice:** the endpoints are plain `def` functions. FastAPI runs them in a thread pool, so the synchronous Neo4j driver does not block the event loop.
- **Risks:** If we later need WebSocket support or SSE, FastAPI supports it natively.

## When I Would Choose Differently
For a larger team project where many developers know Django, **Django REST Framework** would be the right choice. For a very simple API (1–2 endpoints, no validation needs), **Flask** would be simpler to set up and explain.
