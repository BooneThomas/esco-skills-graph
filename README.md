# Skills Graph

A small-scale skills intelligence system built on the [ESCO dataset](https://esco.ec.europa.eu) (European Skills, Competences, Qualifications and Occupations). Skills and occupations are stored as nodes in a Neo4j graph database. A FastAPI backend answers three questions:

1. **Related skills** — which skills are close to skill X, based on multi-hop graph traversal?
2. **Skill gap** — given a list of skills and a target occupation, which required skills are covered and which are missing?
3. **Learning path** — of the missing skills, in what order should they be learned, based on graph proximity to skills already known?

A benchmark compares Neo4j (Cypher) against PostgreSQL (recursive CTEs) for multi-hop traversal queries. A React frontend has three tabs: **Graph Explorer** (a bounded subgraph around a skill, plus its related skills), **Skill Gap & Learning Path** (choose an occupation and your skills, see what is missing and in which order to learn it) and **Benchmark Results** (the Neo4j vs PostgreSQL measurements straight from `benchmark/results/`, with the conclusion and limitations).

> This service uses the ESCO classification of the European Commission.

---

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Docker | ≥ 24 | Run all services in containers |
| Docker Compose | ≥ 2.20 | Orchestrate services with one command |
| Python | 3.12 | **Required** for the one-time data import (runs on the host); also for backend tests |
| Node.js | 20.17.0 | Optional: frontend development on the host (Docker builds the frontend itself) |

> **RAM:** Neo4j is configured with a 1 GB heap and a 512 MB page cache; plan for about 4 GB free for all services.
> **Ports:** 3000 (frontend), 8000 (API), 7474/7687 (Neo4j), 5432 (PostgreSQL) must be free.

---

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/BooneThomas/esco-skills-graph.git
cd esco-skills-graph
```

### 2. Create your environment file

```bash
cp .env.example .env        # Windows (cmd/PowerShell): copy .env.example .env
# Optional: the defaults in docker-compose.yml already match .env.example.
```

### 3. Download the ESCO dataset

The ESCO CSV files are not included in this repository (they are ~50 MB). Download them manually:

1. Go to https://esco.ec.europa.eu → **Download**
2. Select: **ESCO dataset – v1.2.1**, format **CSV**, language **English**
3. Submit your email address and download the ZIP file you receive
4. Extract the ZIP contents into the `data/` directory

Expected files in `data/` after extraction (the package has 19 CSVs; these 8 are used):
```
data/
  occupations_en.csv
  skills_en.csv
  occupationSkillRelations_en.csv
  skillSkillRelations_en.csv
  broaderRelationsSkillPillar_en.csv
  broaderRelationsOccPillar_en.csv
  ISCOGroups_en.csv
  skillGroups_en.csv
  ... (other files, not needed for the core import)
```

Check the files and inspect the data (Python 3.12, standard library only). The download itself is manual (steps above); `download_esco.py` only verifies the result and prints those steps if something is missing:
```bash
python scripts/download_esco.py   # CHECKS files and columns; despite its name it downloads nothing
python scripts/inspect_esco.py    # data-quality report -> data/inspection_report.txt
```

### 4. Install the Neo4j driver on the host

The import runs on your machine (not in a container), because it reads the CSVs from `data/`:

```bash
pip install neo4j==5.27.0
```

### 5. Start everything and import — one command

```bash
python scripts/demo_setup.py
```

It runs `docker compose up -d --build`, waits until Neo4j and the API are ready, imports the ESCO data **only if Neo4j is still empty** (~25 s) and checks it (24 checks), waits for the frontend and opens http://localhost:3000. Use `--no-browser` to skip the browser.

The same steps by hand:

```bash
docker compose up -d --build      # Neo4j, PostgreSQL, API, frontend (the API waits for a healthy Neo4j)
python scripts/import_neo4j.py    # idempotent; safe to run again
python scripts/verify_import.py   # asserts counts, constraints, direction, co-occurrence
```

The data lives in Docker named volumes: `docker compose down` and `up` keep it; only `docker compose down -v` deletes it (then import again).

Optional: `python scripts/analyse_cooccurrence.py` reproduces the threshold analysis behind ADR-004.

### 6. Verify everything is running

```bash
curl http://localhost:8000/api/v1/health
```

Expected response:
```json
{"status": "healthy", "version": "0.1.0", "neo4j_uri": "bolt://neo4j:7687"}
```

The interactive API docs are at **http://localhost:8000/docs**.

The frontend is at **http://localhost:3000** (tabs: Graph Explorer, Skill Gap & Learning Path, Benchmark Results).

After a code change, rebuild the container: `docker compose up -d --build api` (or `frontend`). The frontend does not need a restart after rebuilding the API: nginx looks up the API container's address again via Docker's DNS (at most 10 s cached).

### 7. Try the endpoints

```bash
# Search skills (full-text, exact word or prefix)
curl "http://localhost:8000/api/v1/skills/search?q=python"

# Related skills: the skill URI must be URL-encoded; source = esco | cooccurrence | both
curl "http://localhost:8000/api/v1/skills/http%3A%2F%2Fdata.europa.eu%2Fesco%2Fskill%2Fccd0a1d9-afda-43d9-b901-96344886e14d/related?source=both&depth=2&limit=10"

# Graph neighbourhood for the frontend (nodes + edges, max 100 nodes)
curl "http://localhost:8000/api/v1/skills/http%3A%2F%2Fdata.europa.eu%2Fesco%2Fskill%2Fccd0a1d9-afda-43d9-b901-96344886e14d/neighbourhood?depth=1&limit=30"

# Search occupations
curl "http://localhost:8000/api/v1/occupations/search?q=software%20developer"

# Skill gap ("software developer", person knows Python)
curl -X POST http://localhost:8000/api/v1/skill-gap -H "Content-Type: application/json" \
  -d '{"occupationUri": "http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1",
       "currentSkillUris": ["http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"]}'
