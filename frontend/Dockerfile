# =============================================================================
# Multi-stage Dockerfile for the React frontend
#
# Stage 1 (build): Node installs the exact dependencies (package-lock.json) and
#                  builds static files (HTML, JS, CSS) into /app/dist.
# Stage 2 (serve): nginx serves those static files and forwards /api to the
#                  backend container. Node is NOT in the final image: smaller and
#                  fewer moving parts at runtime.
# Same Node major version as development (20.17); images pinned like Neo4j.
# =============================================================================

FROM node:20.17.0-alpine AS build
WORKDIR /app

# Dependency manifests first: this layer is cached until they change.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:1.27.5-alpine AS serve
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
