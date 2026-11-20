# Progress Tracker

> Checklist of all phases and tasks. Updated after each task is completed.

**Interview:** TechWolf, Friday 27 November 2026. Backend phases 1–7 are done and pushed (CI green).
**Order agreed with the student:** interview study guide (`docs/STUDY_GUIDE.md`, in Dutch) first, frontend (phases 8–10) after that.

## Interview Study Guide (before the frontend)
- [x] `docs/STUDY_GUIDE.md` (Dutch): pitches, architecture, ADR summary, model answers, weaknesses, key numbers, demo script, phrases
- [x] ADR-001 / ADR-002 corrected where they contradicted the measurements or the code (update sections)
- [ ] Student: test the demo script via Swagger UI (only curl was tested)
- [ ] Student: prepare "how does this relate to TechWolf" (not in the repo)

---

## Phase 0: Repository & Infrastructure Setup ✅
- [x] Create `docker-compose.yml` with Neo4j, PostgreSQL, and API placeholder
- [x] Create `.env.example` with all required environment variables
- [x] Create `backend/Dockerfile` (multi-stage)
- [x] Create `backend/pyproject.toml` with dependencies and ruff config
- [x] Create `backend/app/main.py` — minimal FastAPI app with health endpoint
- [x] Create `backend/app/config.py` — settings from environment
- [x] Create `.gitignore`
- [x] Create `.github/workflows/ci.yml`
- [x] Create `README.md`
- [x] Create `docs/` folder structure with templates
- [x] Verify `docker compose up` starts Neo4j and Postgres (verified by student)
- [x] Verify API health endpoint responds (verified by student)
- [x] Add `CLAUDE.md` with session-start instructions and working rules

## Phase 1: ESCO Data Acquisition & Inspection ✅
- [x] Create `scripts/download_esco.py` (instructions / verification)
- [x] Download ESCO CSV files (v1.2.1, English)
- [x] Place CSV files in `data/` directory
- [x] Create `scripts/inspect_esco.py`
- [x] Run inspection script, save output (16/16 checks pass)
- [x] Document findings in BUILD_LOG.md
- [x] ADR-003 (ESCO version), glossary terms, plan section 4 updated with real values
- [x] Decide how to handle the sparse, directed skill-skill relations (student: option D, simple form)

## Phase 2: Graph Modelling & Neo4j Import ✅
- [x] ADR-003 updated: version confirmed by student
- [x] Co-occurrence threshold analysis (`scripts/analyse_cooccurrence.py`) + ADR-004
- [x] ADR-005 (RELATED_TO direction), ADR-006 (import strategy)
- [x] PROJECT_PLAN sections 4, 5.3, 5.5, 6, phase tasks and risk #5 updated; later ADRs renumbered (007–012)
- [x] Create `scripts/import_neo4j.py` (idempotent import)
- [x] Run import script (22.7 s)
- [x] Verify with sanity queries (`scripts/verify_import.py`, 24/24 checks)
- [x] Document actual counts in BUILD_LOG.md
- [x] Test idempotency (re-run: identical counts, 24/24 checks)
- [x] README: real file names and import commands

## Phase 3: Backend API — Related Skills ✅
- [x] Create `backend/app/database.py` (Neo4j driver setup)
- [x] Create Pydantic models for skills
- [x] Create `skill_service.py` (search, related with `source=esco|cooccurrence|both`, get_by_uri)
- [x] Create `skills` router with endpoints
- [x] Register router in `main.py` (+ standard error format, driver in lifespan)
- [x] Test manually against the Docker API (curl; `/docs` responds 200) — Swagger click-through: student
- [x] Write unit tests (`test_skill_service.py`)
- [x] Write API tests (`test_routers/test_skills_router.py`)
- [x] Integration tests against real Neo4j, skipped when unavailable (`tests/integration/`)

## Phase 4: Backend API — Skill Gap ✅
- [x] Create Pydantic models for occupations and skill gap (+ shared `models/base.py`)
- [x] Create `occupation_service.py`
- [x] Create `gap_service.py` (+ `services/errors.py`, shared `services/fulltext.py`, `database.read`)
- [x] Create `occupations` router
- [x] Create `skill_gap` router
- [x] Register routers
- [x] Write tests (unit, API, integration; shared `tests/fakes.py`)
- [x] ADR-007 (Python set logic, validation, null percentage)
- [x] Manual test against Docker API (curl)

## Phase 5: Backend API — Learning Path ✅
- [x] Create `path_service.py` (tiers: ESCO ≤ 2 hops → co-occurrence → none; 2 batched queries)
- [x] Create `learning_path` router
- [x] Handle edge cases (disconnected skills → "none", empty current skills, no missing skills)
- [x] Register router
- [x] Write tests (unit, API, integration)
- [x] ADR-008 (proximity tiers and batching)
- [x] Manual test against Docker API (curl) + timing of the largest occupation

