# Build Log

> This log is written DURING development. After each task or logical chunk of work, a new entry is appended describing what was built, how it works, problems encountered, and how to test it.

---

## Phase 0 — Repository & Infrastructure Setup
**Date:** 2026-11-15

### What Was Built
The complete project skeleton: Docker Compose stack (Neo4j + PostgreSQL + FastAPI), a minimal working API with a health endpoint, linting and formatting configuration, CI pipeline skeleton, and all documentation templates.

### How It Works — Step by Step

**Docker Compose** (`docker-compose.yml`) defines three services:
1. `neo4j` — runs the Neo4j 5 Community graph database on ports 7474 (browser UI) and 7687 (Bolt protocol used by the driver). Data is stored on a named volume (`neo4j_data`) so it survives restarts.
2. `postgres` — runs PostgreSQL 16 on port 5432. Used only for the benchmark in Phase 6.
3. `api` — builds and runs the FastAPI application. It depends on both databases being healthy before starting.

**Health checks** in `docker-compose.yml` ensure each service is actually ready (not just started) before dependent services connect. Neo4j takes 15–30 seconds to become available on first start; the health check polls every 15 seconds for up to 10 retries.

**FastAPI backend** (`backend/app/main.py`):
- Uses a **lifespan context manager** (the modern FastAPI pattern) for startup and shutdown logging.
- Registers CORS middleware to allow the React frontend (port 5173 in development, 3000 in Docker) to call the API.
- Exposes one endpoint: `GET /api/v1/health` returns `{"status": "healthy", ...}`.
- Interactive docs are auto-generated at `http://localhost:8000/docs` (Swagger UI).

**Configuration** (`backend/app/config.py`):
- All settings are loaded from environment variables using `pydantic-settings`.
- Settings have typed defaults so the app works out of the box without a `.env` file.
- The `neo4j_username` and `neo4j_password` properties parse the `NEO4J_AUTH=user/pass` format used by the official Neo4j Docker image.

**Dockerfile** (`backend/Dockerfile`):
- **Stage 1 (builder):** installs Python packages into `/install` using pip. This stage needs internet access but its build tools don't go into the final image.
- **Stage 2 (runtime):** copies the installed packages from the builder and the app source code. Runs as a non-root user (`appuser`) for security.

### Key Files

| File | What it does |
|---|---|
| `docker-compose.yml` | Defines and orchestrates all services |
| `.env.example` | Documents all required environment variables (copy to `.env`) |
| `backend/app/main.py` | FastAPI app: lifespan, CORS, health endpoint |
| `backend/app/config.py` | Settings from environment variables using pydantic-settings |
| `backend/Dockerfile` | Multi-stage build: install deps → lean runtime image |
| `backend/pyproject.toml` | Python dependencies (pinned versions) + ruff config + pytest config |
| `backend/tests/test_health.py` | Placeholder tests for the health endpoint |
| `.github/workflows/ci.yml` | GitHub Actions: lint (ruff) + test (pytest) on every push |

### Code Explained

**Lifespan context manager in `main.py`:**
```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # Code here runs at STARTUP
    logger.info("Starting up...")
    yield           # <-- application is running and serving requests here
    # Code here runs at SHUTDOWN
    logger.info("Shutting down...")
```
This is the modern replacement for `@app.on_event("startup")` (deprecated since FastAPI 0.93). The `yield` separates startup from shutdown code in a single function — cleaner and testable.

**pydantic-settings in `config.py`:**
```python
class Settings(BaseSettings):
    neo4j_uri: str = "bolt://neo4j:7687"
    neo4j_auth: str = "neo4j/skillsgraph"
    # ...
    model_config = SettingsConfigDict(env_file=".env")
```
Pydantic-settings reads from environment variables first, then from the `.env` file. If you set `NEO4J_URI=bolt://localhost:7687` in your shell, that overrides the `.env` value. The `= "bolt://neo4j:7687"` part is the default if neither source has the variable.

**Health check in `docker-compose.yml` for Neo4j:**
```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -qO- http://localhost:7474 || exit 1"]
  interval: 15s
  timeout: 10s
  retries: 10
  start_period: 30s
```
`start_period: 30s` means Docker waits 30 seconds before counting failures — this gives Neo4j time to initialise before the health check even starts counting.

### Problems Met and Solutions

**Problem:** `ruff format --check` failed on `main.py` after initial creation.
**Solution:** Ran `ruff format app/main.py` to auto-fix formatting. The issue was inconsistent blank lines inside the lifespan function. Ruff enforces PEP 8 blank line rules automatically.

