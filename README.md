# Skills Graph

A small-scale skills intelligence system built on the [ESCO dataset](https://esco.ec.europa.eu) (European Skills, Competences, Qualifications and Occupations). Skills and occupations are stored as nodes in a Neo4j graph database. A FastAPI backend answers three questions:

1. **Related skills** — which skills are close to skill X, based on multi-hop graph traversal?
2. **Skill gap** — given a list of skills and a target occupation, which required skills are covered and which are missing?
3. **Learning path** — of the missing skills, in what order should they be learned, based on graph proximity to skills already known?

A benchmark compares Neo4j (Cypher) against PostgreSQL (recursive CTEs) for multi-hop traversal queries. A React frontend visualises bounded subgraphs, skill gaps, and benchmark results.

> This service uses the ESCO classification of the European Commission.

---

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Docker | ≥ 24 | Run all services in containers |
| Docker Compose | ≥ 2.20 | Orchestrate services with one command |

> **RAM:** Neo4j needs at least 1.5 GB of available RAM. Recommended: 4 GB total for all services.

---

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/BooneThomas/esco-skills-graph.git
cd esco-skills-graph
```

### 2. Create your environment file

```bash
cp .env.example .env
# No changes needed for local development — the defaults work out of the box.
```

### 3. Download the ESCO dataset

The ESCO CSV files are not included in this repository (they are ~50 MB). Download them manually:

1. Go to https://esco.ec.europa.eu → **Download**
2. Select: **ESCO dataset – v1.2.1**, format **CSV**, language **English**
3. Submit your email address and download the ZIP file you receive
4. Extract the ZIP contents into the `data/` directory

Expected files in `data/` after extraction:
```
data/
  occupations.csv
  skills.csv
  occupationSkillRelations.csv
  skillSkillRelations.csv
  broaderRelationsSkillPillar.csv
  broaderRelationsOccPillar.csv
  ISCOGroups.csv
  skillGroups.csv
  ... (other files, not needed for the core import)
```

### 4. Start the services

```bash
docker compose up -d neo4j postgres
```

Wait ~30 seconds for Neo4j to be ready, then:

```bash
docker compose up -d api
```

### 5. Import the ESCO data into Neo4j

```bash
# (Phase 2 — import script will be added here)
```

### 6. Verify everything is running

```bash
curl http://localhost:8000/api/v1/health
```

Expected response:
```json
{"status": "healthy", "version": "0.1.0", "neo4j_uri": "bolt://neo4j:7687"}
```

The interactive API docs are at **http://localhost:8000/docs**.

---

## Running Tests

Install dev dependencies locally (optional — CI runs these automatically):

```bash
cd backend
pip install -e ".[dev]"
```

Run tests:

```bash
pytest tests/ -v
```

Run linting:

```bash
ruff check app/ tests/
ruff format --check app/ tests/
```

---

## Environment Variables

All variables are documented in [`.env.example`](.env.example). The defaults work for local Docker development without any changes.

| Variable | Default | Description |
|---|---|---|
| `NEO4J_AUTH` | `neo4j/skillsgraph` | Neo4j username/password |
| `NEO4J_URI` | `bolt://neo4j:7687` | Bolt URI (inside Docker) |
| `POSTGRES_USER` | `benchmark` | PostgreSQL user |
| `POSTGRES_PASSWORD` | `benchmark` | PostgreSQL password |
| `POSTGRES_DB` | `esco_benchmark` | PostgreSQL database name |
| `LOG_LEVEL` | `INFO` | API log level (DEBUG/INFO/WARNING/ERROR) |

---

## Project Structure

```
esco-skills-graph/
├── backend/           FastAPI backend (Python)
├── frontend/          React + TypeScript frontend (added Phase 8)
├── scripts/           Data import and benchmark scripts
├── benchmark/results/ Benchmark output files
├── data/              ESCO CSV files (gitignored — download separately)
├── docs/              Project documentation and study guide
├── docker-compose.yml Orchestrates all services
└── PROJECT_PLAN.md    Full technical project plan
```

---

## Documentation

| Document | Description |
|---|---|
| [PROJECT_PLAN.md](PROJECT_PLAN.md) | Full technical plan: architecture, tech stack, algorithms, phases |
| [docs/BUILD_LOG.md](docs/BUILD_LOG.md) | Running log of what was built and how it works |
| [docs/PROGRESS.md](docs/PROGRESS.md) | Phase/task checklist |
| [docs/BENCHMARK.md](docs/BENCHMARK.md) | Benchmark methodology and results |
| [docs/GLOSSARY.md](docs/GLOSSARY.md) | Glossary of technical terms |
| [docs/decisions/](docs/decisions/) | Architecture Decision Records |

---

## Attribution

> This service uses the ESCO classification of the European Commission.
> ESCO is free to use under the terms of the European Commission's reuse policy (Commission Decision 2011/833/EU).