## Phase 6: PostgreSQL Benchmark ✅
- [x] Create `scripts/import_postgres.py` (same loaders as Neo4j; counts verified vs CSV and Neo4j)
- [x] Create `scripts/benchmark_queries.py` (API Cypher + equivalent SQL) and `scripts/run_benchmark.py`
- [x] Harness test (`--quick`)
- [x] Run benchmark (warm + 3 cold rounds) + warm repeat run for reproducibility
- [x] Write `docs/BENCHMARK.md` with analysis
- [x] ADR-009 (method, results, when to choose which)
- [x] Follow-ups moved to Phase 7 (student): `session.run` and pinning the Neo4j image

## Phase 7: Backend Hardening ✅
- [x] `session.run` (auto-commit) in `database.read`, measured A/B (ADR-011, BENCHMARK.md §9)
- [x] Pin Neo4j image `neo4j:5.26.33-community` (compose + CI). PostgreSQL left on `16-alpine`: the `16.16-alpine` tag is a different image build than the one benchmarked
- [x] Review and improve error handling (one format for 404/405/422/503/500)
- [x] Add structured logging (key=value, request middleware)
- [x] Add input validation edge cases (ESCO URI format, max 500 skills, path URIs)
- [x] Create test fixtures (`conftest.py`, `tests/graph_fixture/`, `neo4j-test` compose profile)
- [x] Write comprehensive unit tests (incl. `test_occupation_service.py`, neighbourhood)
- [x] Write integration tests (fixture graph end-to-end; ESCO data local)
- [x] Write API/router tests (`test_errors_and_validation.py`)
- [x] Ensure ruff passes clean (backend + scripts)
- [x] Ensure all tests pass with ≥80% coverage (97% local, 96% without databases)
- [x] Update CI pipeline (scripts lint, Neo4j service container, coverage gate) — GitHub Actions green, verified by the student after push
- [x] Add neighbourhood endpoint
- [x] Update README.md
- [x] ADR-010 (test strategy), ADR-011 (auto-commit reads)