**Problem:** `@app.on_event` deprecation warnings in pytest output.
**Solution:** Replaced with the modern `lifespan` context manager pattern. Added explanation in the docstring for why this is better.

**Problem:** `from typing import AsyncGenerator` flagged by ruff (UP035: use `collections.abc` in Python 3.12+).
**Solution:** Changed to `from collections.abc import AsyncGenerator`. In Python 3.12, the `typing` module aliases are deprecated in favour of the built-in `collections.abc` equivalents.

**Problem:** pytest-asyncio warning about `asyncio_default_fixture_loop_scope` being unset.
**Solution:** Added `asyncio_default_fixture_loop_scope = "function"` to `pyproject.toml`. This explicitly sets the default loop scope for async fixtures to `function` (a new pytest-asyncio 0.24+ requirement).

**Problem:** pip install failed in the agent sandbox (no network access).
**Solution:** Ran pip install with `BypassSandbox: true` to allow network access. Only this step requires network; all file creation and test execution runs in the sandbox.

### How to Run / Test

Start the databases (requires Docker):
```bash
docker compose up -d neo4j postgres
```

Run tests locally (without Docker):
```bash
cd backend
pip install fastapi==0.115.6 uvicorn[standard]==0.34.0 neo4j==5.27.0 pydantic==2.10.3 pydantic-settings==2.7.0 python-dotenv==1.0.1 pytest==8.3.4 pytest-asyncio==0.24.0 pytest-cov==6.0.0 httpx==0.28.1 ruff==0.8.6
pytest tests/ -v
```

Check linting:
```bash
ruff check app/ tests/
ruff format --check app/ tests/
```

### Student Check — 5 Questions

1. **What does each service in `docker-compose.yml` do, and what ports does it expose?**
   → `neo4j`: stores the graph data, ports 7474 (browser UI) and 7687 (Bolt/driver). `postgres`: relational DB for benchmarking, port 5432. `api`: FastAPI REST API, port 8000.

2. **What is a multi-stage Dockerfile and why do we use one?**
   → A Dockerfile with multiple `FROM` lines. Stage 1 installs build tools and dependencies. Stage 2 copies only the installed packages into a clean base image. Result: the final image is smaller (no build tools) and more secure (fewer packages = fewer vulnerabilities).

3. **What does `depends_on` with `condition: service_healthy` do in Docker Compose, and what does it NOT do?**
   → It tells Compose to wait until the specified service passes its health check before starting the dependent service. What it does NOT do: guarantee that the service is fully ready to handle application-level requests (e.g., the Neo4j Bolt port may open slightly after the HTTP health check passes). The API uses retry logic to handle this.

4. **What is a health check endpoint and why is it useful?**
   → An endpoint (`/api/v1/health`) that returns a simple `{"status": "healthy"}` response. It's used by Docker Compose, load balancers, and monitoring tools to know if the application is running. It's the first thing to check when something is broken.

5. **What does `ruff` do and how does it differ from running `black` + `flake8` separately?**
   → Ruff is a single tool (written in Rust) that does both linting (like flake8: catches bugs and style issues) and formatting (like black: standardises code style). It is 10–100x faster than the Python-based alternatives and uses a single config file (`pyproject.toml`).

---

## Phase 1 — ESCO Data Acquisition & Inspection

### What Was Built
- `scripts/download_esco.py`: verifies that the 8 required ESCO CSV files are in `data/` and contain the columns the import relies on. It downloads nothing (ESCO requires an email address); on failure it prints the manual download steps.
- `scripts/inspect_esco.py`: reads all CSVs, prints headers, row counts, samples, empty-value counts, value distributions, duplicate checks, referential-integrity checks and a structural analysis of the skill-skill graph. Writes `data/inspection_report.txt` (gitignored: it contains raw ESCO rows).
- `docs/decisions/ADR-003-esco-version.md`: ESCO v1.2.1, English, CSV.
- `CLAUDE.md`: short session-start instructions and working rules for the coding agent.
- `PROJECT_PLAN.md` section 4: "TO VERIFY" values replaced by real values.

### How It Works
`download_esco.py`
1. `REQUIRED_FILES` maps each logical file name (e.g. `skills`) to the columns we need.
2. `csv_path()` adds the language suffix: `skills` -> `data/skills_en.csv`.
3. `verify_files()` checks that each file exists and reads only its first row (the header) to check the columns. It returns a list of problems; an empty list means OK.
4. Exit code 0 or 1, so the script can also be used in automation.

