# Progress Tracker

> Checklist of all phases and tasks. Updated after each task is completed.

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
- [ ] Verify `docker compose up` starts Neo4j and Postgres — **TO DO by student** (run `docker compose up -d neo4j postgres`)
- [ ] Verify API health endpoint responds — **TO DO by student** (run `docker compose up -d api` then `curl http://localhost:8000/api/v1/health`)

## Phase 1: ESCO Data Acquisition & Inspection
- [ ] Create `scripts/download_esco.py` (instructions / verification)
- [ ] Download ESCO CSV files
- [ ] Place CSV files in `data/` directory
- [ ] Create `scripts/inspect_esco.py`
- [ ] Run inspection script, save output
- [ ] Document findings in BUILD_LOG.md

## Phase 2: Graph Modelling & Neo4j Import
- [ ] Create `scripts/import_neo4j.py` (idempotent import)
- [ ] Run import script
- [ ] Verify with sanity queries
- [ ] Document actual counts in BUILD_LOG.md
- [ ] Test idempotency (re-run without duplicates)

## Phase 3: Backend API — Related Skills
- [ ] Create `backend/app/database.py` (Neo4j driver setup)
- [ ] Create Pydantic models for skills
- [ ] Create `skill_service.py` (search, related, get_by_uri)
- [ ] Create `skills` router with endpoints
- [ ] Register router in `main.py`
- [ ] Test manually with Swagger UI
- [ ] Write unit tests
- [ ] Write API tests

## Phase 4: Backend API — Skill Gap
- [ ] Create Pydantic models for occupations and skill gap
- [ ] Create `occupation_service.py`
- [ ] Create `gap_service.py`
- [ ] Create `occupations` router
- [ ] Create `skill_gap` router
- [ ] Register routers
- [ ] Write tests

## Phase 5: Backend API — Learning Path
- [ ] Create `path_service.py`
- [ ] Create `learning_path` router
- [ ] Handle edge cases (disconnected skills, empty input)
- [ ] Register router
- [ ] Write tests

## Phase 6: PostgreSQL Benchmark
- [ ] Create `scripts/import_postgres.py`
- [ ] Create `scripts/run_benchmark.py`
- [ ] Run benchmark
- [ ] Write `docs/BENCHMARK.md` with analysis

## Phase 7: Backend Hardening
- [ ] Review and improve error handling
- [ ] Add structured logging
- [ ] Add input validation edge cases
- [ ] Create test fixtures (`conftest.py`)
- [ ] Write comprehensive unit tests
- [ ] Write integration tests
- [ ] Write API/router tests
- [ ] Ensure ruff passes clean
- [ ] Ensure all tests pass with ≥80% coverage
- [ ] Update CI pipeline
- [ ] Add neighbourhood endpoint
- [ ] Update README.md

## Phase 8: Frontend — Project Setup & Graph Explorer
- [ ] Initialise React + Vite + TypeScript project
- [ ] Configure ESLint + Prettier
- [ ] Create `frontend/Dockerfile` (multi-stage with nginx)
- [ ] Add frontend to `docker-compose.yml`
- [ ] Create API client (`client.ts`)
- [ ] Create TypeScript types
- [ ] Create tab layout
- [ ] Create `SkillSearch` component
- [ ] Create `GraphExplorer` component with Cytoscape.js
- [ ] Test manually
- [ ] Update CI with frontend lint

## Phase 9: Frontend — Skill Gap & Learning Path Tab
- [ ] Create `SkillGap` component
- [ ] Create `LearningPath` component
- [ ] Handle loading, error, and empty states
- [ ] Test manually

## Phase 10: Frontend — Results Tab
- [ ] Create `BenchmarkResults` component with Recharts
- [ ] Create Decisions section
- [ ] Create Test Results section
- [ ] Style the tab

## Phase 11: Final Polish
- [ ] Verify `docker compose up --build` works end-to-end
- [ ] Create demo setup script
- [ ] Verify data volume persistence
- [ ] Create demo walkthrough with screenshots
- [ ] Final README review
- [ ] Final linting pass
- [ ] Final test pass
- [ ] Review all docs

## Phase 12: Study Guide
- [ ] Write `docs/STUDY_GUIDE.en.md`
- [ ] Translate to `docs/STUDY_GUIDE.nl.md`
- [ ] Review both for completeness

## Phase X (Optional): Extension — Embeddings
- [ ] Research embedding options
- [ ] Pre-compute embeddings
- [ ] Add `/similar` endpoint
- [ ] Add comparison analysis
- [ ] Update frontend
