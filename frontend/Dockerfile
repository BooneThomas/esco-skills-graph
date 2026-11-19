# =============================================================================
# Multi-stage Dockerfile for the React frontend
#
# Build context = the REPOSITORY ROOT (see docker-compose.yml), because the Results
# tab imports benchmark/results/ at build time (ADR-015). The root .dockerignore lets
# only frontend/ and benchmark/results/ into the context.
#
# Stage 1 (build): Node installs the exact dependencies (package-lock.json) and
#                  builds static files (HTML, JS, CSS) into dist/.
# Stage 2 (serve): nginx serves those static files and forwards /api to the
#                  backend container. Node is NOT in the final image.
# Same Node major version as development (20.17); images pinned like Neo4j.
# =============================================================================

FROM node:20.17.0-alpine AS build
# Same layout as the repository, so ../../../benchmark/results/ resolves as in development.
WORKDIR /repo/frontend

# Dependency manifests first: this layer is cached until they change.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY benchmark/results/ /repo/benchmark/results/
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27.5-alpine AS serve
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/frontend/dist /usr/share/nginx/html
EXPOSE 80
