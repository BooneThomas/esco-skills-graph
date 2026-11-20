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

---

## Phase 2 — Graph Modelling & Neo4j Import

### Decisions Made at the Start of This Phase
- **Student's choice after Phase 1: option D, simple form.**
  - ESCO skill-skill relations are imported with their real direction, as `RELATED_TO {relationType}`.
  - Co-occurrence over shared occupations is a second relatedness source. It is computed at query time and not stored.
  - The API gets `source=esco|cooccurrence|both`. The learning path uses both, with a fixed priority.
- **ADR-003:** version v1.2.1 confirmed by the student.
- **ADR-004:** co-occurrence with Jaccard ≥ 0.2 and ≥ 2 shared occupations. The thresholds come from the data.
- **ADR-005:** RELATED_TO keeps ESCO's direction; relatedness queries ignore the direction.
- **ADR-006:** Python driver with `UNWIND` batches of 1,000, `MERGE` on `uri`, fail loudly.
- **ADR renumbering:** the plan's later ADRs moved up by one (gap computation = ADR-007 … React = ADR-012), because ADR-004 is now co-occurrence.

### What Was Built
- `scripts/analyse_cooccurrence.py`: computes the co-occurrence distributions and the threshold grid. Report goes to `data/cooccurrence_report.txt` (gitignored).
- `scripts/import_neo4j.py`: idempotent import of 4 node labels and 4 relationship types.
- `scripts/verify_import.py`: 24 PASS/FAIL checks against the CSVs, plus sanity queries.
- `PROJECT_PLAN.md`:
  - section 4 (model, decisions, example queries, real counts);
  - section 5.3 (`source` parameter) and 5.5 (proximity object);
  - section 6.1 and 6.3 rewritten;
  - phase tasks for Phases 3 and 5;
  - risk #5 marked as resolved;
  - CI for `scripts/` added to Phase 7.
- `README.md`: real file names (`*_en.csv`) and the import commands.

### How It Works

**Co-occurrence analysis** (`analyse_cooccurrence.py`)
1. Builds two maps from `occupationSkillRelations_en.csv`: occupation → set of skills, and skill → set of occupations.
2. For each skill, it counts how often every other skill appears in the same occupations (a `Counter` over the skills of its occupations). This is exactly the Cypher pattern `(s)<-[:REQUIRES_SKILL]-(o)-[:REQUIRES_SKILL]->(other)`.
3. Jaccard = shared / (|O(a)| + |O(b)| − shared).
4. For each candidate threshold pair (minShared × minJaccard), it records how many skills get at least one result and how long the lists are.
5. It prints samples that compare ranking by raw count with ranking by Jaccard. Runs in about 7 s.

**Import** (`import_neo4j.py`)
1. `verify_files()` from Phase 1 checks that the files and columns are present.
2. `connect()` reads `NEO4J_URI_LOCAL` / `NEO4J_AUTH` (defaults from `.env.example`). `verify_connectivity()` fails fast if Neo4j is down.
3. **Schema:** 4 uniqueness constraints and 2 full-text indexes, all with `IF NOT EXISTS`, so a re-run is harmless.
4. **Nodes:**
   - Each CSV is read with `csv.DictReader`.
   - `dedupe_by_uri()` keeps the row with the latest `modifiedDate`.
   - `clean()` turns `''` into `None`.
   - Rows go in batches of 1,000 to `UNWIND $rows AS row MERGE (n:Label {uri: row.uri}) SET n += row`.
5. **Relationships:**
   - Each query matches both endpoints by uri (an index lookup through the constraint), then runs `MERGE (a)-[r:TYPE]->(b)`.
   - `SET r.relationType` follows where the relationship has one.
   - The hierarchy files contain mixed node types, so their rows are grouped per (start label, end label). Labels come from a fixed whitelist, because Cypher cannot take labels as parameters.
6. **Directions:**
   - `REQUIRES_SKILL`: occupation → skill.
   - `RELATED_TO`: original → related, as in ESCO.
   - `BROADER_THAN`: broad → narrow, so the CSV's `broaderUri` is the start node.
   - `PART_OF`: narrow → broad.
7. Prints timings per step and the final counts.

**Verification** (`verify_import.py`)
- Reuses the import's own loader functions to compute the expected counts. Expected relationship counts are the distinct (from, to) pairs.
- Checks constraints, indexes, duplicate relationships, empty-string properties, `relationType` values, and RELATED_TO direction. For the direction check it takes a CSV edge whose reverse is not in the CSV, and asserts forward = 1 and backward = 0.
- **Cross-check:** the co-occurrence Cypher query must give the same top result for "Python (computer programming)" as the Python analysis (C++, 46 shared, Jaccard 0.920). Two independent implementations agree.

### Key Files
- `scripts/analyse_cooccurrence.py`
- `scripts/import_neo4j.py`
- `scripts/verify_import.py`
- `docs/decisions/ADR-004-cooccurrence-relatedness.md`
- `docs/decisions/ADR-005-relationship-direction.md`
- `docs/decisions/ADR-006-import-strategy.md`

### Code Explained
- **`SET n += row`** copies all keys of the row map onto the node. Keys whose value is `None` are removed or not set. That is why the empty `skillType` of 5 skills becomes a missing property, not `''`.
- **`session.execute_write(lambda tx, b=batch: ...)`** runs one batch as a managed transaction. The driver retries it automatically on transient errors (e.g. a deadlock). The `b=batch` default argument binds the current batch to the lambda. Without it, every lambda would see the loop variable's last value (a classic Python closure trap, flagged by ruff rule B023).
- **`COUNT { (s)<-[:REQUIRES_SKILL]-() }`** is a Neo4j 5 count subquery. It returns the number of occupations of a skill. Neo4j can answer it from the node's relationship degree, without reading the relationships.
- **`count(*) AS shared` after the two-hop match:** each occupation produces exactly one path from s to other, so the row count equals the number of shared occupations. This holds because each (occupation, skill) pair has exactly one relationship (verified: 0 duplicates).

### Co-occurrence Analysis — Real Distribution
- Occupations per skill: min 1, p25 2, median 4, p75 9, p90 20, p99 104, max 340.
- Most generic skills:

  | Skill | Occupations |
  |---|---|
  | use different communication channels | 340 |
  | create solutions to problems | 339 |
  | manage staff | 334 |
  | keep records of work progress | 321 |
  | manage budgets | 319 |
  | have computer literacy | 318 |

- 1,369,202 skill pairs share at least one occupation. Shared occupations per pair:

  | Shared | Pairs |
  |---|---|
  | 1 | 854,027 |
  | 2 | 249,228 |
  | 3 | 100,939 |
  | 4–5 | 81,170 |
  | 6–10 | 51,823 |
  | >10 | 32,015 |

- Jaccard per pair:

  | Jaccard | Pairs |
  |---|---|
  | 0.0–0.1 | 1,048,280 |
  | 0.1–0.2 | 177,421 |
  | 0.2–0.3 | 71,389 |
  | 0.3–0.4 | 28,529 |
  | 0.4–0.5 | 9,504 |
  | 0.5–0.6 | 16,980 |
  | 0.6–0.7 | 4,947 |
  | 0.7–0.8 | 1,606 |
  | 0.8–0.9 | 1,309 |
  | 0.9–1.0 | 9,237 |

- Threshold grid (extract; full table in ADR-004): minShared 2 + minJaccard 0.2 gives 9,890 skills (71.0%) at least one co-occurring skill, with median 13, p90 38 and max 87.
- Chosen: **shared ≥ 2 and Jaccard ≥ 0.2**. The reasoning is in ADR-004.

### Import Results (real)

| Step | Rows | First run |
|---|---|---|
| Occupation | 3,039 | 2.9 s |
| Skill | 13,939 | 2.3 s |
| ISCOGroup | 619 | 0.2 s |
| SkillGroup | 640 | 0.2 s |
| (Occupation)-[:REQUIRES_SKILL]->(Skill) | 126,051 | 11.4 s |
| (Skill)-[:RELATED_TO]->(Skill) | 5,818 | 0.6 s |
| (Skill)-[:BROADER_THAN]->(Skill) | 6,460 | 0.6 s |
| (SkillGroup)-[:BROADER_THAN]->(Skill) | 13,723 | 0.8 s |
| (SkillGroup)-[:BROADER_THAN]->(SkillGroup) | 636 | 0.1 s |
| (ISCOGroup)-[:PART_OF]->(ISCOGroup) | 609 | 0.1 s |
| (Occupation)-[:PART_OF]->(ISCOGroup) | 1,791 | 0.2 s |
| (Occupation)-[:PART_OF]->(Occupation) | 1,248 | 0.2 s |

- **Totals:**
  - 18,237 nodes and 156,336 relationships.
  - By type: REQUIRES_SKILL 126,051, BROADER_THAN 20,819, RELATED_TO 5,818, PART_OF 3,648.
  - The first run took 22.7 s.
- **Idempotency:** the second run took 11.6 s (nothing new to create), gave identical counts, and passed 24/24 checks.
- **Sanity queries:**
  - Skills without any relationship: 0.
  - Skills with ≥ 1 RELATED_TO: 5,650 (equal to the Phase 1 number).
  - Skills not required by any occupation: 464.
  - ESCO-related skills of "Python (computer programming)": only "use scripting programming", a good illustration of the sparsity.
  - Its top co-occurring skills: C++ (0.920), C# (0.918), Ruby (0.918), COBOL (0.898), Common Lisp (0.898).
  - The co-occurrence query took 293 ms on the first, uncached run. This is one measurement, not a benchmark.

### Problems Met and Solutions
- **README still listed the old file names** (`occupations.csv`) from before Phase 1. Fixed to `*_en.csv`.
- **`data/cooccurrence_report.txt` was not gitignored.** Added to `.gitignore`.
- **Closure in a loop:** the lambda in `write_batches` binds `batch` via a default argument (see Code Explained).

### How to Run / Test
```bash
docker compose up -d neo4j
pip install neo4j==5.27.0               # driver on the host, once
python scripts/analyse_cooccurrence.py  # optional: evidence for ADR-004 (~7 s)
python scripts/import_neo4j.py          # ~23 s first time; safe to re-run
python scripts/verify_import.py         # exit 0 = 24/24 checks
ruff check --config backend/pyproject.toml scripts/
```
Browse the graph at http://localhost:7474 (user `neo4j`, password from `NEO4J_AUTH`).

### Student Check — 5 Questions

1. **What is the difference between `CREATE` and `MERGE` in Cypher, and why do we use `MERGE`?**
   → `CREATE` always creates a new node or relationship. `MERGE` first looks for the exact pattern and creates it only if it is not found. We use `MERGE` so that the import is idempotent: a second run found every node and relationship and created nothing (counts unchanged, 24/24 checks).

2. **What is a uniqueness constraint in Neo4j, and what happens if you try to create a duplicate?**
   → A rule such as `REQUIRE s.uri IS UNIQUE` for the label Skill. A `CREATE` of a second Skill with the same uri fails with a constraint-violation error, and the transaction is rolled back. The constraint also creates an index, so `MERGE`/`MATCH` on uri is a fast index lookup instead of a scan over 13,939 skills.

3. **How many skills and occupations were actually imported? How many REQUIRES_SKILL relationships?**
   → 13,939 skills, 3,039 occupations, 619 ISCO groups, 640 skill groups. 126,051 REQUIRES_SKILL relationships (67,600 essential, 58,451 optional). In total 18,237 nodes and 156,336 relationships.

4. **Why do we store RELATED_TO in ESCO's direction but query it without one, and why is co-occurrence not stored?**
   → ESCO says "skill A needs/benefits from skill B": a directed statement. Storing it as-is keeps the data faithful and keeps the direction available for later. "Related skills" and the learning path ask "are these connected?", so they use `-[:RELATED_TO]-` without an arrow. Co-occurrence is not stored because it can be derived from REQUIRES_SKILL at query time. Storing it would add derived edges to keep in sync, and the database would no longer be pure ESCO data.

5. **What makes the import script idempotent, and why does that matter?**
   → `MERGE` on the unique uri for nodes, `MERGE` on the (start, type, end) pattern for relationships, `SET` for properties, and `IF NOT EXISTS` for the schema. It matters because a failed or interrupted import can simply be run again ("fail loudly, then re-run"), and a re-import of updated data never creates duplicates.

---

## Phase 3 — Backend API: Related Skills

### What Was Built
- `backend/app/database.py`: creates the one Neo4j driver and provides the `get_driver` dependency.
- `backend/app/models/skill.py`: Pydantic models (camelCase JSON) and the `RelatedSource` enum (`esco`, `cooccurrence`, `both`).
- `backend/app/services/skill_service.py`: search, lookup by URI, and related skills from both sources, plus the merge logic.
- `backend/app/routers/skills.py`:
  - `GET /api/v1/skills/search?q=&limit=`
  - `GET /api/v1/skills/{skill_uri}/related?source=&depth=&limit=`
- `backend/app/main.py`:
  - The driver is created in the lifespan and closed at shutdown.
  - The router is registered.
  - Errors use the standard format `{"detail", "status_code"}`.
- `backend/app/config.py`: `cooccurrence_min_shared = 2` and `cooccurrence_min_jaccard = 0.2` (ADR-004).
- Tests:
  - `tests/conftest.py`
  - `tests/test_skill_service.py` (unit)
  - `tests/test_routers/test_skills_router.py` (API)
  - `tests/integration/test_skills_integration.py` (real Neo4j)
- `pyproject.toml`: `integration` marker. `README.md`: endpoint examples and the test commands.

### How It Works — Data Flow of `GET /api/v1/skills/{uri}/related?source=both&depth=2`
1. **Routing:** the client sends the URI URL-encoded (`http%3A%2F%2F...`). Uvicorn decodes the path. The route uses `{skill_uri:path}`, so the parameter may contain slashes and the whole URI is captured before `/related`.
2. **Validation:** FastAPI validates the query parameters from the function signature.
   - `source` must be a `RelatedSource` value.
   - `depth` must be 1–4 and `limit` 1–200.
   - Invalid input gives 422 before any database call.
3. **Dependency injection:** `Depends(get_driver)` returns the driver that the lifespan stored on `app.state` at startup.
4. **Service** (`get_related_skills`):
   1. `get_skill_by_uri` runs a MATCH on the uri (an index lookup through the constraint). If nothing is found, it returns `None`, and the router answers 404.
   2. **`esco`:** a traversal over `-[:RELATED_TO*1..depth]-` without direction (ADR-005). For every skill reached it keeps `min(length(path))`, then sorts by distance and label.
   3. **`cooccurrence`:** the Jaccard query from ADR-004, with the thresholds taken from config.
   4. **`both`:** both queries, then `merge_related`:
      - ESCO results first;
      - then the co-occurrence-only results;
      - a skill found by both gets source `both` with both scores;
      - finally the list is cut to `limit`.
