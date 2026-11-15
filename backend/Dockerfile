# =============================================================================
# Multi-stage Dockerfile for the FastAPI backend
#
# Stage 1 (builder): installs Python dependencies into an isolated directory.
# Stage 2 (runtime): copies only the installed packages + source code.
#
# Why multi-stage?
#   - The builder stage needs build tools (gcc, pip, etc.) to compile some
#     Python packages. These tools are not needed at runtime.
#   - The final image is smaller and has fewer attack-surface packages.
# =============================================================================

# ---------------------------------------------------------------------------
# Stage 1: builder — install dependencies
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS builder

WORKDIR /build

# Copy only the dependency manifest first (Docker layer cache: if pyproject.toml
# hasn't changed, this layer is reused and pip install is skipped on rebuild).
COPY pyproject.toml .

# Install dependencies into a prefix directory so we can copy them cleanly.
# --no-cache-dir keeps the image smaller.
RUN pip install --no-cache-dir --prefix=/install \
    "fastapi==0.115.6" \
    "uvicorn[standard]==0.34.0" \
    "neo4j==5.27.0" \
    "pydantic==2.10.3" \
    "pydantic-settings==2.7.0" \
    "python-dotenv==1.0.1" \
    "psycopg2-binary==2.9.10"

# ---------------------------------------------------------------------------
# Stage 2: runtime — lean image
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

# Create a non-root user for security best practice.
RUN useradd --create-home appuser
USER appuser
WORKDIR /home/appuser/app

# Copy installed packages from the builder stage.
COPY --from=builder /install /usr/local

# Copy the application source code.
COPY --chown=appuser:appuser app/ ./app/

# Expose the port uvicorn will listen on.
EXPOSE 8000

# Start the API server.
# --host 0.0.0.0 makes it reachable from outside the container.
# --reload is NOT used in Docker (only in local dev); restart the container to pick up changes.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