`inspect_esco.py` (imports the constants and `verify_files()` from `download_esco.py`, so the file list lives in one place)
1. Runs `verify_files()` first and stops if files are missing.
2. **Overview:** every CSV in `data/` with size, row count and headers.
3. **Per required file:** 5 sample rows (key columns, long text truncated), empty values per column, distributions of categorical columns (`conceptType`, `skillType`, `reuseLevel`, `relationType`, `status`, `broaderType`). For node files: duplicate `conceptUri` detection, including *which columns differ* between duplicate copies.
4. **Occupation-skill relations:** essential/optional split, coverage, skills per occupation, duplicate pairs, referential integrity.
5. **Skill-skill relations:** relation types, type combinations, reciprocal edges (is it symmetric?), self-loops, coverage, in/out-degree, connected components (union-find), referential integrity.
6. **Hierarchies and ISCO:** type combinations, multi-parent concepts, referential integrity, ISCO code levels.
7. **Self-checks:** every `report.check()` is PASS/FAIL; any FAIL gives exit code 1. This makes the script self-verifying, as the plan requires.

Rows are read with `csv.DictReader`, not by counting lines: ESCO fields such as `altLabels` and `description` contain newlines inside quotes, so counting lines would overcount. Files are opened with `utf-8-sig` to strip a byte-order mark if present. Only the standard library is used (no pandas), so the scripts run without a virtual environment.

### Key Files
- `scripts/download_esco.py`
- `scripts/inspect_esco.py`
- `data/inspection_report.txt` (local only, gitignored)
- `docs/decisions/ADR-003-esco-version.md`

### Code Explained
- **Union-find** (`connected_components`): each skill starts in its own set; each edge merges the sets of its two endpoints. `find()` follows parent pointers to the root and uses *path halving* (point each visited node to its grandparent) to keep the trees flat. The number of distinct roots at the end is the number of connected components. Runs in near-linear time.
- **Reciprocal edges:** for each edge (A, B) the script checks whether (B, A) is also in the edge set. A symmetric relation such as `skos:related` would show (almost) every edge in both directions.
- **Duplicate check:** rows are grouped by URI; for groups with more than one row, the script collects the columns whose values differ. The check passes only if that set is a subset of `{"modifiedDate"}`.

### Findings (real numbers from the inspection run)

**Row counts (required files)**

| File | Rows | Notes |
|---|---|---|
| `occupations_en.csv` | 3,043 | 3,039 distinct URIs (4 duplicated) |
| `skills_en.csv` | 13,960 | 13,939 distinct URIs (21 duplicated) |
| `occupationSkillRelations_en.csv` | 126,051 | 67,600 essential, 58,451 optional |
| `skillSkillRelations_en.csv` | 5,818 | 5,629 optional, 189 essential |
| `broaderRelationsSkillPillar_en.csv` | 20,819 | skill->group 13,723, skill->skill 6,460, group->group 636 |
| `broaderRelationsOccPillar_en.csv` | 3,648 | occ->ISCO 1,791, occ->occ 1,248, ISCO->ISCO 609 |
| `ISCOGroups_en.csv` | 619 | levels: 10 (1-digit), 43 (2), 130 (3), 436 (4) |
| `skillGroups_en.csv` | 640 | |

The package has 19 CSV files; the other 11 (collections, `conceptSchemes`, `dictionary`, `skillsHierarchy`, `greenShareOcc`) are not used by the import.

**Distributions**
- `skillType`: skill/competence 10,734, knowledge 3,221, empty 5.
- `reuseLevel`: sector-specific 6,667, cross-sector 3,788, occupation-specific 3,047, transversal 453, empty 5.
- Every occupation has at least one skill: min 7, median 37, mean 41.5, max 178 skills per occupation. 13,475 of 13,939 skills are used by at least one occupation.