5. **Response:** the router builds `RelatedSkillsResponse`. FastAPI serialises it with camelCase aliases (`preferredLabel`, `sharedOccupations`).

### Key Files
- `backend/app/database.py`
- `backend/app/models/skill.py`
- `backend/app/services/skill_service.py`
- `backend/app/routers/skills.py`
- `backend/app/main.py`
- `backend/tests/conftest.py`
- `backend/tests/test_skill_service.py`
- `backend/tests/test_routers/test_skills_router.py`
- `backend/tests/integration/test_skills_integration.py`

### Code Explained
- **One driver, created in the lifespan.** The driver is a connection pool and is thread-safe. Creating it per request would be slow. `GraphDatabase.driver()` does not connect yet, so the API also starts while Neo4j is still booting.
- **Sync `def` endpoints.** The Neo4j driver we use is synchronous. FastAPI runs sync endpoints in a thread pool, so a waiting query does not block other requests. Using `async def` with a sync driver *would* block the event loop.
- **`driver.execute_query(..., routing_=RoutingControl.READ)`.** The simplest driver API in v5: it runs one query in a managed transaction (with retries) and returns the records. `READ` routing sends reads to a reader in a cluster; on our single instance it is simply correct intent.
- **The depth is in the query text.** Cypher does not accept parameters inside `*1..N`. The service formats the depth into the string, but only after checking that it is an `int` from 1 to 4 (a `ValueError` otherwise). User text never reaches the query string; everything else is a `$parameter`.
- **Full-text search.**
  - `build_fulltext_query` lowercases and escapes every word (Lucene special characters such as `+ - ( ) : *`), then builds `(word OR word*)` per word, joined with `AND`.
  - An exact word scores higher than a prefix match.
  - Ties are ordered by label length, so "Python (computer programming)" comes before longer labels.
  - Without escaping, `q=c++` would raise a Lucene parse error, which would become a 500.
- **`source=both` fetches the full co-occurrence list (limit 200).** Every ESCO result that also co-occurs must be recognised as "both". This stays cheap because, with the ADR-004 thresholds, no skill has more than 87 co-occurring skills (Phase 2 grid).
- **Error format.** The handler is registered on Starlette's `HTTPException`, the base class of FastAPI's. Our own 404 ("Skill ... not found") and an unknown route both return `{"detail": ..., "status_code": 404}`. 422 validation errors keep FastAPI's default format, which lists every invalid field; this is reviewed in Phase 7.
- **Tests without a database.**
  - **Unit tests:** a `FakeDriver` imitates `execute_query` and returns prepared rows per query keyword. It also records the queries, so tests can assert e.g. "source=esco never runs the co-occurrence query" and "the ADR-004 thresholds are passed".
  - **API tests:** the service functions are replaced with `monkeypatch`, and `get_driver` is overridden. These tests only check the HTTP layer.
  - **Integration tests:** they use a real driver. The session fixture skips them when Neo4j is unreachable or empty, so CI stays green.

### Results (real, ESCO v1.2.1)
- **Search:**
  - `q=python` → "Python (computer programming)".
  - `q=c++` → C#, C++, Objective-C, Microsoft Visual C++. Escaping works; the standard analyzer reduces "c++" to the token "c".
  - `q=manage mus` → "manage musical staff".