```
Learning path: same body, `POST http://localhost:8000/api/v1/learning-path`. It returns the missing skills ranked (essential first, then ESCO-close, then co-occurring, then the rest), each with a `reason`.

(In Windows PowerShell, send JSON from a file or use Swagger UI: PowerShell pipes can add a byte-order mark that breaks the JSON.)

---

## Demo Walkthrough

Three scenarios in the frontend (http://localhost:3000), plus the benchmark tab. The full click-by-click script with the expected numbers is in [docs/STUDY_GUIDE.md](docs/STUDY_GUIDE.md) §7 (in Dutch).

### 1. "Show me skills related to Python" — tab *Graph Explorer*

Search `python` and pick "Python (computer programming)". The graph shows its ESCO relations and the occupations that require it; the panel on the right lists related skills by source (ESCO relations: 1 at depth 1; co-occurrence: C++ first, Jaccard 0.920).

![Graph Explorer for Python (computer programming)](docs/screenshots/01-graph-explorer.png)
*Python with 1 ESCO hop and max 50 nodes: 2 skills (blue), 48 occupations (orange), 49 edges; hovering an occupation shows its name ("computer vision engineer"). Right: related skills from both sources — ESCO first, then co-occurrence with Jaccard scores.*

### 2. "I know Python — what is my gap for software developer?" — tab *Skill Gap & Learning Path*

Choose the occupation `software developer`, add `python`, click *Analyse skill gap*: essential 0 / 24, optional 1 / 84.

![Skill gap input: software developer with Python](docs/screenshots/02-skill-gap-input.png)
*The input: target occupation "software developer" (ISCO 2512) and one current skill, "Python (computer programming)".*

### 3. "In what order should I learn the missing skills?" — same tab

Click *Generate learning path*: #1 "computer programming" (2 ESCO hops from Python), then skills that co-occur with Python; every item shows its proximity, the closest skill you have and the reason.

![Skill gap and learning path results](docs/screenshots/03-skill-gap-learning-path-output.png)
*Left: the skill gap (essential 0 / 24, optional 1 / 84 = 1.2%) with the missing skills. Right: the learning path — 107 missing skills, #1 "computer programming" via 2 ESCO hops, then essential skills that co-occur with Python (Jaccard 0.306, 0.302, …), each with its reason.*

### 4. Tab *Benchmark Results*

Neo4j vs PostgreSQL, read straight from `benchmark/results/` at build time, with the conclusion and the limitations.

![Benchmark results: what was measured and the warm results](docs/screenshots/04-benchmark-warm.png)
*What was measured, the key results computed from the data (warm: Neo4j faster in 1 of 15 comparisons, co-occurrence for large skills 1.24×; PostgreSQL faster in 14) and the warm medians / p95 with bars.*

![Benchmark results: cold first queries](docs/screenshots/05-benchmark-cold.png)
*Cold: the first query after a container restart (n = 9 per row). PostgreSQL is faster in every row; Neo4j pays for JVM warm-up and query planning.*

![Benchmark results: Phase 7 A/B runs and limitations](docs/screenshots/06-benchmark-ab-limitations.png)
*The Phase 7 A/B runs (`execute_query` vs `session.run`, measured back to back) with the note that absolute times differ per session, and the limitations of the benchmark.*

---

## Frontend Development

The Docker image serves a production build with nginx on port 3000. For development with hot reloading:

```bash
cd frontend
npm ci                   # exact versions from package-lock.json
npm run dev              # http://localhost:5173 ; /api is proxied to http://localhost:8000
npm run lint             # ESLint
npm run format:check     # Prettier
npm run typecheck        # TypeScript
npm test                 # Vitest unit tests (API client, graph mapping, errors, formatting, benchmark data)
npm run build            # production build into dist/
```

How a request travels: browser → `/api/...` (same origin) → Vite proxy (dev) or nginx (Docker) → FastAPI → Neo4j. See ADR-013.

---

## Benchmark (Neo4j vs PostgreSQL)

With both databases running and Neo4j imported (needs `pip install psycopg2-binary==2.9.10` on the host):

```bash
python scripts/import_postgres.py       # same data into PostgreSQL, counts checked vs Neo4j (~15 s)
python scripts/run_benchmark.py --quick # harness test (~1 min, no container restarts)
python scripts/run_benchmark.py         # full run (a few minutes; restarts the neo4j/postgres containers 3x)
```

Results: `benchmark/results/benchmark_results.json` / `.csv`; analysis: [docs/BENCHMARK.md](docs/BENCHMARK.md).

The frontend's Results tab reads these files **at build time** (ADR-015): after a new benchmark run, rebuild the frontend (`docker compose up -d --build frontend`) to show the new numbers. The frontend image is therefore built with the repository root as context; the root `.dockerignore` only lets `frontend/` and `benchmark/results/` in.

---

## Running Tests

Install the backend with its dev dependencies (pytest, ruff; optional — CI runs these automatically):

```bash
cd backend
pip install -e ".[dev]"
```

The tests have four layers (ADR-010):

| Layer | Folder | Needs | In CI |
|---|---|---|---|
| Unit | `tests/test_*_service.py` | nothing (fake driver) | yes |
| API | `tests/test_routers/` | nothing (services replaced) | yes |
| Fixture graph (end-to-end) | `tests/graph_fixture/` | test Neo4j on port 7688 with a tiny hand-made graph, loaded by the tests | yes (service container) |
| ESCO data | `tests/integration/` | the dev Neo4j with the full ESCO import | no (skipped) |

```bash
docker compose --profile test up -d neo4j-test   # throw-away test Neo4j on port 7688
cd backend
pytest tests/ -v -rs                              # all layers; -rs shows why tests were skipped
pytest tests/ --cov=app --cov-report=term-missing --cov-fail-under=80
```

Tests whose database is not reachable are **skipped**, not failed. The fixture-graph tests refuse to run against a database that holds more than 100 skills, so they can never wipe the ESCO data.

Run linting (backend and scripts):

```bash
cd backend
ruff check app/ tests/ && ruff format --check app/ tests/
ruff check --config pyproject.toml ../scripts/ && ruff format --check --config pyproject.toml ../scripts/
```

---

## Logs and Errors

Each request is logged as one line with key=value fields:

```
2026-11-19 18:40:37,596 level=INFO logger=app request method=GET path=/api/v1/skills/http://x/y/related status=422 duration_ms=1.1
```

Follow the logs with `docker compose logs -f api`. Set `LOG_LEVEL=DEBUG` for more detail.

Every error response has the same shape, `{"detail": "...", "status_code": 404}`. A 422 also lists the invalid fields, and 503 means that Neo4j is unreachable. See PROJECT_PLAN section 5.

---

## Environment Variables

All variables are documented in [`.env.example`](.env.example). The defaults work for local Docker development without any changes.

| Variable | Default | Used by | Description |
|---|---|---|---|
| `NEO4J_AUTH` | `neo4j/skillsgraph` | Neo4j container, API, scripts | Neo4j username/password |
| `NEO4J_URI` | `bolt://neo4j:7687` | API (inside Docker) | Bolt URI of Neo4j inside the Docker network |
| `NEO4J_URI_LOCAL` | `bolt://localhost:7687` | scripts, ESCO-data tests | Bolt URI from the host |
| `NEO4J_TEST_URI` | `bolt://localhost:7688` | fixture-graph tests | Test Neo4j (`neo4j-test` service / CI) |
| `NEO4J_TEST_AUTH` | `neo4j/testpassword` | fixture-graph tests | Test Neo4j credentials |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `benchmark` / `benchmark` / `esco_benchmark` | PostgreSQL, benchmark scripts | PostgreSQL credentials and database |
| `POSTGRES_HOST_LOCAL` / `POSTGRES_PORT` | `localhost` / `5432` | benchmark scripts | PostgreSQL from the host |
| `LOG_LEVEL` | `INFO` | API | Log level (DEBUG/INFO/WARNING/ERROR) |

---

## Project Structure

```
esco-skills-graph/
├── backend/           FastAPI backend (Python)
├── frontend/          React + TypeScript + Cytoscape.js frontend (Graph Explorer, Skill Gap & Learning Path, Benchmark Results)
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
| [docs/STUDY_GUIDE.md](docs/STUDY_GUIDE.md) | Interview study guide and demo script (Dutch) |
| [docs/GLOSSARY.md](docs/GLOSSARY.md) | Glossary of technical terms |
| [docs/decisions/](docs/decisions/) | Architecture Decision Records |

---

## Attribution

> This service uses the ESCO classification of the European Commission.
> ESCO is free to use under the terms of the European Commission's reuse policy (Commission Decision 2011/833/EU).