## Phase 8: Frontend — Project Setup & Graph Explorer ✅ (demo steps 1–9 tested in the browser by the student)
- [x] Initialise React + Vite + TypeScript project (hand-written config, exact versions; ADR-013)
- [x] Configure ESLint + Prettier (ESLint 9 flat config)
- [x] Create `frontend/Dockerfile` (multi-stage: node 20.17.0 → nginx 1.27.5, with `/api` proxy)
- [x] Add frontend to `docker-compose.yml` (http://localhost:3000)
- [x] Create API client (`client.ts`) + Vitest tests
- [x] Create TypeScript types (all endpoints)
- [ ] ~~Create tab layout~~ — moved to Phase 9 (one screen in Phase 8; no empty tabs)
- [x] Create `SkillSearch` component (debounced, race-safe)
- [x] Create `GraphExplorer` component with Cytoscape.js (used directly; ADR-012)
- [x] Extra: `RelatedSkills` panel (esco / cooccurrence / both) for the demo story
- [x] Test via dev proxy and Docker/nginx with curl (search, neighbourhood, related, 422, SPA fallback)
- [x] Test manually IN A BROWSER: search, graph, click to re-centre, Back, source switch — done by the student (demo steps 1–9)
- [x] Update CI with frontend job (lint, Prettier, typecheck, tests, build)
- [x] ADR-012, ADR-013; STUDY_GUIDE demo updated for the frontend

## Phase 9: Frontend — Skill Gap & Learning Path Tab ✅ (demo steps 10–15 tested in the browser by the student)
- [x] Create tab layout (moved from Phase 8; plain state, no router; gap tab kept mounted)
- [x] Create `SkillGap` component(s): `SkillGapTab` (inputs + state) and `SkillGapResult`
- [x] Create `LearningPath` component: `LearningPathResult` (rank, proximity, closest skill, reason)
- [x] Generic `SearchBox` (replaces `SkillSearch`), used for skills and occupations
- [x] Handle loading, error, and empty states (`describeError` + `ErrorMessage`, retry for 0/5xx)
- [x] Unit tests for the helpers (22 frontend tests in total)
- [x] Checked with curl via nginx: gap, path, 404, 422, 503 (Neo4j stopped), 504 (API stopped)
- [x] Test manually IN A BROWSER: full demo (STUDY_GUIDE §7), incl. 503 with Neo4j stopped — done by the student
- [x] ADR-014; STUDY_GUIDE: full demo via the frontend

## Phase 10: Frontend — Results Tab ✅ (tested in the browser by the student)
- [x] Create `BenchmarkResults` component — tables + CSS bars, no Recharts (ADR-015)
- [x] Data from the committed result files at build time (no endpoint, no hand-typed numbers)
- [x] Show conclusion, limitations and "absolute times differ per session" (computed drift)
- [ ] ~~Create Decisions section~~ — left out (student: benchmark only; ADRs are in docs/)
- [ ] ~~Create Test Results section~~ — left out (test counts are not in a result file)
- [x] Style the tab
- [x] Tests: `benchmark.test.ts` (9); 31 frontend tests in total
- [x] Docker: build context = repo root, root `.dockerignore`; dev server `fs.allow`
- [x] Test manually IN A BROWSER: Results tab (STUDY_GUIDE §7 step 16) — done by the student
- [x] ADR-015; STUDY_GUIDE updated

## Phase 11: Final Polish ✅
- [x] Verify `docker compose up --build` works end-to-end — clean copy, separate Compose project, empty volumes: import + 24/24 checks, API + frontend OK
- [x] Create demo setup script (`scripts/demo_setup.py`)
- [x] Verify data volume persistence (`down` + `up`: 13,939 skills, 126,051 PostgreSQL rows kept)
- [x] Create demo walkthrough (README "Demo Walkthrough" + STUDY_GUIDE §7)
- [x] Screenshots in `docs/screenshots/` — made by the student (6 PNG files, 760 kB), linked in README "Demo Walkthrough" and STUDY_GUIDE §7
- [x] Benchmark tab: winner highlight on the result cell (class `bench-result`) instead of column 6/7, which hit the PostgreSQL time in the A/B table — screenshot 06 to be retaken by the student
- [x] Final README review (tested the commands; fixed: three tabs, Python required for the import, driver install step, ports, Windows `copy`, `psycopg2` for the benchmark, `ruff` missing from dev extras)
- [x] Final linting pass (ruff backend + scripts, ESLint, Prettier, TypeScript)
- [x] Final test pass (139 backend, 31 frontend at that moment; `pip install -e ".[dev]"` + tests in a clean venv). After the later Phase 11 changes: 141 backend, 42 frontend
- [x] Review all docs (ADR references, links, numbers in the study guide, stale texts)
- [x] Check git for secrets, data and large files (none; only local default passwords, documented)
- [x] Clean clone from GitHub + following the README on the student's machine — done by the student, works
- [x] Removal candidates — student's decisions carried out (BUILD_LOG "Phase 11 — Clean-up"): `pytest-asyncio` removed; `psycopg2-binary` out of the API (kept for host scripts); unused `postgres_*` settings removed; API no longer gets PostgreSQL variables or waits for PostgreSQL; dependencies installed from `pyproject.toml` only (Dockerfile + CI); `download_esco.py` kept, its "checks only, downloads nothing" made explicit; plan §5.7 kept
- [x] Found while checking: `.env` from `.env.example` made `app.config` crash (`extra="forbid"`) — fixed with `extra="ignore"` + regression test
- [x] Graph Explorer fullscreen (student's request): Fullscreen API on the graph panel, Esc exits, view refit without a new layout
- [x] Graph Explorer readability fix (student's request): edge and occupation labels on hover, long skill names cut with "…", roomier `cose` layout (measured); click, Back and limits unchanged
- [x] nginx kept the API container's old IP after `docker compose up -d --build api` (502 until frontend restart) — fixed with option (a), student's choice: Docker DNS resolver in `nginx.conf`; reproduced before, proven after (BUILD_LOG)

## Phase 12: Study Guide (one Dutch guide: `docs/STUDY_GUIDE.md`) ✅
- [x] Delete the unused `STUDY_GUIDE.en.md` / `STUDY_GUIDE.nl.md` templates (student's decision)
- [x] Keep `docs/STUDY_GUIDE.md` up to date after every phase (done per phase; final state checked in Phase 12)
- [x] Review for accuracy against the repo: tests re-run (141 backend, 97% coverage; 42 frontend), demo numbers re-measured against the running API, numbers traced to BUILD_LOG / BENCHMARK.md / ADRs; 10 stale or wrong items fixed (BUILD_LOG)
- [x] Extend: §9 Cypher basics with the project's own queries, §10 Docker and CI explained, §11 one-page cheat sheet, 6 extra interview questions in §4
- [ ] Student: answer the Phase 12 questions in your own words (pitch from memory, a random question from §4, the most important lesson, what you would do differently, the link with TechWolf)

## Phase X (Optional): Extension — Embeddings
- [ ] Research embedding options
- [ ] Pre-compute embeddings
- [ ] Add `/similar` endpoint
- [ ] Add comparison analysis
- [ ] Update frontend