- **Related skills of "Python (computer programming)":**

  | source | depth | results |
  |---|---|---|
  | esco | 1 | 1 ("use scripting programming") |
  | esco | 2 | 5 |
  | esco | 4 | 23 |
  | cooccurrence | — | 78 (top: C++ 0.92, C# 0.918, Ruby 0.918) |
  | both | 2 | 80 |

  In `both`, "JavaScript" (distance 2, Jaccard 0.746, 44 shared) and "Ruby" are marked as found by both sources.
- **Timings:** median of 5 warm runs, local Docker, `limit=200`. These are indications, not the benchmark (that is Phase 6).
  - ESCO traversal, for the three skills with the most RELATED_TO edges (degree 25, 22, 20): 11–15 ms at depth 2, 3 and 4, with 33 to 85 results. There is no blow-up at depth 4, because the ESCO graph is sparse (risk #4 does not occur on this data).
  - Co-occurrence for the most generic skill ("use different communication channels", 340 occupations): 39 ms and **0 results**. Jaccard filters out every partner (see Limitations).
- **Docker:**
  - `docker compose up -d --build api`, then curl against `localhost:8000`, gives the same responses.
  - `/docs` responds 200.
  - Clicking through Swagger UI is left to the student.

### Limitations Found
- **Generic skills get no co-occurring skills.** That is intended by Jaccard (ADR-004), but a user who asks for skills related to "manage staff" gets only ESCO results. This is documented, not hidden.
- **Phase 6 note:** the ESCO RELATED_TO traversals are fast and small, even at depth 4. A benchmark on RELATED_TO alone will show small differences. The co-occurrence query (2 hops over 126,051 edges plus aggregation) is the heavier, more interesting candidate. To discuss when Phase 6 starts.

### Problems Met and Solutions
- **The first test run had 2 failures caused by the test fake itself:** the keyword `MATCH (s:Skill {uri` also occurs in the co-occurrence query, so the fake returned the wrong rows. The fix was a keyword unique to the lookup query (`RETURN s.uri AS uri`).
- **Unknown routes returned a 404 without `status_code`.** A handler on FastAPI's `HTTPException` does not catch Starlette's routing 404. The handler is now registered on Starlette's base class.

### How to Run / Test
```bash
cd backend
pytest tests/ -v                       # 39 passed with Neo4j up; without: 32 passed, 7 skipped
pytest tests/ --cov=app --cov-report=term-missing
ruff check app/ tests/ && ruff format --check app/ tests/
docker compose up -d --build api       # from repo root, then open http://localhost:8000/docs
```
Coverage after Phase 3: 91% (`skill_service.py` 98%, `routers/skills.py` 100%).

### Student Check — 5 Questions

1. **How does FastAPI's dependency injection work, and how do we use it for the Neo4j driver?**
   → A parameter declared as `driver: Driver = Depends(get_driver)` is filled in by FastAPI, which calls `get_driver(request)` for every request. `get_driver` returns the one driver that the lifespan created at startup and stored on `app.state`. In tests, `app.dependency_overrides[get_driver]` replaces it, so the router runs without a database.

2. **Walk through the data flow: a request hits `/api/v1/skills/{uri}/related` — what happens step by step?**
   → The URI arrives URL-encoded and is decoded. The `:path` route captures it, including its slashes. FastAPI validates `source`, `depth` and `limit` (422 if invalid). `get_driver` provides the driver. The service looks up the skill (404 if it is missing), then runs the ESCO traversal, the co-occurrence query, or both and merges them. The router wraps the result in `RelatedSkillsResponse`, which is serialised as camelCase JSON.

3. **What does `*1..2` mean in a Cypher path pattern?**
   → A variable-length relationship: follow between 1 and 2 relationships of that type. `(a)-[:RELATED_TO*1..2]-(b)` finds every b reachable in one or two RELATED_TO steps, in either direction because there is no arrow. With `min(length(path))` we keep the shortest distance per skill.

4. **Why do we use a full-text index instead of `CONTAINS` for search?**
   → `WHERE s.preferredLabel CONTAINS 'pyth'` has to check every one of the 13,939 skill labels. A full-text (Lucene) index has already split the labels into words, so it finds words and prefixes directly and ranks them by relevance. The cost is a query syntax with special characters, which we escape.

5. **What happens if the depth is set to 10? Why do we limit it to 4?**
   → The API returns 422 before any query runs, because `depth` has `le=4`. In the service, a value outside 1–4 raises a `ValueError` before it is put into the query text. The reason for the limit: the number of paths can grow exponentially with depth (risk #4), and relatedness becomes meaningless after a few hops. On ESCO's sparse graph, depth 4 still takes ~12 ms, but the limit protects against denser data and makes the API predictable.

---

## Phase 4 — Backend API: Skill Gap

### What Was Built
- `backend/app/models/base.py`: `ApiModel` (camelCase JSON). It has its own file, so `skill.py` and `occupation.py` can import each other's models without a circular import.
- `backend/app/models/occupation.py`: `OccupationBase`, `OccupationSummary` (with `iscoGroup`), `OccupationSearchResponse`.
- `backend/app/models/skill.py`, extended with:
  - `SkillGapRequest` (max 500 URIs)
  - `SkillsByRelation`
  - `CoverageStats` (percentages can be `null`)
  - `SkillGapResponse`
- `backend/app/services/occupation_service.py`: occupation search (full-text), lookup by URI, required skills.
- `backend/app/services/gap_service.py`:
  - existence check for the current skills;
  - `partition_skills` (the set logic) and `percentage`;
  - `compute_skill_gap` (orchestration).
- `backend/app/services/errors.py`: `NotFoundError`.
- Refactors, so the code is not duplicated:
  - `build_fulltext_query` moved to `services/fulltext.py`, shared by skill and occupation search;
  - the read helper moved to `app.database.read`, used by all services.
- Routers:
  - `routers/occupations.py`: `GET /api/v1/occupations/search`;
  - `routers/skill_gap.py`: `POST /api/v1/skill-gap`.
- Tests:
  - `tests/fakes.py`: the shared FakeDriver. It can now also compute rows from the query parameters.
  - `tests/test_gap_service.py`
  - `tests/test_routers/test_skill_gap_router.py`
  - `tests/integration/test_gap_integration.py`
- `docs/decisions/ADR-007-gap-computation-python-vs-cypher.md`.

### How It Works — `POST /api/v1/skill-gap`
1. **Body validation.** FastAPI parses the JSON into `SkillGapRequest`. Both `occupationUri` (camelCase) and `occupation_uri` are accepted. A missing or empty occupation, a non-list or more than 500 URIs give a 422.
2. **Occupation check.** `get_occupation_by_uri` runs a MATCH on the uri (an index lookup). If nothing is found, `NotFoundError` is raised and the router returns a 404.
3. **Deduplication.** `list(dict.fromkeys(uris))` removes duplicate URIs and keeps their order (dicts keep insertion order).
4. **Existence check.** One query `UNWIND $uris AS uri MATCH (s:Skill {uri: uri}) RETURN s.uri` checks the whole list. URIs that are not returned are unknown; the router returns a 404 that lists them.
5. **Required skills.** One query returns `(uri, preferredLabel, relationType)` for every `REQUIRES_SKILL` relationship of the occupation, sorted by label.
6. **Set logic in Python** (`partition_skills`): for every required skill, membership in `set(current)` decides covered or missing, under its relationType. Totals, counts and percentages follow from the list lengths.
7. **Response.** The router returns `SkillGapResponse` as camelCase JSON.

### Code Explained
- **Why POST and not GET?** The input is a list of up to 500 URIs. In a query string that becomes very long, and every URI has to be URL-encoded. The request does not change server state; POST is used only to carry a body. This is a common, documented exception to "POST = create".
- **Domain error vs HTTP error.** The services raise `NotFoundError`; only the router knows HTTP. That way Phase 5 can call `compute_skill_gap` directly, and the unit tests need no FastAPI.
- **`percentage(covered, total)`** returns `round(100 * covered / total, 1)`, or `None` when `total == 0`. The `null` is a deliberate choice, explained in ADR-007.
- **FakeDriver with a callable.** The existence query depends on its input, so the fake can map a keyword to a function `params -> rows`. That lets us test "only existing URIs come back" without Neo4j.

### Results (real, ESCO v1.2.1)
- **Data check before coding:** all 3,039 occupations have essential skills; **182 have no optional skills**. This led to the `null` percentage.
- **"software developer"** (ISCO 2512) requires 24 essential and 84 optional skills.
  - With 3 of its essential skills plus Python: 12.5% essential and 1.2% optional coverage.
  - Covered optional: "Python (computer programming)".
  - Python sent twice is counted once.
- **Occupation without optional skills** ("rental service representative in other machinery, equipment and tangible goods"): `optionalTotal 0`, `optionalPercentage null`.
- **Search:**
  - `q=software dev`: software developer, cloud software developer, embedded systems software developer, …
  - `q=software`: "software tester" and "software analyst" come first. With only the word "software", all matches score the same, and shorter labels win the tie.
- **Errors:**
  - unknown occupation → 404 `"Occupation with URI 'http://x/occ' not found"`;
  - unknown skill → 404 `"Skill URI(s) not found: http://x/a"`;
  - missing `occupationUri` → 422;
  - `GET /skill-gap` → 405.
- **Docker:** the rebuilt API container gives the same response via curl.

### Problems Met and Solutions
- **Circular import risk:** `SkillGapResponse` (in `skill.py`) needs `OccupationBase`, and `occupation.py` needed `ApiModel` from `skill.py`. Moving `ApiModel` to `models/base.py` solved it.
- **PowerShell and JSON:** piping a JSON string to curl in Windows PowerShell 5.1 added a UTF-8 byte-order mark, which broke the request. This is not an API problem. The README now advises Swagger UI or a JSON file instead.

### How to Run / Test
```bash
cd backend
pytest tests/ -v                      # 69 passed with Neo4j; without: 57 passed, 12 skipped
pytest tests/ --cov=app               # coverage 95%
ruff check app/ tests/ && ruff format --check app/ tests/
docker compose up -d --build api      # then try POST /api/v1/skill-gap in http://localhost:8000/docs
```

### Student Check — 5 Questions

1. **Why is the skill gap endpoint POST instead of GET?**
   → The input is a list of up to 500 skill URIs. In a URL that would be very long and full of `%2F` encodings, and URLs have practical length limits. A JSON body is cleaner and is validated by a Pydantic model. Nothing is created or changed on the server; POST is only the vehicle for the body.

2. **Why do we compute the set difference in Python rather than Cypher?**
   → Clarity and testability. Cypher fetches the required skills (at most 178 per occupation). Python does `required ∩ current` and `required − current` with a `set` in about 20 lines. Those lines are unit-tested without a database: no skills, all skills, extra skills, 0 optional. One big Cypher query would save a round trip, but would be hard to read and could only be tested against Neo4j (ADR-007).

3. **What is the difference between essential and optional skills in ESCO?**
   → Essential skills are always needed to do the occupation, whatever the context. Optional skills may be needed depending on the employer, sector or specialisation. For "software developer" that is 24 essential and 84 optional skills. 182 occupations have no optional skills at all.

4. **How do you validate a list of URIs in the request body using Pydantic?**
   → `current_skill_uris: list[str] = Field(default_factory=list, max_length=500)` in `SkillGapRequest`. Pydantic checks that the value is a list, that each element is a string, and that there are at most 500 elements; otherwise FastAPI answers 422. Pydantic cannot know whether a URI *exists*: that is checked against the database in the service (one `UNWIND` query).

5. **What happens if a user sends a skill URI that doesn't exist in the database?**
   → The service finds it in the existence check and raises `NotFoundError`. The router returns a 404 with `{"detail": "Skill URI(s) not found: <uri>", "status_code": 404}`. We do not ignore it silently, because a typo would then make the person look less skilled without any warning (ADR-007).

---

## Phase 5 — Backend API: Learning Path

### What Was Built
- `backend/app/models/skill.py`, extended with:
  - `LearningPathRequest` (= `SkillGapRequest`)
  - `ProximitySource` (`esco`, `cooccurrence`, `none`)
  - `Proximity`
  - `LearningPathItem`
  - `LearningPathResponse` (with `count`)
- `backend/app/services/path_service.py`:
  - tier-1 and tier-2 queries (batched);
  - `best_per_missing`, `make_item`, `sort_key`, `rank`;
  - `compute_learning_path`.
- `backend/app/routers/learning_path.py`: `POST /api/v1/learning-path`.
- Tests:
  - `tests/test_path_service.py` (unit)
  - `tests/test_routers/test_learning_path_router.py` (API)
  - `tests/integration/test_path_integration.py`
- `docs/decisions/ADR-008-proximity-metric.md`.
- `PROJECT_PLAN.md`:
  - section 6.3: batched queries, reason texts, complexity with measurements;
  - section 5.5: `sharedOccupations`, `count`;
  - Phase 5 student questions adapted (no `shortestPath`).

### How It Works — `POST /api/v1/learning-path`
1. **Skill gap first.** `compute_skill_gap` (Phase 4) is reused. It validates the occupation and the skill URIs (404 if unknown) and gives the missing skills per relationType.
2. **No current skills or nothing missing?** Then no proximity query runs:
   - every missing skill gets `source: "none"`, with the reason "no current skills given…";
   - or the path is simply empty.
3. **Tier 1 (ESCO), one query for all missing skills:**
   - `UNWIND $missingUris` with `MATCH path = (missing)-[:RELATED_TO*1..2]-(current) WHERE current.uri IN $currentUris`, returning `min(length(path))` per (missing, current) pair.
   - `best_per_missing` keeps, per missing skill, the current skill with the fewest hops (label as tie-breaker).
4. **Tier 2 (co-occurrence), only for the missing skills that tier 1 did not place:** the ADR-004 Jaccard query restricted to the current skills. `best_per_missing` keeps the highest Jaccard (then most shared occupations, then label).
5. **Items.** `make_item` fills in `proximity`, `closestCurrentSkill` and a readable `reason`, using the ESCO result if there is one, otherwise co-occurrence, otherwise none.
6. **Ranking.** `sort_key` = (essential 0 / optional 1, tier 0/1/2, hops or −Jaccard, label). After sorting, `rank` numbers the items from 1.

### Code Explained
- **Why `*1..2` with `min(length(path))` and no `shortestPath`?** With a maximum of 2 hops on a sparse graph, enumerating all paths is cheap. `min(length(path))` per (missing, current) pair is then exactly the shortest distance. It is the same pattern as "related skills" (one concept less to explain), and it needs no subquery syntax that differs between Neo4j 5 versions. We run Neo4j 5.26.33 (checked with `dbms.components()`), but the Docker tag `5-community` is not pinned.
- **Batching.** Both queries receive the whole list (`UNWIND $missingUris`), so the number of queries does not depend on M. The plan's first sketch used one `shortestPath` query per missing skill: for the largest occupation that is up to 356 round trips.
- **`-r["jaccard"]` in the sort key.** Python sorts ascending. Negating the Jaccard puts the highest similarity first, without a separate `reverse=True` that would also reverse the other criteria.
- **`model_copy(update={"rank": i})`.** Pydantic models are treated as values: a copy with the rank filled in, instead of mutating the item while it is being sorted.

### Results (real, ESCO v1.2.1, local Docker, warm)
- **Profile:** Python, JavaScript, SQL and "computer programming" → target "software developer" (24 essential + 84 optional).
  - 104 missing skills in **229 ms**.

  | | ESCO | co-occurrence | none |
  |---|---|---|---|
  | Essential | 0 | 12 | 11 |
  | Optional | 13 | 56 | 12 |

  - Top 3: "utilise computer-aided software engineering tools" (co-occurrence with computer programming, Jaccard 0.328), "ICT debugging tools" (with JavaScript, 0.323), "use an application-specific interface" (with Python, 0.306).
  - Honest observation: **no essential skill is within 2 ESCO hops** of this profile. Without co-occurrence (option A), 23 of the 23 essential skills would have had no proximity at all.
- **Profile with only Python:**
  - Rank 1 is "computer programming", 2 hops from Python via ESCO relations.
  - Ranks 2–3 come from co-occurrence.
- **Empty profile:** all 108 skills get "none", essential first and then alphabetical (26 ms). No proximity queries run.
- **Largest occupation** ("specialised doctor", 178 skills), profile of the 10 most generic skills that it does not require:
  - **228 ms**.
  - All 178 skills get "none": generic skills have a low Jaccard with everything (ADR-004) and few ESCO relations. This is documented in ADR-008 as a limitation.
- **Docker:** the rebuilt API gives the same ranking via curl.

### Problems Met and Solutions
- **Misleading reason with an empty profile:** the first version said "no … co-occurrence with your current skills" while there were none. There is now a separate reason: "no current skills given, so no proximity can be computed".

### How to Run / Test
```bash
cd backend
pytest tests/ -v                      # 85 passed with Neo4j; without: 69 passed, 16 skipped
pytest tests/ --cov=app               # coverage 96% (path_service.py 100%)
ruff check app/ tests/ && ruff format --check app/ tests/
docker compose up -d --build api      # then POST /api/v1/learning-path in http://localhost:8000/docs
```

### Student Check — 5 Questions

1. **How do we find the closest current skill for every missing skill in only two queries, and why is `min(length(path))` over `*1..2` enough (no `shortestPath`)?**
   → `UNWIND $missingUris` turns the list into rows, and each row matches the paths of 1–2 RELATED_TO hops (both directions) that end in one of the current skills. `min(length(path))` per (missing, current) pair is the shortest distance, because with a maximum of 2 hops all paths can be enumerated cheaply on the sparse graph. Python then keeps the best current skill per missing skill. Tier 2 does the same with the Jaccard query, only for the skills that tier 1 did not place.

2. **What is the cost of the learning path, in number of queries and in graph work, for M missing skills and C current skills?**
   → Queries: always 3 for the skill gap plus at most 2 for proximity, whatever M or C. Graph work:
   - Tier 1 explores at most 2 hops around each of the M skills; the ESCO graph is sparse (median degree about 1–2).
   - Tier 2 walks, per missing skill, its occupations and their skills, and keeps only the C current ones.
   - Python then sorts M items: O(M log M).

   Measured: 104 missing skills in 229 ms, and 178 in 228 ms.

3. **Why do we prioritise essential skills over optional skills in the learning path?**
   → Without its essential skills you cannot do the occupation; optional skills depend on the employer or specialisation. That is why the ranking first sorts on essential/optional, and only then on proximity. An essential skill with no connection still comes before an optional skill that is 1 hop away. That is intended, and documented in ADR-008.

4. **Why are ESCO paths (≤ 2 hops) ranked before co-occurrence, and why are hops and Jaccard never compared directly?**
   → An ESCO relation is an explicit statement by experts that the skills belong together; co-occurrence is a statistical signal ("used in the same jobs"). After 2 hops the ESCO link becomes indirect, so longer paths are not used. Hops (fewer = closer) and Jaccard (0–1, higher = closer) are different units. Comparing them would need an arbitrary weight. Tiers avoid that: the source decides the tier, and each score only orders items within its own tier.

5. **What are the limitations of using graph proximity as a proxy for "learning difficulty"?**
   → Graph closeness says nothing about how hard a skill is, how long it takes to learn, or what has to be learned first. The ranking is a flat list, not a prerequisite order. It depends entirely on the ESCO data (sparse relations) and on the co-occurrence thresholds. Generic skills give no proximity at all: a profile of only generic skills gets "none" for everything. It is a heuristic for "where to start", not a curriculum.

---

## Phase 6 — PostgreSQL Benchmark

### Decisions at the Start (explained to the student before building)
- **Benchmarks:** the student's choice. Co-occurrence is the main benchmark, RELATED_TO depth 1–4 the secondary one. The skill-gap query from the plan is dropped (a 1-hop lookup, not a traversal).
- **Starting skills:** stratified by size (3 per stratum, seed 42) instead of "10 random skills", because the cost depends on the skill's size.
- **"Cold"** = the first execution after restarting both containers, in 3 rounds. It is not fully cold, because the OS cache of the Docker VM survives (see Limitations).
- **No `mem_limit`:** the Docker infrastructure stays unchanged. Both datasets fit in memory; the configurations are recorded.
- **Same queries:** the Cypher is imported unchanged from the API, so we measure what the application runs.

### What Was Built
- `scripts/import_postgres.py`:
  - builds the 4 benchmark tables from the **same loader functions** as the Neo4j import;
  - loads them with `COPY`, then creates the indexes and runs `VACUUM ANALYZE`;
  - compares the counts with the CSVs and with Neo4j (exit 1 on a mismatch);
  - is idempotent (`DROP` + `CREATE`).
- `scripts/benchmark_queries.py`: the API's Cypher (imported) and the equivalent SQL.
- `scripts/run_benchmark.py`: the harness. It selects the cases, checks correctness, measures warm and cold, computes the statistics and writes JSON/CSV. `--quick` is the harness test.
- `benchmark/results/benchmark_results.json` (with all raw samples) and `.csv` (summary per stratum).
- `docs/BENCHMARK.md` (full analysis) and `docs/decisions/ADR-009-benchmark-methodology.md`.
- `PROJECT_PLAN.md` section 7: queries, schema/indexes, fairness rules and outcome updated to what was actually done.

### How It Works
1. **Import:** `table_rows()` calls `load_nodes()` / `load_relationships()` from `import_neo4j.py`, so PostgreSQL gets exactly the same cleaned rows. `COPY ... FROM STDIN (FORMAT csv)` streams them from an in-memory CSV buffer. Everything happens in one transaction; `VACUUM ANALYZE` runs afterwards, outside the transaction.
2. **Case selection:**
   - Occupations per skill and the RELATED_TO edges are read from PostgreSQL.
   - The largest component is found with a depth-first search.
   - `random.Random(42).sample` picks 3 skills per stratum from the sorted candidates.
3. **Correctness check:** every case runs once on each database. The rows are normalised (floats rounded to 9 decimals) and compared as **ordered lists**. A mismatch, or a result that reaches the `LIMIT`, stops the script.
4. **Warm:**
   - 10 discarded runs per database;
   - then 100 measured runs, alternating which database goes first, so slow drift on the laptop affects both equally;
   - `time.perf_counter()` around "send the query + fetch all rows".
5. **Cold:** `docker compose restart neo4j postgres`, then wait until both answer. The connections are opened and tested with `RETURN 1` / `SELECT 1` first, so connection set-up is not counted. Then every case is timed once. 3 rounds, with the order rotated per round.
6. **Statistics:** median, p95 (`statistics.quantiles(..., n=100, method="inclusive")[94]`), min, max and mean, per skill and pooled per stratum.

### Code Explained
- **The fair SQL (the most important lesson of this phase).**
  - The first SQL version ended with `JOIN skills s ON s.uri = w.uri`. PostgreSQL's planner cannot estimate the size of a recursive CTE: it guessed about 50,000 rows for 41 real ones. It therefore chose a sequential scan + hash join over all 13,939 skills, a fixed ~10 ms.
  - Rewritten version: first `GROUP BY` in a subquery, then the label via a scalar subquery per result row (a primary-key lookup).
  - Same rows. Measured on RELATED_TO: 2.5–5.2 ms instead of 11.5–13.8 ms (2.6–4.6× faster).
  - The same rewrite for co-occurrence: equal for small skills, up to 33% faster for large skills.
  - Without this check, the benchmark would have unfairly handicapped PostgreSQL.
- **`edges AS NOT MATERIALIZED`.** By default PostgreSQL 12+ materialises a CTE that is referenced more than once into a temporary result without indexes. `NOT MATERIALIZED` inlines it, so the recursive join uses the primary key (source) and `idx_ssr_target_source` (target). `EXPLAIN ANALYZE` confirmed index-only scans.
- **Covering indexes.** `(skill_uri, occupation_uri)` contains every column the co-occurrence lookups need, so PostgreSQL never has to read the table rows (index-only scan). `VACUUM` fills the visibility map that makes this possible.

### Results (real; full tables in docs/BENCHMARK.md)
- **Correctness:** 45/45 cases identical (9 co-occurrence + 9 skills × 4 depths).
- **Warm medians (ms):**

  | Benchmark | Stratum | Neo4j | PostgreSQL | Faster |
  |---|---|---|---|---|
  | co-occurrence | large | 18.92 | 23.51 | Neo4j, 1.24× |
  | co-occurrence | medium | 8.68 | 6.81 | PostgreSQL |
  | co-occurrence | small | 6.70 | 3.42 | PostgreSQL |
  | RELATED_TO depth 1–4 | all strata | 5.02–9.00 | 2.75–5.55 | PostgreSQL, ratio 0.51–0.67 |

- **Warm p95, co-occurrence large:** Neo4j 28.42 ms, PostgreSQL 36.82 ms.
- **Cold:**
  - Neo4j's first query after a restart took 0.2–1.7 s; later first executions took a few hundred ms per new query text.
  - PostgreSQL's cold medians were 2.95–45.59 ms.
- **Fixed cost of an empty query (median):** Neo4j `execute_query` 4.45 ms, `session.run` 2.68 ms, PostgreSQL 1.12 ms.
- **Repeat run (warm):** medians within about ±20%; same winner in 15/15 comparisons; co-occurrence/large ratio 1.21.
- **Hypothesis from the plan** ("Neo4j faster from depth 2–3"): **not confirmed.** ESCO's RELATED_TO graph is sparse (at most 85 rows at depth 4); the gap is mostly the fixed per-query cost.

### Conclusions (see ADR-009)
- **PostgreSQL** is better for shallow, sparse and small queries, and for cold starts.
- **Neo4j** is better where the graph work grows with the neighbourhood: co-occurrence for large skills. It also needs much shorter queries (11 vs 29 lines) with no planner trap.
- **For this project at this size,** both are fast enough (< 25 ms median warm). The choice of Neo4j rests on expressiveness and the co-occurrence workload, not on general speed.

### Problems Met and Solutions
- **The first SQL was unfairly slow** (planner misestimate on the recursive CTE). It was rewritten, verified identical, and documented (see Code Explained).
- **`Select-Object -First 2` in PowerShell** closed the pipe and gave exit code −1 during a check run. This was not a benchmark error; the correctness line had already printed.
- **Duration estimate:** the full run took a few minutes, not the 10–15 minutes first estimated. The docstring and README were corrected.

### How to Run / Test
```bash
docker compose up -d neo4j postgres
python scripts/import_postgres.py         # counts: [OK] x4, ~15 s
python scripts/run_benchmark.py --quick   # harness test: 15 cases, 2 warm-ups + 5 runs, no cold
python scripts/run_benchmark.py           # full run -> benchmark/results/
ruff check --config backend/pyproject.toml scripts/
```

### Student Check — 5 Questions

1. **What is a recursive CTE and how does it simulate graph traversal in SQL?**
   → A CTE that refers to itself: `WITH RECURSIVE walk AS (base UNION recursive)`. The base part gives the direct neighbours of the start skill (depth 1). The recursive part joins the previous level with the edge table again (depth + 1), until `depth < N` stops it. `UNION` removes duplicate (skill, depth) rows; at the end, `min(depth)` per skill gives the shortest distance. Each level is one extra join; a graph database instead follows stored relationship pointers.

2. **Why do we warm up the database before measuring, and what did the cold measurement show?**
   → The first runs pay one-off costs: data has to be read into the cache, the query plan has to be compiled, and the JVM still has to optimise its code. Warm-up runs remove those costs, so we measure the steady state. The cold measurement shows that cost separately: Neo4j's first query after a restart took 0.2–1.7 s, while PostgreSQL stayed under 46 ms (median). That matters for, e.g., serverless deployments.

3. **At what depth did Neo4j become faster than PostgreSQL in your results? Why?**
   → At none. PostgreSQL was 1.5–2× faster at every RELATED_TO depth from 1 to 4. The ESCO RELATED_TO graph is sparse (at most 85 results at depth 4), so the recursive CTE stays small. The gap is mostly the fixed cost per query: 4.45 ms for Neo4j's `execute_query` against 1.12 ms for PostgreSQL. Neo4j did win the heavy co-occurrence query for large skills (1.24×), where the work grows with the neighbourhood.

4. **What are the limitations of this benchmark? What would make it more rigorous?**
   → One laptop with Docker Desktop on Windows, one client without concurrency, 9 skills per benchmark, a small dataset, default configurations, TEXT keys in PostgreSQL, and a "cold" that keeps the OS cache. It would be more rigorous with dedicated hardware, concurrent clients, tuned configurations, integer keys, more skills, larger or denser graphs, and server-side timings next to client-side ones.

5. **In what scenario would you choose PostgreSQL over Neo4j for a graph-like workload?**
   → When the traversals are shallow or the graph is sparse (as with ESCO's RELATED_TO, where PostgreSQL was faster at every depth), when many small latency-sensitive queries dominate, when cold starts matter, or when the data already lives in PostgreSQL and one database is simpler to operate. Neo4j pays off when the work per query grows with the neighbourhood, or when path queries become hard to write and plan in SQL.

---

## Phase 7 — Backend Hardening

### Decisions at the Start (told to the student before building)
- **Max current skills stays 500, not the plan's 50.** An occupation requires up to 178 skills; ADR-007 already chose 500. The plan was corrected.
- **No Testcontainers** (it would be a new library): the plan's other option instead, a Compose test profile plus a CI service container with a small hand-made graph (ADR-010).
- **`session.run`:** this loses the automatic retry; that trade-off is in ADR-011. The frontend ADRs in the plan were renumbered to 012/013.
- **The Phase 6 benchmark table stays** (it was measured with `execute_query`); a separate A/B addendum was added.
- **Only Neo4j is pinned.** The `postgres:16.16-alpine` tag turned out to be a different image build (different image ID) than the `16-alpine` image that was benchmarked, so PostgreSQL was left unchanged. The extra pulled image was removed.

### What Was Built
- **`app/database.py`:** `read()` now uses `session.run` (an auto-commit transaction) instead of `execute_query`.
- **`app/main.py`:**
  - one error format for 404, 405, 422 (with an `errors` list), 503 (Neo4j unreachable) and 500 (logged with traceback, no internals in the response);
  - a request-logging middleware;
  - a key=value log format.
- **`app/models/base.py`:** `SkillUri` / `OccupationUri` (ESCO prefix, at most 200 characters). They are used in the request bodies and, via `SkillUriPath`, in the URL path.
- **`GET /api/v1/skills/{uri}/neighbourhood`** (plan 5.6): `get_neighbourhood()` plus the `GraphNode` / `GraphEdge` / `NeighbourhoodResponse` models.
- **`docker-compose.yml`:**
  - Neo4j pinned to `neo4j:5.26.33-community` (same image ID as the old `5-community`);
  - a new `neo4j-test` service (profile `test`, port 7688, no volume).
- **`.github/workflows/ci.yml`:**
  - a Neo4j service container;
  - ruff on `scripts/`;
  - `--cov-fail-under=80`;
  - `-rs`, which shows why tests were skipped.
- **Tests:**
  - `tests/graph_fixture/` (end-to-end on a hand-made graph, 12 tests);
  - `tests/test_routers/test_errors_and_validation.py`;
  - `tests/test_occupation_service.py`;
  - neighbourhood tests;
  - `tests/fakes.py` updated for `session().run()`;
  - the ESCO-data fixture now skips when there are fewer than 13,000 skills.
- **`scripts/run_benchmark.py`:** a `--neo4j-call` option (`execute_query` | `session_run`).
- **Docs:**
  - ADR-010 and ADR-011;
  - BENCHMARK.md §9 (A/B addendum), with `benchmark/results/phase7_ab_*.csv`;
  - PLAN sections 5 (error table, 5.6) and Phase 7;
  - README (test layers, logs and errors, all environment variables, neighbourhood example);
  - GLOSSARY.

### How It Works
- **Validation order:**
  1. Pydantic / Query / Path constraints. A bad format gives 422, before any database query.
  2. The service checks whether the resource exists (404 if not).
  3. Unexpected database problems: `ServiceUnavailable` / `SessionExpired` give 503; any other exception gives 500.
- **Error handlers:** FastAPI picks the handler that matches the exception class. `RequestValidationError` is turned into one readable `detail` line ("Invalid request: query.depth: Input should be less than or equal to 4") plus a list of `{field, message}`. The 500 handler logs the full traceback with `logger.exception`, but answers only "Internal server error".
- **Request logging:** `@app.middleware("http")` measures `time.perf_counter()` around `call_next` and logs `request method=… path=… status=… duration_ms=…`. Query strings are not logged.
- **Neighbourhood:**
  - Up to `limit` nodes: first the centre, then the ESCO-related skills (nearest first, the same query as `/related`), then the occupations requiring the centre (essential first).
  - Edges: the stored RELATED_TO edges between the selected skills (one `WHERE a.uri IN $uris AND b.uri IN $uris` query), plus REQUIRES_SKILL from the occupations to the centre.
  - 3–4 queries per request.
- **Fixture graph:**
  - The session fixture connects to `NEO4J_TEST_URI`.
  - It refuses databases with more than 100 skills.
  - It wipes the test database, creates the constraints and the full-text indexes, writes 7 skills, 4 occupations, 12 REQUIRES_SKILL and 4 RELATED_TO relationships, and waits for the indexes (`db.awaitIndexes`).
  - The `api` fixture overrides `get_driver`, so the real app (routers, services, Cypher) runs against it.

### Code Explained
- **Why validate the URI format AND check existence?** The format check is free and catches garbage (`"abc"`, the wrong concept type, whitespace, 300+ characters) with a precise 422. Existence can only be checked in the database (404). The two errors mean different things to a client: "your request is malformed" versus "that thing does not exist".
- **Hand-computable expectations:**
  - Skill A is required by 3 occupations and the generic skill G by 4; they share 3, so Jaccard = 3 / (3 + 4 − 3) = 0.75.
  - D shares only one occupation with anything, so nothing qualifies (shared ≥ 2).
  - These exact numbers came back from the real Cypher on the first run: the algorithm matches its documentation.
- **Skip vs fail:** a test that needs an unavailable database is skipped with a reason. That keeps CI meaningful: a red CI means broken code, not a missing database.
- **`raise_server_exceptions=False`:** by default `TestClient` re-raises server errors in the test. To test the 500 *response*, the test turns that off, the same way a real server behaves.

### Results (real)
- **Tests:**

  | Situation | Passed | Skipped | Coverage |
  |---|---|---|---|
  | Locally, both databases | 139 | 0 | 97% |
  | No database | 111 | 28 | 96% |
  | Simulated CI (test Neo4j only) | 123 | 16 (ESCO-data tests: "Neo4j has 7 skills") | — |

  - The fixture graph refused the dev database: "holds 13939 skills: refusing to wipe…". The dev database still has 13,939 skills.
  - ruff gives 0 issues for the backend and the scripts.
- **`session.run` vs `execute_query`:**
  - The read function on its own, warm, 300 runs:

    | Query | Before | After |
    |---|---|---|
    | Lookup | 3.01 ms | 1.72 ms |
    | Related, depth 2 | 3.04 ms | 2.32 ms |
    | Co-occurrence | 9.03 ms | 8.43 ms |

  - Benchmark A/B (back to back, same session): Neo4j medians 0.2–1.1 ms lower.
  - PostgreSQL's lead on RELATED_TO shrank to 1.0–1.3×.
  - Neo4j's lead on large co-occurrence: 1.48×.
  - **Caveat:** the whole machine was faster than during Phase 6 (PostgreSQL dropped too), so only the A/B pair is compared with each other.
- **Neighbourhood:**
  - "Python (computer programming)", depth 2, limit 20: 20 nodes, 19 edges.
  - The most generic skill, default limit 50: 50 nodes (skills and occupations).
- **Docker:**
  - The rebuilt API logs `level=INFO logger=app request method=GET … status=422 duration_ms=1.4`.
  - Neo4j was recreated on the pinned image; the data was kept (named volume).
  - The first query after the restart took 759 ms (cold start, as in ADR-009).

### Problems Met and Solutions
- **5 router tests failed after adding URI validation.** They used fake URIs like `u:a` and `http://x/occ`, which now (correctly) give 422. They were changed to well-formed URIs that do not exist, so they still test the 404.
- **Python script edit corrupted a test file:** the position was computed before a replacement changed the text length. It was repaired by hand and re-checked with ruff and pytest.
- **Mixed file encoding:** text piped from Python on Windows was written as cp1252. BENCHMARK.md was repaired to UTF-8 and verified.
- **A test fake returned `None` where a model was expected,** which produced a 500 from response validation. The fake now raises `NotFoundError`, so the test only checks the input limit.
- **`if remaining` with a negative number** would have been truthy. The guard is now `remaining > 0`; it cannot happen with the real query, but the code no longer relies on that.

### Not Verified Here
- **CI on GitHub:** the workflow YAML parses, and the same commands with the same environment variables pass locally against a Neo4j on 7688. Whether GitHub Actions turns green can only be seen after the push (Actions tab).

### How to Run / Test
```bash
docker compose --profile test up -d neo4j-test     # test Neo4j on 7688 (stop: docker compose --profile test stop neo4j-test)
cd backend
pytest tests/ -v -rs --cov=app --cov-report=term-missing --cov-fail-under=80
ruff check app/ tests/ && ruff format --check app/ tests/
ruff check --config pyproject.toml ../scripts/
cd .. && docker compose up -d --build api && docker compose logs -f api
```

### Student Check — 5 Questions

1. **What is the difference between unit tests and integration tests? Which do you have?**
   → A unit test checks one piece of logic in isolation, with fakes for its dependencies. An integration test runs real components together. We have four layers:
   - unit tests with a `FakeDriver`;
   - API tests with the services replaced;
   - end-to-end tests on a real Neo4j with a tiny hand-made graph (these also run in CI);
   - integration tests on the real ESCO data (local only).

2. **How do you test a FastAPI endpoint without starting a real server?**
   → With `TestClient(app)`. It calls the ASGI app directly in the same process (via httpx), so no port or uvicorn is needed. Dependencies are replaced with `app.dependency_overrides[get_driver] = ...`, and services with `monkeypatch`. For the 500 test we use `raise_server_exceptions=False`, so the client receives the error response as a real server would send it.

3. **What is code coverage, and why is 100% coverage not necessarily better than 80%?**
   → The share of lines executed by the tests: 97% here, and CI demands 80%. Coverage shows what *ran*, not what was *checked*: a test without good asserts still counts. The last few percent are often trivial or hard-to-reach code (e.g. the driver factory). Asserting the right behaviour, as with the hand-computed fixture values, is worth more than chasing 100%.

4. **How does the service layer pattern work, and why separate routers from services?**
   → Routers handle HTTP: validating parameters and bodies, choosing status codes, translating `NotFoundError` into a 404. Services hold the logic and the Cypher, with no knowledge of HTTP. Each layer can be tested on its own: services with a fake driver, routers with fake services. Services can also be reused: the learning path calls the skill gap service directly.

5. **What structured logging library do you use, and how are log levels configured?**
   → No extra library: Python's standard `logging` with a key=value format (`level=… logger=… request method=… path=… status=… duration_ms=…`). That avoids a new dependency and is still easy to grep or parse. A middleware writes one line per request, and the 500 handler logs the traceback. The level comes from the `LOG_LEVEL` environment variable (default INFO), read through pydantic-settings.

---

## Phase 8 — Frontend: Project Setup & Graph Explorer

### Decisions at the Start (told to the student before building)
- **One screen (Graph Explorer), no empty tabs.** The tabs move to Phase 9 ("rather fewer screens that work").
- **Extra "Related skills" panel** (`source=esco|cooccurrence|both`): it uses an existing endpoint, and the neighbourhood graph alone does not show co-occurrence, the main story of the project.
- **Cytoscape.js directly, without `react-cytoscapejs`.** This is the plan's own fallback for risk #6 (ADR-012).
- **React 18.3.1 (plan), Vite 6.4.6** (Vite 7+ needs Node ≥ 20.19; the machine has 20.17.0), **ESLint 9 flat config**, all versions exact (ADR-013).
- **No backend changes:**
  - the node description is not shown (not in the neighbourhood response);
  - occupations cannot be re-centred (no occupation neighbourhood endpoint).
- **Study guide templates:** `STUDY_GUIDE.en.md` / `.nl.md` deleted (student's decision); Phase 12 now points to `docs/STUDY_GUIDE.md`.

### What Was Built
- **`frontend/`:**
  - `package.json` (exact versions) and `package-lock.json`;
  - `vite.config.ts` (dev server on 5173, `/api` proxy to `localhost:8000`, Vitest in the Node environment);
  - `tsconfig.json` (strict);
  - `eslint.config.js`, `.prettierrc.json`, `index.html`.
- **`src/types/index.ts`:** interfaces for every API response (incl. skill gap / learning path for Phase 9) and the error body.
- **`src/api/client.ts`:**
  - a typed `fetch` wrapper;
  - `ApiError(status, message, fields)`;
  - `encodeURIComponent` for URIs in the path;
  - functions for all endpoints.
- **`src/lib/graphElements.ts`:** `toElements()`, a pure mapping from API `{nodes, edges}` to Cytoscape elements.
- **`src/hooks/useDebouncedValue.ts`:** debounce for search-as-you-type.
- **Components:**
  - `SkillSearch.tsx`: debounced, minimum 2 characters, race-safe;
  - `GraphExplorer.tsx`: Cytoscape, depth 1–2, max 30/50/100 nodes, click to re-centre, details panel;
  - `RelatedSkills.tsx`: source selector, ESCO hops 1–4, badges and scores;
  - `App.tsx`: centre and history (Back).
- **Styling:** `src/styles.css`, 154 lines of plain CSS.
- **Tests:** `src/api/client.test.ts` (6) and `src/lib/graphElements.test.ts` (5).
- **Docker:**
  - `frontend/Dockerfile`: multi-stage `node:20.17.0-alpine` → `nginx:1.27.5-alpine`;
  - `frontend/nginx.conf`: static files, `/api` proxy, SPA fallback;
  - `.dockerignore`;
  - a `frontend` service in `docker-compose.yml` (port 3000).
- **CI:** a new job `frontend-ci` with `npm ci`, ESLint, Prettier check, typecheck, Vitest and build.
- **Docs:**
  - ADR-012 and ADR-013;
  - PLAN (sections 3 and 8, Phase 8 "as built", Phase 12);
  - README (frontend run and development section);
  - GLOSSARY (13 terms);
  - STUDY_GUIDE (demo via the frontend, ADR table, questions, weaknesses, numbers);
  - PROGRESS.

### How It Works — From Typing "python" to a Graph
1. **`SkillSearch`:** every keystroke updates `text`. `useDebouncedValue` passes the value on only after 250 ms of silence. An effect then calls `searchSkills()` → `GET /api/v1/skills/search?q=python&limit=10`.
2. **Same origin:** the request goes to the app's own server. In development, the Vite proxy forwards `/api/...` to `localhost:8000`; in Docker, nginx forwards it to `api:8000`.
3. **Choosing a result:** `onSelect` puts the skill in `App`'s `history` state (the last item is the centre).
4. **`GraphExplorer`, four effects:**
   1. create Cytoscape once on the `div` ref, and destroy it on unmount;
   2. when the centre, depth or limit changes, fetch `GET /skills/{encoded uri}/neighbourhood`;
   3. when the data changes, remove the old elements, add `toElements(data)`, then run the `circle` and `cose` layouts;
   4. register the `tap` handler: show the details; for a skill that is not the centre, call `onNavigate`, which pushes it onto the history.
5. **`RelatedSkills`:** at the same time it fetches `GET /skills/{uri}/related?source=both&depth=2&limit=50` and shows the list with badges (esco / cooccurrence / both) and scores.
6. **"← Back"** removes the last history item. React re-renders, and both panels fetch the previous centre again.

### Code Explained
- **Why `encodeURIComponent`?** An ESCO URI contains `:` and `/`; unencoded, the slashes would split the path. `http://data.europa.eu/...` becomes `http%3A%2F%2Fdata.europa.eu%2F...`. The backend's `{skill_uri:path}` route decodes it again.
- **Why no path in nginx's `proxy_pass http://api:8000;`?** Without a path after the host, nginx forwards the request URI exactly as received. With a path, nginx would rewrite the URI and could decode `%2F`. Verified: an encoded URI through nginx returned 30 nodes and 29 edges.
- **The race guard (`cancelled`):**
  - Every fetching effect sets `cancelled = true` in its cleanup. React runs that cleanup before the next run of the effect (new query or new centre).
  - A slow, outdated response then arrives with `cancelled === true` and is ignored, so it cannot overwrite newer results.
- **`useRef` for Cytoscape:** Cytoscape draws on a canvas inside a `div` that React renders once. The instance lives in a ref, not in state, because changing it must not trigger a re-render.
- **`useCallback` for `navigate`:** the Cytoscape click handler effect depends on `onNavigate`. A stable function avoids re-registering the handler on every render of `App`.
- **StrictMode** runs effects twice in development. Because effect 1 destroys the instance in its cleanup, this proves that no second Cytoscape instance leaks.
- **Types as a contract:** if a backend field is renamed, `npm run typecheck` fails at every place in the frontend that uses it.

### Results (real)
- **Checks:** `npm run lint`, `format:check` and `typecheck` give 0 errors; `npm test` passes 11/11; `npm run build` succeeds.
- **Bundle:** `index-*.js` is 606,157 bytes (minified) and `index-*.css` 1,469 bytes. The build warns about chunks over 500 kB; the size comes mostly from Cytoscape.
- **Security:** `npm audit` first reported 3 advisories (1 moderate, 2 critical) in Vitest 3.2.7's dependencies. Upgrading to Vitest 4.1.12 (supports Vite 6 and Node 20) gave 0 vulnerabilities.
- **Dev server (curl through `localhost:5173`):**
  - the page title loads;
  - search for "python" works;
  - neighbourhood of Python, depth 1, limit 30: 30 nodes and 29 edges;
  - `related?source=both&depth=2`: 50 results, starting with "use scripting programming" (esco), "ICT system programming" (esco), "JavaScript" (both).
- **Docker (`localhost:3000`):**
  - the page loads, and an unknown path falls back to `index.html` (200);
  - the encoded neighbourhood request through nginx gives 30 nodes and 29 edges;
  - `depth=9` gives the backend's 422 JSON;
  - the image is 74.4 MB.
- **Not verified:** clicking through the UI in a real browser (layout quality, re-centre, Back, console errors). No browser was available in this session; this is a task for the student (PROGRESS).

### Problems Met and Solutions
- **`npm audit`:** 2 critical advisories in Vitest 3 dependencies. Upgraded to Vitest 4.1.12, after checking its Node and Vite compatibility.
- **The YAML check failed with `python -I`:** isolated mode hides the user site-packages, where PyYAML is installed. A re-check without `-I` passed.
- **Duplicate glossary entry:** HMR already existed since Phase 0; the new duplicate was removed.
- **`frontend/src/lib/` was silently gitignored.** The Python section of `.gitignore` (Phase 0) had `lib/`, which matches a `lib` folder anywhere, so `graphElements.ts` and its test would have been missing from the commit and the CI build would have failed. Found with `git status -uall` before committing. Changed to `/lib/` and `/lib64/` (repo root only), on separate lines: `.gitignore` does not support comments after a pattern. Verified that a root `lib/` is still ignored and `frontend/src/lib/` is not.
- **A bash heredoc broke on long text** (as in Phase 1). The script was written to a file and run from there.

### How to Run / Test
```bash
docker compose up -d                 # incl. frontend -> http://localhost:3000
cd frontend
npm ci
npm run dev                          # http://localhost:5173 (needs the API on :8000)
npm run lint && npm run format:check && npm run typecheck && npm test && npm run build
```

### Student Check — 5 Questions

1. **Why do we limit the graph to 100 nodes? What would happen without a limit?**
   → A picture is only useful when it can be read. Generic skills are required by up to 340 occupations, so without a limit one click could draw hundreds of nodes: an unreadable tangle, a slow layout in the browser, and a large response. The API therefore enforces `limit ≤ 100` (422 above that), and the frontend offers 30, 50 or 100.

2. **How does the Vite dev server proxy API requests to the backend?**
   → `vite.config.ts` has `server.proxy: {'/api': 'http://localhost:8000'}`. The browser calls `http://localhost:5173/api/v1/...`; Vite sees the `/api` prefix and forwards the request to FastAPI, then sends the answer back. For the browser everything comes from one origin, so CORS plays no role. In Docker, nginx does exactly the same, using the same relative URLs.

3. **What is the `cose` layout in Cytoscape.js and how does it position nodes?**
   → `cose` is a force-directed layout: edges pull like springs, nodes push each other away, and the algorithm moves the nodes step by step until the forces are in balance. Connected nodes end up close together. Normally it starts from random positions. We first run `circle` (fixed positions by order) and then `cose` with `randomize: false`, so the same data aims at the same picture. Strict reproducibility was not measured.

4. **Why TypeScript instead of plain JavaScript?**
   → The types in `src/types/index.ts` describe the API's JSON exactly, e.g. `jaccard: number | null`. The compiler then checks every place that uses the data: a renamed field, or a forgotten `null` check (such as the `null` percentages of ADR-007), becomes a build error instead of a bug in the browser. CI runs `npm run typecheck`. The cost is a little more code and a compile step.

5. **How does the multi-stage Dockerfile for the frontend work? What does nginx do?**
   → Stage 1 (`node:20.17.0-alpine`) copies `package.json` and `package-lock.json`, runs `npm ci` (exact versions, cached layer) and then `npm run build`, which produces static files in `dist/`. Stage 2 (`nginx:1.27.5-alpine`) copies only `dist/` and `nginx.conf`, so there is no Node and no `node_modules` in the 74.4 MB image. nginx does three things:
   - it serves the static files;
   - it forwards `/api/...` to the `api` container, unchanged (no path in `proxy_pass`);
   - it sends unknown paths to `index.html`.

---

## Phase 9 — Frontend: Skill Gap & Learning Path Tab

### Decisions at the Start (told to the student before building; ADR-014)
- **Two tabs with plain state, no router.** The gap tab stays mounted (hidden); the graph tab re-mounts, and its state lives in `App`.
- **One generic `SearchBox`** replaces `SkillSearch` and is used for skills and occupations.
- **One `describeError()` and one `ErrorMessage`** for all calls; a retry button where retrying can help.
- **A 422 cannot be caused through the UI** (every URI comes from search). It is covered by unit tests and shown via Swagger. The frontend demo shows a 503 instead (Neo4j stopped).
- **Changing the inputs clears the results**, and late answers are ignored.
- **No backend changes.**

### What Was Built
- **`src/lib/`:**
  - `errors.ts`: `describeError`, mapping 0 / 404 / 422 / 500 / 502 / 503 / 504 to a title, a detail and a retry flag;
  - `profile.ts`: `addSkill` / `removeSkill`, immutable;
  - `format.ts`: `formatPercentage` (null → "n/a"), `formatProximity`;
  - `phase9.test.ts`: 11 tests.
- **`src/api/search.ts`:** stable module-level search functions for `SearchBox`.
- **Components:**
  - `ErrorMessage.tsx` and `SearchBox.tsx` (generic, debounced, race-safe);
  - `SkillGapTab.tsx`: occupation, my skills, the two buttons, the request state per call;
  - `SkillGapResult.tsx`: coverage bars, missing lists (open) and covered lists (collapsed);
  - `LearningPathResult.tsx`: per item the rank, the skill, an essential/optional badge, the proximity text, the closest current skill and the reason; a coloured left border per tier.
- **`App.tsx`:** the tab bar and the two panels. `GraphExplorer` and `RelatedSkills` now use `ErrorMessage` with "Try again".
- **Removed:** `SkillSearch.tsx`.
- **`src/styles.css`:** tabs, error box, chips, coverage bars and path items.
- **Docs:**
  - ADR-014;
  - PLAN (Phase 9 "as built", file structure);
  - PROGRESS, README, GLOSSARY (7 terms);
  - STUDY_GUIDE (the full demo via the frontend, deel B, numbers, questions, weaknesses).

### How It Works — From "Analyse" to the Screen
1. **Inputs.** `SkillGapTab` holds `occupation`, `mySkills`, `gap` and `path`.
   - Choosing an occupation or adding/removing a skill updates the inputs (immutably) and calls `clearResults()`.
   - `clearResults()` sets both results to `idle` and increments `generation`.
2. **The click.** "Analyse skill gap" builds `{occupationUri, currentSkillUris}`, remembers `run = generation.current`, and sets `gap` to `loading`. The button is then disabled.
3. **The request.** `getSkillGap()` sends `POST /api/v1/skill-gap` with a JSON body. In Docker, nginx forwards it to the API; in development, the Vite proxy does.
4. **The answer.**
   - On success: if `run` still equals `generation.current`, then `gap = {state: 'success', data}`, and `SkillGapResult` renders it.
   - On an error: `gap = {state: 'error', error}`, and `ErrorMessage` shows `describeError(error)`; "Try again" calls `analyse` again.
   - If the inputs changed while the request was running, the answer is ignored.
5. **Learning path.** It works the same way, with `getLearningPath()` and `LearningPathResult`. The order is the backend's (ADR-008); the frontend does not sort.

### Code Explained
- **Why does `search` have to be module-level?**
  - `SearchBox` runs its effect when `[query, search]` changes.
  - An inline `(q) => searchSkills(q).then(...)` would be a new function on every render, so the effect would run again on every render: a request loop.
  - `src/api/search.ts` defines the functions once.
- **`useRef` for `generation`:** a ref changes without causing a re-render, and its current value is always readable inside the async function. A state variable would be captured with its old value (a stale closure).
- **The `hidden` attribute vs conditional rendering:** `{tab === 'graph' && ...}` removes the graph from the page; `hidden={tab !== 'gap'}` keeps the gap tab in the page but invisible. That way its state survives.
- **`<details open>`:** a native HTML collapsible. The missing skills are open by default; the covered skills are collapsed. No JavaScript is needed.
- **Proximity text:** `formatProximity` gives "ESCO: 2 hops", "co-occurrence: Jaccard 0.306 (19 shared occupations)", or "no connection found". It is one tested function instead of three inline templates.

### Results (real)
- **Frontend checks:** lint, Prettier and typecheck give 0 errors; Vitest passes 22/22 (11 from Phase 8, 11 new); the build succeeds.
- **Size:** the JavaScript bundle is 613,848 bytes (minified, was 606,157), the CSS 3,023 bytes, and the image still 74.4 MB.
- **Through nginx on `localhost:3000`** (with curl):
  - `POST /skill-gap`, software developer + Python: essential 0/24 (0.0%), optional 1/84 (1.2%);
  - `POST /learning-path`: 107 items; #1 "computer programming" (esco, closest: Python), #2 "use an application-specific interface" (co-occurrence), #3 "analyse software specifications" (co-occurrence);
  - an unknown occupation (well-formed URI) gives 404 with the backend's detail;
  - `occupationUri: "nope"` gives 422;
  - with Neo4j stopped, the API answers `503 {"detail": "Database unavailable, please try again later"}`. After `docker compose start neo4j`, the API answered 200 again on the 7th attempt, about 2 s apart (polling loop, no API restart);
  - with the API container stopped, nginx answers **504** (HTML), which led to the 502/504 mapping.
- **Not verified:** clicking through the tab in a browser. This is a task for the student (PROGRESS, STUDY_GUIDE §7).

### Problems Met and Solutions
- **Late answers after an input change** would have shown an old result next to new inputs. Fixed with the `generation` counter, found while reviewing the design and before testing.
- **The API container down gave "Error 504 / Request failed (504)":** not helpful. Measured, then mapped 502/504 to "API not reachable", with a test.

### How to Run / Test
```bash
docker compose up -d --build frontend   # http://localhost:3000 -> tab "Skill Gap & Learning Path"
cd frontend && npm run lint && npm run format:check && npm run typecheck && npm test && npm run build
# 503 demo: docker compose stop neo4j -> click "Analyse" -> error box -> docker compose start neo4j -> "Try again"
```

### Student Check — 5 Questions

1. **How do you manage the list of selected skills in React state?**
   → `const [mySkills, setMySkills] = useState<SkillBase[]>([])` in `SkillGapTab`. Adding and removing go through the pure functions `addSkill` (no duplicates, by URI) and `removeSkill`. Both return a **new** array, because React only notices a change when the reference changes; `push` or `splice` would not update the screen. Every change also clears the old results.

2. **What is a debounced input, and why is it important for search-as-you-type?**
   → The query is used only after the text has stopped changing for 250 ms (`useDebouncedValue`). Typing "python" sends one request instead of six. That means less load on the API and Neo4j, and fewer outdated answers. Together with the `cancelled` flag, a slow old answer can never overwrite a newer one.

3. **How do you handle the loading → success → error state transitions?**
   → One value per call, a TypeScript discriminated union: `idle → loading → success | error`.
   - On click: `loading`, which disables the button and shows a text.
   - Then `success` with the data, or `error` with the error, which shows `ErrorMessage` (retry for 0/5xx).
   - Any input change goes back to `idle`, and a `generation` counter ignores answers to outdated requests.
   - Because it is one value, "loading and failed at the same time" cannot happen.

4. **Why is the learning path a POST request? Could it be GET?**
   → The input is an occupation plus up to 500 skill URIs, sent as a JSON body. As GET, they would have to go into the URL, with every URI encoded (`%3A%2F%2F...`), which runs into URL length limits. Nothing is changed on the server, so semantically GET would be possible, e.g. for a few skills. POST is the practical choice for a list as input (ADR-007/008). The downside: POST responses are not cached by browsers and proxies.

5. **What would you improve about the UX if you had more time?**
   - URLs per tab (react-router), so a result can be shared;
   - pasting or uploading a list of skills instead of searching one by one;
   - clicking a skill in the learning path to open it in the Graph Explorer;
   - remembering "my skills" between visits (localStorage);
   - component tests and an accessibility check.

   All of it fits within the current API.

---

## Phase 10 — Frontend: Benchmark Results Tab

### Decisions at the Start (told to the student before building; ADR-015)
- **No `GET /api/v1/benchmark/results` endpoint** (plan 5.7, never built). The committed result files are imported **at build time**, so there is no backend change and no number typed by hand.
- **No Recharts:** tables with the exact numbers plus CSS bars. No new dependency.
- **No "Decisions" and "Test Results" sections:** the student asked for the benchmark only, and test counts are not in any result file.
- **The tab shows the conclusion and the limitations** (ADR-009, BENCHMARK.md §7) and computes the drift between sessions (§9).
- **Docker:** the frontend build context becomes the repository root, with a root `.dockerignore` allow-list.

### What Was Built
- **`src/lib/benchmark.ts`** (pure functions, tested):
  - `parseCsv`;
  - `compare` (pairs the Neo4j and PostgreSQL rows per query, stratum and mode, sorted; ratio = PostgreSQL median / Neo4j median);
  - `winnerOf` (within 5% = "equal");
  - `countWinners`, `range`, `queryLabel`, `describeRatio`.
- **`src/lib/benchmark.test.ts`:** 9 tests on a small made-up CSV in the real format.
- **`src/data/benchmarkData.ts`:** imports `metadata` and `summary` from `benchmark_results.json` (named imports) and the two A/B CSVs (`?raw`).
- **`src/vite-env.d.ts`:** Vite's types for `?raw` imports.
- **`src/components/BenchmarkResults.tsx`:**
  1. what was measured (from `metadata`);
  2. key results (computed) and the ADR-009 conclusion;
  3. a warm table with bars;
  4. a cold table with its small-n warning;
  5. the A/B table with the computed session drift;
  6. the limitations.
- **`App.tsx`:** a third tab, "Benchmark Results".
- **Styling:** table and bar styles in `styles.css`.
- **`vite.config.ts`:** `server.fs.allow: ['..']`, so the dev server may read `../benchmark/results/`.
- **Docker:**
  - `docker-compose.yml`: frontend `context: .`, `dockerfile: frontend/Dockerfile`;
  - `frontend/Dockerfile`: `WORKDIR /repo/frontend`, and `COPY benchmark/results/` to `/repo/benchmark/results/`;
  - root `.dockerignore` (allow-list); `frontend/.dockerignore` removed.
- **Docs:**
  - ADR-015;
  - PLAN (5.7 note, Phase 10 "as built", file structure);
  - PROGRESS (Phase 9 browser test ticked), README, GLOSSARY (4 terms);
  - STUDY_GUIDE (demo step 16, numbers, questions, weaknesses).

### How It Works — From Result File to Table
1. **Build.** During `npm run build` (or the dev server), Vite resolves `../../../benchmark/results/benchmark_results.json`.
   - Because only `metadata` and `summary` are imported by name, the bundle contains just those two parts.
   - The CSVs come in as plain text (`?raw`) and are parsed by `parseCsv` when the module loads.
2. **Pairing.** `compare(rows, 'warm')` takes every Neo4j row, finds the PostgreSQL row with the same query, stratum and mode, and computes `ratio = postgres.median / neo4j.median`. It sorts co-occurrence first, then depth 1–4, and strata from small to large.
3. **Rendering.** `BenchmarkResults` renders:
   - the tables, with each bar's width = median / slowest median in that table;
   - `describeRatio` text from the faster side ("PostgreSQL 1.96× faster");
   - row colouring per winner;
   - the computed summary lines.
4. **Session drift.** For each A/B row, PostgreSQL's median is divided by its Phase 6 median for the same query and stratum. The range is shown, so the reader sees how much absolute times move between sessions.

### Code Explained
- **Named imports from JSON + tree-shaking:** `import { metadata, summary } from '...json'` makes every top-level key a separate export. The bundler drops the exports that nothing uses (`per_skill`, `skills`). Verified by building and searching the output: `samples_ms` occurs 0 times. The bundle grew only 25,909 bytes (613,848 → 639,757).
- **The ratio is computed from the faster side for the text:** `0.51` reads as "PostgreSQL 1.96× faster", not "Neo4j 0.51×". Readers compare "how many times faster" more easily.
- **The 5% "about equal" band:** a difference of a few percent is within the noise between runs (BENCHMARK.md: repeat runs within about ±20%). Without the band, 1.02 would be presented as a "win".
- **The build context and `.dockerignore`:** `COPY` can only take files from inside the build context, and the import goes outside `frontend/`, so the context had to become the repository root. Without an allow-list, Docker would send the ESCO CSVs (~50 MB), `node_modules` and `.git` to the builder on every build.
- **Why the conclusion sentence is written text:** the computed lines above it ("Neo4j faster in 1, PostgreSQL in 14") would visibly contradict it if a future run changed the picture.

### Results (real)
- **Frontend checks:** lint, Prettier and typecheck give 0 errors; Vitest passes 31/31 (22 + 9 new); the build succeeds.
- **Size:** the JavaScript bundle is 639,757 bytes (minified) and the CSS 3,617 bytes. `samples_ms` does not occur in the bundle.
- **Docker:** the image builds with the repository root as context and is 74.5 MB. The served bundle contains the benchmark data (`related_depth_4` present, `samples_ms` absent).
- **Dev server:** the three `/@fs/.../benchmark/results/...` imports return HTTP 200 with `fs.allow: ['..']`.
- **Values the tab computes** (checked with a temporary test that printed them, then deleted):
  - warm, 15 comparisons: Neo4j 1 (co-occurrence large, 1.24×), PostgreSQL 14, equal 0;
  - RELATED_TO: PostgreSQL / Neo4j factor 1.50–1.95;
  - cold, 15 comparisons: PostgreSQL 15 (n = 9 per row);
  - A/B run 2 (`session.run`): Neo4j 1, PostgreSQL 11, equal 3;
  - session drift: in the A/B session, PostgreSQL took 52–66% of its Phase 6 time.

  These match BENCHMARK.md and ADR-009/011.
- **Not verified:** how the tab looks in a browser. This is a task for the student (STUDY_GUIDE §7, step 16).

### Problems Met and Solutions
- **The first attempt to print the computed values** from a temporary test showed nothing, because Vitest hides `console.log` from a passing test in this output mode. Fixed by letting the temporary test fail with the values in its error message; the file was deleted afterwards.
- **The ADR rows of the study guide table** were first inserted in the wrong order (015 before 013); they were reordered by the script.

### How to Run / Test
```bash
docker compose up -d --build frontend   # http://localhost:3000 -> tab "Benchmark Results"
cd frontend && npm run lint && npm run format:check && npm run typecheck && npm test && npm run build
# after a new benchmark run (scripts/run_benchmark.py): rebuild the frontend to show the new numbers
```

### Student Check — 5 Questions

1. **How does the Results tab get its data, and why not through the API?**
   → At build time: `src/data/benchmarkData.ts` imports `metadata` and `summary` from `benchmark/results/benchmark_results.json`, plus the two A/B CSVs as text. Vite bundles them into the JavaScript. The results do not change while the app runs, so an endpoint would only add a backend change and Docker work. The cost is that a new benchmark run requires rebuilding the frontend (ADR-015).

2. **What do the benchmark tables show, and what is the key takeaway?**
   → Warm medians and p95 per query and skill size, for Neo4j and PostgreSQL, plus the cold first-query times and the Phase 7 A/B runs. Takeaway: Neo4j is faster in 1 of 15 warm comparisons, co-occurrence for large skills (1.24×), where the work grows with the neighbourhood. PostgreSQL is faster on the sparse RELATED_TO traversals (1.50–1.95×) and on every cold first query. At this size both are fast enough; Neo4j was chosen for expressiveness, not raw speed.

3. **Why show raw numbers and limitations alongside the bars?**
   → Bars show the proportion, but not how big the difference is in milliseconds, nor how stable it is (p95). The numbers make the tab checkable against BENCHMARK.md. The limitations and the session drift (PostgreSQL took 52–66% of its earlier time in another session) prevent wrong conclusions, such as comparing numbers from different sessions or generalising from one laptop and a sparse graph.

4. **What is an Architecture Decision Record (ADR), and why is it useful?**
   → A short document per non-trivial decision: context, options considered, decision, consequences, and "when I would choose differently". It records *why* something was done at the moment it was decided. Later readers (and the student in an interview) do not have to guess, and wrong assumptions can be corrected openly, as ADR-001 was after the benchmark. This project has 15.

5. **If you had to add a new measurement (e.g. memory usage), how would you add it to the tab?**
   → First measure it in `scripts/run_benchmark.py` and write it to the result files (e.g. an extra column `memory_mb` in the summary). Then add the field to `BenchRow` and `parseCsv`, add a column or a bar per row in `BenchmarkResults`, and add a test in `benchmark.test.ts`. Finally rebuild the frontend. Nothing is typed by hand, so the numbers stay traceable to the run that produced them.

---

## Phase 11 — Final Polish

### Scope (student's rules)
- **No new features:** only what the plan lists for Phase 11 (end-to-end check, demo setup script, volume persistence, demo walkthrough, README, lint, tests, docs review).
- **Report before removing:** unused, duplicate or outdated items are listed below and **not removed** until the student decides.

### What Was Done
- **`scripts/demo_setup.py`** (plan task; Python instead of `.sh`/`.ps1`, so it runs the same on Windows and Linux):
  1. `docker compose up -d --build`;
  2. wait for a real Neo4j connection and for `GET /api/v1/health` (polling every 3 s, at most 240 s);
  3. if Neo4j holds 0 skills: check `data/` (`verify_files`), run `import_neo4j.main()` and `verify_import.main()`;
  4. wait for the frontend, then open the browser (`--no-browser`, `--no-build`).
- **README**, after testing every command:
  - "has two tabs … A third tab" became "three tabs";
  - Python is now listed as **required** for the import (it runs on the host);
  - a separate step `pip install neo4j==5.27.0`;
  - `demo_setup.py` as the one-command start, with the manual commands next to it;
  - volume persistence explained (`down` keeps data, `down -v` deletes it);
  - required ports listed; a Windows `copy` variant;
  - `psycopg2-binary` added for the benchmark;
  - a new "Demo Walkthrough" section with the 3 scenarios of the plan;
  - STUDY_GUIDE added to the documentation table.
- **`backend/pyproject.toml`:** `ruff==0.8.6` added to the dev extras. In a clean virtual environment, `pip install -e ".[dev]"` worked and the 139 tests passed, but `python -m ruff` gave "No module named ruff", so the README's lint commands failed. The version is the same as in CI.
- **Outdated texts fixed:**
  - `backend/tests/test_health.py` docstring ("Phase 0 — placeholder");
  - `CLAUDE.md` ("Phases 8–12 only start when…", now the current status);
  - the PROJECT_PLAN architecture diagram (the frontend is on :3000 in Docker, :5173 in development).
- **Docs:**
  - PLAN Phase 11 "as built";
  - PROGRESS (Phase 10 browser test ticked; Phase 11);
  - GLOSSARY (4 terms);
  - STUDY_GUIDE (`demo_setup` in the demo, system numbers, 2 new questions, 3 weaknesses).

### Checks and Results (real)
- **Clean start from zero:**
  - **Method:** a copy of every file that will be committed (`git ls-files -co --exclude-standard`, so no `node_modules`, `.env` or caches) plus the ESCO CSVs, run as the separate Compose project `esco-fresh-test` with its own empty volumes. The real stack was stopped with `docker compose down` (**without** `-v`) first, because the container names are fixed.
  - **Result:** `python scripts/demo_setup.py --no-browser` exited with 0 after **63 s**. It reported "Neo4j is empty: importing", the import took 20.9 s, the verification gave 24/24, and the frontend answered 200.
  - Search, the learning path (107 items, #1 "computer programming") and the bundled benchmark data all worked through nginx.
  - Docker had the image layers cached; on a new machine the image, pip and npm downloads come on top.
  - Afterwards only `esco-fresh-test` was removed with `down -v`; the real volumes were checked to still exist.
- **Persistence:** after the real stack was restarted, `demo_setup.py` reported "Neo4j already holds 13939 skills: import skipped", and PostgreSQL still had 126,051 `occupation_skill_relations` rows.
- **Git hygiene:**
  - 121 tracked files; the largest is `benchmark/results/benchmark_results.json` (263,878 bytes);
  - no `.env`, no `data/*.csv`, no `node_modules`, `dist`, `__pycache__` or `.coverage`;
  - the only "passwords" are the local defaults (`skillsgraph`, `benchmark`, `testpassword`), deliberately in `.env.example`, `docker-compose.yml` and the README.
- **ADR consistency:** 15 ADRs plus the template. Every `ADR-0xx-name.md` reference in the repository points to an existing file, and every relative link in README and docs resolves.
- **Study guide numbers checked against the repo:**
  - backend tests per layer 48 / 63 / 12 / 16 (re-collected);
  - frontend 31; coverage 96.8%;
  - no outdated numbers left (searched for 606 / 614 kB, 74,4 MB, "11/22 frontend", "13/14 in totaal").
- **Lint and tests:** ruff (backend and scripts) clean; ESLint, Prettier and TypeScript clean; pytest 139 passed; Vitest 31 passed.
- **Measured footprint** (Phase 11 question 4):
  - RAM at rest after a few requests: Neo4j 862 MiB, API 73 MiB, PostgreSQL 42 MiB, frontend 9 MiB (the test Neo4j, used only for tests, 412 MiB);
  - volumes: Neo4j data 566 MB, PostgreSQL data 324 MB;
  - images: API 251 MB, frontend 74.5 MB, `neo4j:5.26.33-community` 930 MB, `postgres:16-alpine` 420 MB.

### Found and NOT Removed — Waiting for the Student's Decision

| # | Item | Why it is a candidate | Proposal |
|---|---|---|---|
| 1 | `pytest-asyncio` (dev dependency, CI, pyproject `asyncio_mode`) | No async test exists | Remove the package and its two config lines |
| 2 | `psycopg2-binary` in the backend's runtime dependencies and API image | The API never uses PostgreSQL; only the host scripts do | Remove it from the API; keep it as a documented host requirement for the benchmark |
| 3 | `postgres_*` settings and `postgres_dsn` in `backend/app/config.py` | Never read by the API | Remove |
| 4 | API service in `docker-compose.yml`: `POSTGRES_*` variables and `depends_on: postgres` | The API does not use PostgreSQL, yet it waits for it | Remove, so the API starts without PostgreSQL |
| 5 | The Python dependency list exists 3 times (`pyproject.toml`, `backend/Dockerfile`, CI) | Duplication: they can drift apart | Install from `pyproject.toml` in the Dockerfile and in CI |
| 6 | `scripts/download_esco.py` | The name suggests a download, but it only verifies files | Keep (the plan's name), or rename to `verify_esco_files.py` |
| 7 | Plan §5.7 `GET /benchmark/results` | Never built (ADR-015) | Keep it in the plan with its "not built" note |

Items 1–5 change dependencies and Docker/CI, so they need a rebuild plus CI to verify. Doing them is a separate, small commit after the student's decision.

### Deviations From the Plan
- **Demo setup script in Python**, not shell: one script for Windows and Linux.
- **Screenshots:** not made (no browser available to the agent). This is a task for the student (`docs/screenshots/`).
- **Demo walkthrough:** in the README (English, 3 scenarios) and the study guide (Dutch, step by step), not in a separate file.

### Problems Met and Solutions
- **The README promised `ruff`,** but the dev extras did not install it. Found only by running the README's commands in a clean virtual environment.
- **The fixed container names** (`container_name: skills-*`) prevent running two copies side by side. The clean test therefore needed the real stack to be stopped (without `-v`).

### How to Run / Test
```bash
pip install neo4j==5.27.0
python scripts/demo_setup.py            # start, import if empty, verify, open http://localhost:3000
docker compose down && docker compose up -d    # data stays (named volumes); `down -v` would delete it
```

### Student Check — 5 Questions

1. **Walk me through what happens when someone clones the repo and runs `docker compose up`.**
   → Compose builds the API image (Python, FastAPI) and the frontend image (Node builds the app, nginx serves it), and pulls the pinned Neo4j and PostgreSQL images. It creates the named volumes and starts Neo4j and PostgreSQL; the API waits for their health checks, and the frontend starts after the API. The database is then still empty: the ESCO CSVs are not in git, so they are downloaded manually into `data/` and imported with `scripts/import_neo4j.py`. `scripts/demo_setup.py` does start, wait, import (only if empty), verify and browser in one go. Tested from zero: 63 s with the Docker cache.

2. **How do you handle the startup order problem (API needs Neo4j to be ready)?**
   → On three levels:
   - Compose: `depends_on: condition: service_healthy`, using Neo4j's HTTP health check;
   - the API: the driver connects only on the first query, and an unreachable Neo4j becomes a 503, not a crash;
   - `demo_setup.py`: it waits for a real Bolt connection and for `/api/v1/health` before importing.

   A health check alone is not enough, because the HTTP port can be up before Bolt is ready.

3. **What would you change if you had another week?**
   - Do the clean-up list above (unused PostgreSQL settings in the API, one source for dependencies).
   - Run the import in a container, so only Docker is needed.
   - A benchmark with concurrent clients and integer keys in PostgreSQL.
   - Component tests for the frontend; URLs per tab.
   - Validate the co-occurrence threshold with real users.

4. **How much disk space does the full system use? How much RAM?**
   → Measured:
   - RAM at rest about 1 GB, mostly Neo4j (862 MiB; heap max 1 GB plus page cache 512 MB configured), then API 73 MiB, PostgreSQL 42 MiB, frontend 9 MiB;
   - disk: data volumes 566 MB (Neo4j) and 324 MB (PostgreSQL), and images of about 1.7 GB in total (Neo4j 930 MB, PostgreSQL 420 MB, API 251 MB, frontend 74.5 MB).

5. **If someone wanted to add a new ESCO language, what would need to change?**
   - Download that language's CSV package (one language per package, ADR-003).
   - `LANGUAGE` in `scripts/download_esco.py` sets the file suffix (`_en`).
   - The import stores one `preferredLabel` per node, so for several languages at once the model needs per-language properties (e.g. `preferredLabel_nl`), or separate label nodes.
   - The full-text indexes (one per language analyser), the API (a `lang` parameter) and the frontend texts would follow.
   - The URIs stay the same in every language, so the relationships do not change.

---

## Phase 11 — Clean-up (student's decisions on the removal list)

### Decisions (student)
1. Remove `pytest-asyncio`.
2. Remove `psycopg2-binary` from the API image; keep it where the host scripts need it (README benchmark section).
3. Remove the unused `postgres_*` settings from `backend/app/config.py`.
4. The API service no longer gets PostgreSQL variables and no longer waits for PostgreSQL. The PostgreSQL service itself stays (the benchmark uses it).
5. Install the Python dependencies from `pyproject.toml` everywhere (Dockerfile, CI): one list.
6. Keep `scripts/download_esco.py` under that name, but say plainly that it only checks files and downloads nothing.
7. Keep endpoint 5.7 in the plan as it is.

### What Changed
- **`backend/pyproject.toml`:** `psycopg2-binary` removed from the dependencies; `pytest-asyncio` removed from the dev extras; the `asyncio_mode` / `asyncio_default_fixture_loop_scope` options removed (without the plugin, pytest would warn about unknown options). A comment states that this file is the one dependency list.
- **`backend/Dockerfile`:** instead of its own copy of the list, the builder stage reads `[project].dependencies` from `pyproject.toml` with `tomllib` (Python's standard library), writes `requirements.txt`, and runs `pip install -r requirements.txt`. Only `pyproject.toml` is copied before this step, so Docker's layer cache still skips the install when the dependencies are unchanged. Dev extras (pytest, ruff) are not installed in the image.
- **`.github/workflows/ci.yml`:** the explicit package list was replaced by `pip install -e ".[dev]"`.
- **`backend/app/config.py`:** the `postgres_*` fields and `postgres_dsn` removed, plus `extra="ignore"` (see below).
- **`backend/tests/test_config.py`** (new, 2 tests): `Settings` loads from a copy of `.env.example`, and has no `postgres*` fields.
- **`docker-compose.yml`:** the API service lost its five `POSTGRES_*` variables and its `depends_on: postgres`.
- **`.env.example`:** `POSTGRES_HOST=postgres` removed. It was only for the API inside Docker; the scripts use `POSTGRES_HOST_LOCAL`.
- **`download_esco.py` (docstring), README and STUDY_GUIDE:** they now say plainly "checks files and columns; despite its name it downloads nothing".

### Dependency Simplification (why, alternatives)
- **Problem:** the same pinned list was in three files (`pyproject.toml`, `backend/Dockerfile`, CI). Changing a version in one place and forgetting another would make the image, CI and local development run different code without anyone noticing.
- **Chosen:** `pyproject.toml` is the single source. CI installs it as a package with dev extras, which was tested in a clean virtual environment. The Dockerfile extracts only the runtime list with `tomllib`.
- **Alternatives:**
  - `pip install .` in the Dockerfile: it needs the source code before the install step, so every code change would reinstall all dependencies (a lost layer cache).
  - A separate `requirements.txt` in git: a second file to keep in sync again.
  - A tool such as Poetry, uv or pip-tools with a lock file: stronger (it also pins indirect dependencies), but a new tool to explain; not needed at this size.
- **Known limit:** indirect dependencies (e.g. starlette under fastapi) are not pinned; pip resolves them at install time. The frontend does pin them (`package-lock.json`).

### Found While Checking
- **Fixed (needed for item 3):** pydantic-settings forbids unknown keys from a `.env` file by default (`extra="forbid"`).
  - A `.env` copied from `.env.example`, exactly as README step 2 says, made `from app.config import settings` crash ("Extra inputs are not permitted": `postgres_host_local`, `neo4j_uri_local`, …).
  - The benchmark scripts import `app.config`, so `run_benchmark.py` would have failed for anyone who followed the README. Our own runs worked only because this machine has no `.env`.
  - Removing the `postgres_*` fields would have added even more "unknown" keys.
  - **Fix:** `extra="ignore"` (the `.env` is shared with Compose and the scripts), plus a regression test.
- **NOT fixed (outside the list; for the student to decide):**
  - After `docker compose up -d --build api` (as the README suggests after a code change), the new API container can get a new IP address. nginx in the frontend container resolved `api` once at start-up and keeps sending to the old address.
  - Measured: requests via `localhost:3000/api/...` gave **502** (nginx log: `connect() failed (113: Host is unreachable)`, upstream `172.18.0.4`, while the API now had `172.18.0.2`). They worked again after `docker compose restart frontend`.
  - This existed before the clean-up.
  - Possible fixes: (a) let nginx re-resolve through Docker's DNS (`resolver 127.0.0.11` plus a variable in `proxy_pass`); the handling of encoded `%2F` URIs would then have to be re-tested; or (b) a README note "after rebuilding the API, also restart the frontend".

### Checks (real)
- **Clean virtual environment, CI-style install** (`pip install -e ".[dev]"`):
  - no `psycopg2-binary`, no `pytest-asyncio`, `ruff` 0.8.6 present;
  - ruff clean;
  - pytest **141 passed**, coverage 97.40% (no database, so the integration layers were skipped).
- **API image rebuilt** (`docker compose build api`):
  - installed packages are exactly fastapi 0.115.6, uvicorn 0.34.0, neo4j 5.27.0, pydantic 2.10.3, pydantic-settings 2.7.0 and python-dotenv 1.0.1;
  - psycopg2-binary, pytest and ruff are not installed;
  - the image went from 251 MB to **240 MB**.
- **All containers rebuilt** (`docker compose up -d --build`), then `demo_setup.py --no-build --no-browser` against the existing stack: exit 0, "Neo4j already holds 13939 skills: import skipped".
  - The API container has 0 `POSTGRES_*` variables.
  - With PostgreSQL **stopped**, the API was recreated, started, and answered `/api/v1/health` with 200; Compose did not start PostgreSQL.
- **Benchmark scripts:**
  - `import benchmark_queries` works with a `.env` (copy of `.env.example`) in the working directory;
  - `run_benchmark.py --quick`: 15/15 cases identical in both databases.
- **Local, with both Neo4j instances:**
  - pytest 141 passed (50 unit, 63 API, 12 fixture graph, 16 ESCO), coverage 97%;
  - ruff clean for the backend and the scripts;
  - frontend ESLint clean, Vitest 31 passed.

### Student Check — 3 Short Questions
1. **Why does the Dockerfile not simply run `pip install .`?**
   → That needs the source code copied in before the install step. Then every code change invalidates Docker's cache and reinstalls all dependencies. Reading only `pyproject.toml` with `tomllib` keeps the single list and the fast rebuilds.
2. **Why was `extra="ignore"` necessary, and is it safe?**
   → The `.env` file is shared: Docker Compose, the host scripts and the API all read it, so it contains keys the API does not know. With the default `forbid`, the API settings refused such a file and crashed. Ignoring unknown keys is safe, because every setting the API *does* use is still typed and validated. A typo in a known key's *value* still fails. The only risk: a misspelled key *name* is now silently ignored.
3. **The API no longer waits for PostgreSQL. What did you verify?**
   → The API container has no `POSTGRES_*` variables any more. With PostgreSQL stopped, the API was recreated and started, Compose did not start PostgreSQL, and `/api/v1/health` answered 200. PostgreSQL stays in `docker-compose.yml` for the benchmark scripts, and `run_benchmark.py --quick` still passed 15/15.

### Problem Met After the Push: CI Red on `test_config.py`
- **Symptom (GitHub Actions):** `test_settings_accept_the_env_example` failed with `('neo4j', 'testpassword') != ('neo4j', 'skillsgraph')`. The rest: 124 passed, 16 skipped.
- **Cause:** pydantic-settings gives **real environment variables precedence over the `.env` file**, which is the intended behaviour, because that is how Docker Compose configures the API. The CI job sets `NEO4J_AUTH=neo4j/testpassword` for its test Neo4j, so that value won over the `.env` copy the test loaded. Locally the variable was not set, so the test passed.
- **Why it was missed:** before the push, the CI install was simulated in a clean virtual environment, but **without CI's environment variables**. In Phase 7 the CI environment had been simulated completely; this time not.
- **Fix (test only, no app change):** the test removes, with `monkeypatch.delenv`, every environment variable that matches a `Settings` field, so it really tests the file.
- **Verified:**
  - with CI's four variables set: **125 passed, 16 skipped**, coverage 97.40%;
  - without them: 141 passed;
  - a real `NEO4J_AUTH` still overrides `.env`.
- **Lesson:** simulate CI with its environment variables, not only its install command.

### nginx Re-Resolves the API (student's choice: option a)
- **Problem (reproduced):**
  - **Procedure:** stop the API; let a placeholder container take its address; run `docker compose up -d --build api`.
  - **Result:** the API went from 172.18.0.2 to 172.18.0.7, and requests via `localhost:3000/api/...` gave **502** until `docker compose restart frontend`.
  - **Cause:** nginx resolves a host name in `proxy_pass http://api:8000;` once at start-up and keeps the address.
- **Change** (`frontend/nginx.conf`):
  - `resolver 127.0.0.11 valid=10s ipv6=off;` (Docker's DNS server in every user-defined network);
  - `set $api_upstream http://api:8000; proxy_pass $api_upstream;`. With a variable, nginx resolves the name at request time (cached at most 10 s).
  - Still no path after the host, so the request URI is forwarded unchanged.
- **Same behaviour (measured through `localhost:3000`, before vs after):** five responses were **byte-identical**:
  - related skills of Python (`source=both&depth=2`, 9,951 bytes);
  - neighbourhood of Python (`depth=2&limit=30`, 10,971 bytes);
  - co-occurrence of the most generic skill (empty list);
  - the 422 for `http://example.com/x`;
  - the search for `c++`.

  The API's access log shows the same request line directly and via nginx (`/api/v1/skills/http%3A//data.europa.eu/esco/skill/...`), so the encoded URI arrives unchanged.
- **Proof:** the same rebuild procedure with the new configuration moved the API from 172.18.0.2 to 172.18.0.7. The frontend answered **200 immediately, without a restart** (its `StartedAt` was unchanged), and the response was identical to the baseline.
- **API stopped:**
  - nginx answers **502** ("api could not be resolved") after about 4 s; before the change it was 504;
  - the frontend already maps 502 and 504 to "API not reachable" with "Try again" (ADR-014); the test now covers both codes;
  - after `docker compose start api`, requests via the frontend worked again after about 3 s, without a frontend restart.
- **No fallback needed:** option (b) was not needed, because the URI encoding is not affected (see the comparison above).
- **Checks:**
  - frontend: ESLint, Prettier and TypeScript clean; Vitest **32 passed** (`it.each` for 502 and 504); build OK;
  - backend: ruff clean; pytest 141 passed; with CI's environment variables 125 passed, 16 skipped;
  - the frontend container was rebuilt and answers 200.
- **Docs:** README (no frontend restart needed after rebuilding the API), PROGRESS, STUDY_GUIDE (new question, 502 instead of 504, 32 frontend tests), GLOSSARY ("DNS resolver"; 502/504 updated), ADR-014 (update note).

### Graph Explorer Readability Fix (no new features)
- **Problem (student, in the browser):** for "Python (computer programming)" with 1 hop and 30 nodes, the labels overlapped and the graph was unreadable.
- **Change** (`GraphExplorer.tsx`, new `src/lib/graphLayout.ts`):
  - **Edge labels** ("requires (optional)") are hidden by default and shown on hover (class `hover`) or when the edge is selected.
  - **Occupation labels** are hidden by default and shown on hover. Skill labels stay, cut to one line with "…" at 110 px; on hover the full name wraps (at most 160 px). The centre always shows its full name.
  - **Labels** sit under the node on a white, 85% opaque background.
  - **Hover:** Cytoscape's stylesheet has no `:hover`, so `mouseover` / `mouseout` events call `setHover()`, which toggles a `hover` class. Hovering a node also marks its edges, so their labels show.
  - **Roomier layout:** still `circle` → `cose`, now with `nodeRepulsion` 50000 (default 2048), `idealEdgeLength` 140 (default 32), `nodeOverlap` 40 (default 4), `gravity` 0.1 (default 1), padding 30, and `nodeDimensionsIncludeLabels: true` (browser only).
  - **Unchanged:** click, Back, the 1/2 hops and 30/50/100 limits, the API calls.
- **How the values were chosen (measured headless, real data):** Cytoscape in Node without a browser, on the real neighbourhood of Python, for 1/2 hops × 30/50/100 nodes. The metric is the number of node pairs closer than 40 px (node size 18 px).
  - Old settings: 62 / 204 / 209 / 72 / 172 / 216 pairs (in the order 1 hop 30/50/100, then 2 hops 30/50/100), graph 127–219 px wide.
  - Three candidates were compared. Candidate A (repulsion 8000, edge 60) gave 27–101; B (20000, 100) gave 8–46; C (50000, 140) gave 14–18. **C was chosen:** consistently the fewest close pairs, 25–135 ms per layout.
  - Final settings: 13–17 pairs (graph 390–620 px).
  - For a skill with a long name ("identify support mechanisms to develop your professional practice", 65 characters): 48–81 → 12–48 pairs, better in all six combinations.
  - **Limit:** the smallest distance between two nodes stays about 16–20 px, so a few nodes still lie close together. Hover shows their names.
- **Tests:** new `src/lib/graphLayout.test.ts` (5, headless):
  - the roomier layout has fewer than half the close pairs of the `cose` defaults, and a wider graph;
  - **the same data gives identical positions** (this verifies the "deterministic" claim of ADR-012, which was not measured before);
  - the layout options keep `randomize: false` and `animate: false`;
  - hovering a node marks the node and its edges, and only those; un-hovering clears it;
  - hovering an edge marks only that edge.
- **Checks:**
  - ESLint, Prettier and TypeScript clean; Vitest **37 passed** (32 + 5); build OK (bundle 640,777 bytes);
  - the frontend container was rebuilt, and the served bundle contains the new code.
  - Right after the rebuild, one request via the frontend gave 502, because `--build frontend` also restarted the API container: nginx already used its new address 172.18.0.4, but uvicorn was not listening yet ("Connection refused"). 3 s later the same request gave 200. This is not a regression of the nginx fix.
- **Not verified:** the visual result in a real browser. This is for the student (see the checklist in the chat / STUDY_GUIDE demo step 2).

### Graph Explorer Fullscreen (small change, student's request)
- **What:** a "Fullscreen" / "Exit fullscreen" button in the graph panel's header. Escape also exits.
- **Choice: the browser's Fullscreen API** (`element.requestFullscreen()` / `document.exitFullscreen()`), **not a CSS overlay**:
  - Escape and exiting are handled by the browser itself, so there is no key handler of our own;
  - the panel really fills the screen, with no browser bars;
  - it is supported by Edge, Chrome and Firefox on Windows;
  - no dependency.
  - A CSS overlay (`position: fixed; inset: 0`) would also work where the API is blocked (some iframes, iPhone Safari), but it needs its own Escape handling and stays inside the browser window. The button is only shown when `document.fullscreenEnabled` is true; if the browser refuses, the view simply stays normal.
- **What goes fullscreen:** the whole graph panel (`<section class="graph-panel">`), not only the canvas, so the **hops / max nodes** selects, the summary line and the details box stay usable.
  - **"← Back" and the related-skills panel are outside the graph panel**, so they are not visible in fullscreen. Clicking a skill still re-centres; Esc returns to the full page.
- **Size:** CSS `.graph-panel:fullscreen` turns the panel into a flex column, and the graph div takes the remaining height (`flex: 1`).
  - On the `fullscreenchange` event (enter, exit, Escape), the component waits one animation frame, then calls `fitToContainer(cy)` = `cy.resize()` + `cy.fit(padding 30)`.
  - That changes only the **view** (zoom and pan), so the graph fills the new box, centred. **The layout is not run again**, so the node positions stay the same.
  - A zoom or pan you made yourself is replaced by this fit. Keeping it on a box that changes size would leave the graph in a corner.
- **Unchanged:** click to re-centre (it stays fullscreen; the new layout fits the fullscreen box), Back, hover labels, the hops / max nodes limits, the related-skills panel, and the deterministic layout (`graphLayout.test.ts` unchanged and green).
- **Tests:** new `src/lib/fullscreen.test.ts` (5, no browser):
  - `toggleFullscreen` enters when nothing is fullscreen, exits when the panel is fullscreen, and passes a refusal on;
  - `isFullscreen`;
  - `fitToContainer` (headless Cytoscape) leaves every node position exactly unchanged, also when called twice (enter and exit).
- **Checks:**
  - ESLint, Prettier and TypeScript clean; Vitest **42 passed** (37 + 5); build OK (JS 641,491 bytes, CSS 3,836 bytes);
  - the frontend container was rebuilt; the served bundle contains `requestFullscreen` and `fullscreenchange`, the CSS contains `.graph-panel:fullscreen`; the API answers 200 via the frontend.
- **Not verified:** the real fullscreen in a browser. That needs a user click, so it cannot be tested from the command line. This is for the student (STUDY_GUIDE demo step 8b).

### Screenshots in the Documentation (no code changes)
- **Files** (checked in `docs/screenshots/`): `01-graph-explorer.png`, `02-skill-gap-input.png`, `03-skill-gap-learning-path-output.png`, `04-benchmark-warm.png`, `05-benchmark-cold.png`, `06-benchmark-ab-limitations.png`.
  - They are **PNG**: the extension and the file header (`89 50 4E 47`) agree, so they are not JPG. The exact names are used.
  - 760 kB in total, the largest 218 kB; none is ignored by `.gitignore`.
- **README "Demo Walkthrough":** the three scenarios plus the benchmark tab, each with its screenshot(s) and a caption that describes what is visible (relative paths `docs/screenshots/...`).
- **STUDY_GUIDE §7:** a link to the matching screenshot(s) after each tab block of the demo (paths `screenshots/...`, relative to `docs/`).
- **Link check:** every relative link and image in `README.md` and `docs/*.md` resolves to an existing file; there are no `.jpg` references.
- **Found in screenshot 06, NOT changed (no code changes requested):** in the A/B table the "winner" styling hits the wrong column.
  - In the row co-occurrence / large, the PostgreSQL time "13.90" is blue, while "Neo4j 1.48× faster" is not highlighted.
  - In the rows PostgreSQL wins, both the PostgreSQL time and the result are bold.
  - **Cause:** `styles.css` styles `td:nth-child(6)` / `(7)`. In the warm table column 6 is "Result", in the A/B table it is "Run 2: PostgreSQL".
  - **Proposed fix:** a class on the result cell instead of a column number. Screenshot 06 would then need to be taken again.
- PROGRESS: screenshots and the student's clean-clone test ticked; Phase 11 complete.

### Benchmark Tab: Winner Highlight on the Right Column (small fix, student's request)
- **Problem** (found in screenshot 06, see above): `styles.css` highlighted the winner by column number (`td:nth-child(6)` / `(7)`).
  - In the warm and cold tables column 6 is "Result", so that was correct (column 7 is the bars cell, which has no text).
  - In the A/B table column 6 is "Run 2: PostgreSQL" and the result is column 7. So in the row co-occurrence / large the PostgreSQL time "13.90" was blue and "Neo4j 1.48× faster" was not highlighted; in PostgreSQL rows both the time and the result were bold.
- **Fix:** the result cell gets `className="bench-result"` in both tables (`ComparisonTable` and `AbTable` in `BenchmarkResults.tsx`); the CSS now styles `tr.win-neo4j td.bench-result` (blue, bold) and `tr.win-postgres td.bench-result` (grey, bold). No column numbers left in the stylesheet, so a new or moved column cannot break it again.
- **Unchanged:** the data, the numbers, the winner logic (`compare`, `EQUAL_BAND`) and the look of the warm and cold tables ("about equal" rows still have no highlight).
- **Checks:** ESLint, Prettier and TypeScript clean; Vitest 42 passed; build OK; the frontend container was rebuilt and the served CSS contains the two `td.bench-result` rules and no `nth-child`.
- **Not verified here:** how it looks in the browser. Screenshot 06 is retaken by the student (same file name, so the README and STUDY_GUIDE links stay valid).

## Phase 12 — Study Guide: Review and Extension (final entry)

### What Was Checked
- **Tests re-run:**
  - backend 141 passed (50 unit, 63 API, 12 fixture graph, 16 ESCO data), coverage 97.40%;
  - frontend 42 passed (client 6, graph elements 5, phase 9 helpers 12, benchmark 9, layout 5, fullscreen 5); ESLint, Prettier and TypeScript clean; build 641,541 bytes of JS.
- **Demo numbers re-measured against the running API:**
  - Python: ESCO depth 1 → 1 result ("use scripting programming"); depth 4 → 23; co-occurrence → C++ first (Jaccard 0.92, 46 shared), 78 in total; both / depth 2 → JavaScript "both" (0.746);
  - software developer + Python: essential 0 / 24, optional 1 / 84 (1.2%); learning path 107 items, #1 "computer programming" (ESCO, 2 hops), #2 and #3 via co-occurrence;
  - `depth=9` → 422 with `query.depth`; an unknown occupation → 404; "use different communication channels" → 0 co-occurrence results.
- **Graph counts** (cypher-shell, for the new exercises): Skill 13,939, Occupation 3,039, SkillGroup 640, ISCOGroup 619; REQUIRES_SKILL 126,051, BROADER_THAN 20,819, RELATED_TO 5,818, PART_OF 3,648; software developer 24 essential + 84 optional; Python required by 49 occupations.
- **Other numbers traced** to BUILD_LOG, BENCHMARK.md or an ADR: import times, fixed cost per query, cold start, A/B results, layout measurement, system sizes, benchmark settings (3 skills per class, seed 42, 10 + 100 runs, 3 cold rounds).

### Fixed in `docs/STUDY_GUIDE.md` (10 items)
1. Sources: "ADR-001 t/m ADR-011" → ADR-015.
2. The status line: all phases done, screenshots present.
3. "neighbourhood for the later frontend" → "for the frontend".
4. Unit tests 48 → 50 (the two config tests were added later).
5. Weakness "no screenshots in the repo" removed (there are six now).
6. Coverage and CI counts were under "what the Benchmark tab computes"; moved to "Tests".
7. "first query after a restart ~0.7 s" → the measured 759 ms.
8. Demo step 16 was marked "not tested in a browser"; the student tested it in Phase 10 (and made screenshots 04–06). Only Swagger (steps 17–18) is still untested in a browser.
9. "Not supported by the repo" list updated accordingly, plus the Phase 12 questions the student answers in their own words.
10. Bundle "640 kB" → "about 640 kB (641,541 bytes at the last build)".

### Added
- **§4:** six questions with model answers: Cypher injection, sync `def` endpoints, `MERGE` vs `CREATE`, a bug you found yourself (CI env variable, nginx IP, gitignored `lib/`), what CI does and does not test, the way to production.
- **§5:** weakness "CI does not build the Docker images; no deploy".
- **§9 Cypher basics:** the building blocks with where they are used, the project's own ESCO-related, co-occurrence and import queries explained line by line, and four exercises for Neo4j Browser with their checked results.
  - One claim was corrected while writing: `PROFILE` was *not* used for the measurements; only the PostgreSQL plans were checked, with `EXPLAIN ANALYZE` (ADR-009).
- **§10 Docker and CI explained:** image / container / volume / network, the five Compose services, the multi-stage Dockerfiles, layer caching, the allow-list `.dockerignore`, nginx, the two CI jobs, and the commands to know.
- **§11 one-page cheat sheet.**
- The §7 numbering is unchanged, so the README link "STUDY_GUIDE.md §7" still points to the demo script. Link check: every relative link in `README.md` and `docs/` resolves.

### Comment Fixed (student's decision)
- `frontend/src/lib/graphLayout.ts` said the layout gave "14–18" close node pairs. That is the result of candidate C during the comparison; the log records 13–17 for the final settings (see "Graph Explorer Readability Fix" above). The comment now says 13–17, the same as the study guide. Comment only, no code change; ESLint and Prettier clean.

### Open for the Student
- Test demo steps 17–18 in Swagger UI in a browser.
- Prepare the link with TechWolf (not in the repo).
- Answer the Phase 12 questions from memory.