**Skill-skill graph (risk #5)**
- The relation is **directed**: the bundled `dictionary_en.csv` maps `relationType` to `esco:relatedEssentialSkill` / `esco:relatedOptionalSkill` ("skill A needs / benefits from skill B"). Only 1 of 5,818 edges has its reverse; there is 1 self-loop.
- Mostly skill -> knowledge: 5,546 skill/competence -> knowledge, 223 skill -> skill, 49 knowledge -> knowledge.
- Coverage: 5,650 of 13,939 skills (40.5%) take part in at least one relation; 59.5% have none.
- Degree: out-degree median 1 (mean 1.55, max 20); in-degree median 2 (mean 2.98, max 25).
- Connectivity (undirected): 631 components; the largest has 2,724 skills (19.5% of all skills), the next ones 121, 45, 30; 247 components are isolated pairs.
- Conclusion: the skill-skill graph is **sparse and fragmented**. Using only these edges, most skills have no related skills, and a path between two random skills usually does not exist.

**Data quality**
- Duplicate URIs (4 occupations, 21 skills): the copies differ only in `modifiedDate`. Safe: the import keeps one node per URI (`MERGE`).
- 5 skills have an empty `skillType` and `reuseLevel`; 59 occupation-skill rows have an empty `skillType`.
- Referential integrity: 0 broken references in all relation and hierarchy files; every `occupation.iscoGroup` exists in `ISCOGroups`.
- 4,759 skills/groups have more than one broader concept (a poly-hierarchy, not a tree).

### Deviations From the Plan
| Plan said | Reality |
|---|---|
| File names `occupations.csv` etc. | Language suffix: `occupations_en.csv` etc. |
| `conceptType` values `OC`, `SK`, `OG`, `SG` | `Occupation`, `KnowledgeSkillCompetence`, `ISCOGroup`, `SkillGroup` |
| skillSkillRelations columns `skillUri`/`sourceConceptUri`, `relatedSkillUri`/`targetConceptUri` | `originalSkillUri`, `originalSkillType`, `relationType`, `relatedSkillType`, `relatedSkillUri` |
| Skill-skill relation type `related`, symmetric `skos:related` | `essential` / `optional`, directed |
| ISCOGroups column `iscoGroup` | `code` |
| Occupation hierarchy: occupation -> ISCO group only | Also 1,248 occupation -> occupation (narrower occupations) |
| ~13,939 skills, ~3,039 occupations | Confirmed as distinct URIs; row counts are slightly higher because of duplicates |

### Problems Met and Solutions
- **Duplicate URIs made the first run fail.** A plain "no duplicates" check failed for occupations and skills. Investigation showed that the copies differ only in `modifiedDate`. The check now verifies exactly that condition, so it still fails if a future release contains real conflicts.
- **Console encoding on Windows:** set `PYTHONIOENCODING=utf-8` if non-ASCII labels cause a `UnicodeEncodeError` in the terminal (the report file is always written as UTF-8).
- **Version not in the data:** the CSV files contain no version number; see ADR-003.

### How to Run / Test
From the repository root, with the ESCO CSVs in `data/`:
```bash
python scripts/download_esco.py   # exit 0 = files and columns OK
python scripts/inspect_esco.py    # writes data/inspection_report.txt, exit 0 = 16/16 checks pass
ruff check --config backend/pyproject.toml scripts/
```

### Student Check — 5 Questions

1. **What is ESCO and who publishes it? What is ISCO-08?**
   → ESCO (European Skills, Competences, Qualifications and Occupations) is the multilingual classification of occupations and skills published by the European Commission. ISCO-08 is the International Standard Classification of Occupations (2008 version) of the International Labour Organization. ESCO's occupation pillar hangs under the ISCO 4-digit groups: ESCO occupations sit at level 5 and below.

2. **How many occupations, skills, and relations does the dataset contain?**
   → v1.2.1: 3,039 occupations, 13,939 skills, 619 ISCO groups, 640 skill groups, 126,051 occupation-skill relations (67,600 essential / 58,451 optional), 5,818 skill-skill relations (5,629 optional / 189 essential), plus 20,819 skill-hierarchy rows and 3,648 occupation-hierarchy rows.

3. **What is the difference between a skill, a competence, and knowledge in ESCO?**
   → Knowledge is what you know (facts, theory: e.g. "theatre techniques"). A skill is the ability to apply knowledge to complete tasks. A competence is the proven ability to use knowledge and skills in work situations, with responsibility and autonomy. ESCO stores skill and competence together as `skillType = "skill/competence"` (10,734) and knowledge separately (3,221).

4. **What does `reuseLevel` mean and what are the possible values?**
   → How widely a skill can be reused across occupations: `transversal` (relevant to almost any job, 453), `cross-sector` (several sectors, 3,788), `sector-specific` (one sector, 6,667), `occupation-specific` (one or a few occupations, 3,047).

5. **What are the licence requirements for using this data?**
   → Free reuse under Commission Decision 2011/833/EU, including commercial use, on condition that the source is acknowledged ("This service uses the ESCO classification of the European Commission.") and that any modification of the data is indicated.
