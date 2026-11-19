# PROJECT PLAN — Skills Graph

> **Status:** PLANNING — no code has been written yet.
> **Last updated:** 2026-11-13

---

## Table of Contents

1. [Project Summary](#1-project-summary)
2. [Architecture Overview](#2-architecture-overview)
3. [Tech Stack](#3-tech-stack)
4. [Graph Data Model](#4-graph-data-model)
5. [API Design](#5-api-design)
6. [Algorithms](#6-algorithms)
7. [Benchmark Design](#7-benchmark-design)
8. [Repository Structure](#8-repository-structure)
9. [Phases](#9-phases)
10. [Documentation System](#10-documentation-system)
11. [Agent Working Rules](#11-agent-working-rules)
12. [Risks and Mitigations](#12-risks-and-mitigations)
13. [Open Questions for the Student](#13-open-questions-for-the-student)

---

## 1. Project Summary

**Skills Graph** is a small-scale skills intelligence system built on the open ESCO dataset (European Skills, Competences, Qualifications and Occupations). Occupations and skills are stored as nodes in a Neo4j graph database, connected by typed relationships (essential, optional, related). A Python/FastAPI backend answers three questions: (1) which skills are related to a given skill (multi-hop traversal), (2) what is the skill gap between a person's current skills and a target occupation, and (3) in what order should missing skills be learned, based on graph proximity. A benchmark compares graph traversal performance between Neo4j (Cypher) and PostgreSQL (recursive CTEs) at increasing depth to provide evidence for when a graph database is the right tool. A React frontend visualises a bounded subgraph, displays skill gap results, and shows benchmark charts.

### Goals

- Build a working, end-to-end system that demonstrates graph database modelling, querying, and API design on a real dataset.
- Produce a defensible portfolio project: every technology choice has a documented justification, every algorithm is explainable, and an honest benchmark supports the "why graph database" argument.
- Create comprehensive documentation that enables the student to present and defend the project in a technical interview.

### Non-Goals

- **No machine learning, no LLM, no RAG** in the core scope. Intelligence comes from graph structure, not from models.
- **No full graph rendering.** The frontend always shows a bounded neighbourhood (1–2 hops, capped at ~100 nodes). Rendering 14,000+ nodes in a browser is neither useful nor performant.
- **No production deployment.** The system runs locally via Docker Compose. No cloud hosting, no authentication, no rate limiting.
- **No real user profiles or persistence of user data.** Skill lists are passed as request parameters, not stored.
- **No ESCO data modifications.** The dataset is imported read-only; the system does not allow creating, editing, or deleting skills or occupations.

---

## 2. Architecture Overview

```
┌──────────────────────────────────────────────────────────────┐
│                        Docker Compose                        │
│                                                              │
│  ┌──────────┐    ┌──────────────┐    ┌──────────────────┐    │
│  │          │    │              │    │                  │    │
│  │  React   │───▶│  FastAPI     │───▶│  Neo4j           │    │
│  │ Frontend │    │  Backend     │    │  (graph DB)      │    │
│  │ :3000*   │    │  :8000       │    │  :7474 / :7687   │    │
│  │          │    │              │    │                  │    │
│  └──────────┘    │              │    └──────────────────┘    │
│                  │              │                            │
│                  │              │    ┌──────────────────┐    │
│                  │              │───▶│  PostgreSQL      │    │
│                  │              │    │  (benchmark only) │    │
│                  └──────────────┘    │  :5432           │    │
│                                     └──────────────────┘    │
└──────────────────────────────────────────────────────────────┘

Data flow:
1. ESCO CSV files → Python import script → Neo4j (primary store)
2. ESCO CSV files → Python import script → PostgreSQL (benchmark baseline)
3. User opens frontend → React app fetches from FastAPI endpoints
   (*Docker: nginx on :3000 serves the app and proxies /api; development: Vite on :5173 — Phase 8)
4. FastAPI executes Cypher queries against Neo4j → returns JSON
5. Benchmark harness runs same logical queries against both DBs → stores results as JSON/CSV
```

### Component Responsibilities

| Component | Responsibility |
|-----------|---------------|
| **Neo4j** | Primary data store. All three API queries run against it. Stores the full ESCO graph (occupations, skills, relationships). |
| **PostgreSQL** | Benchmark baseline only. Contains the same data in relational tables. Not used by the API at runtime. |
| **FastAPI backend** | REST API with three endpoints (related skills, skill gap, learning path). Also serves benchmark results. Validates input with Pydantic. |
| **React frontend** | Three tabs: Graph Explorer (bounded subgraph visualisation), Skill Gap & Learning Path (interactive form + results), Results (benchmark charts, test summary, decision log). |
| **Import scripts** | Idempotent Python scripts that parse ESCO CSVs and load data into Neo4j and PostgreSQL. Run once (or re-run safely). |
| **Benchmark harness** | Python script that runs identical logical queries against both databases at configurable depths, measures latency, and writes results to files. |

---

## 3. Tech Stack

### Chosen Technologies

| Technology | What It Is | Why Chosen | Alternatives Considered | Why Alternatives Were NOT Chosen |
|---|---|---|---|---|
| **Neo4j 5.x** (Docker: `neo4j:5.26.33-community`, pinned in Phase 7) | Graph database storing data as nodes, relationships, and properties. Queried with Cypher. | The entire project is about graph traversal. Neo4j is the most widely adopted graph database, has excellent documentation and a mature Python driver. (The original claim "is what TechWolf uses" was never verified — see the ADR-001 update.) Variable-length path queries (`[:REL*1..N]`) are first-class in Cypher, whereas they require recursive CTEs in SQL. | **ArangoDB** (multi-model), **Amazon Neptune** (managed), **Memgraph** (in-memory, Cypher-compatible) | ArangoDB adds multi-model complexity not needed here. Neptune requires AWS and is not free. Memgraph is viable but has a much smaller community, fewer learning resources, and the Docker image is less battle-tested. |
| **Python 3.12** | General-purpose language. Used for backend, import scripts, and benchmark harness. | The student has strong Python experience. The Neo4j official Python driver (`neo4j`) is well-documented. FastAPI is Python-native. | **Node.js/TypeScript**, **Go**, **Java** | Node.js would mean one language for everything, but the student's strongest backend language is Python, and the Neo4j Python driver is excellent. Go and Java are overkill for this scale and the student has less experience with them. |
| **FastAPI 0.115+** | Async Python web framework with automatic OpenAPI docs, dependency injection, and Pydantic integration. | Provides automatic request validation, interactive Swagger docs (`/docs`), and async support. Well-documented, widely used, easy to test. | **Flask**, **Django REST Framework** | Flask lacks built-in validation and OpenAPI generation, requiring extra libraries (marshmallow, flask-restx). Django is too heavy — it includes an ORM, admin panel, and template engine none of which are needed here. |
| **Pydantic v2** | Data validation and serialisation library using Python type hints. | Already integrated into FastAPI. Provides clear request/response schemas, automatic validation, and generates JSON Schema for docs. | **dataclasses + manual validation**, **attrs** | Manual validation is error-prone and tedious. Pydantic is the FastAPI standard and handles edge cases (type coercion, nested models, custom validators). |
| **neo4j (Python driver) 5.x** | Official Neo4j driver for Python. Manages connections, sessions, transactions, and result mapping. | Official, well-documented, supports both sync and async, handles connection pooling. | **py2neo**, **neomodel** (ORM) | py2neo is a community project with slower update cycles and occasional compatibility issues with new Neo4j versions. Neomodel adds an ORM layer that hides Cypher, making queries less transparent and harder to explain. |
| **PostgreSQL 16** (Docker: `postgres:16-alpine`) | Relational database. Used only as the benchmark baseline. | The most capable open-source RDBMS. Supports recursive CTEs needed for multi-hop queries. The benchmark comparison is "graph DB vs relational DB", and PostgreSQL is the gold standard for relational. | **MySQL**, **SQLite** | MySQL's CTE support is less mature (no `LATERAL`, weaker optimiser for recursive queries). SQLite is embedded and doesn't represent a "real" RDBMS benchmark. |
| **Docker + Docker Compose** | Containerisation and multi-service orchestration. | One `docker compose up` starts everything: Neo4j, PostgreSQL, backend, frontend. Eliminates "works on my machine" problems. The student has Docker experience. | **Podman**, **manual installation** | Podman is compatible but less widely documented in tutorials. Manual installation creates environment inconsistencies and makes the project harder to demo. |
| **pytest** | Python test framework. | De facto standard for Python testing. Simple syntax, powerful fixtures, good plugin ecosystem (pytest-asyncio for async tests). | **unittest**, **nose2** | unittest is verbose (class-based). nose2 is less actively maintained. pytest is the community standard. |
| **React 18 + Vite + TypeScript** | Frontend framework, build tool, and type system. | React is the most widely used frontend framework, ensuring plenty of documentation and employability value. Vite provides fast HMR and simple config. TypeScript adds type safety, which helps document the API contract in the frontend. | **Vue + Vite**, **Svelte**, **plain HTML/JS** | Vue and Svelte are viable but React has a larger ecosystem and is more commonly expected by employers. Plain HTML/JS would require manual DOM management and is harder to maintain. |
| **Cytoscape.js** (used directly with a React ref — Phase 8, ADR-012; the `react-cytoscapejs` wrapper was not used) | Graph visualisation library for the browser. | **Chosen over react-force-graph** because: (1) it provides multiple deterministic layout algorithms (cose, breadthfirst, concentric) that produce clean, readable graphs, which matters for a small bounded subgraph; (2) it has built-in graph-theory utilities (shortest path, neighbourhood selection) that align with the project's graph concepts; (3) its CSS-like styling system makes node/edge styling straightforward; (4) it is canvas-based and performs well for the node counts we deal with (≤100 nodes). | **react-force-graph**, **D3.js**, **vis.js** | react-force-graph excels at large-scale physics simulations and 3D, but we need a clean, static-ish layout for a small subgraph — force-directed layouts produce messy results with <50 nodes. D3.js is low-level and requires significant custom code. vis.js is less actively maintained. |
| **Recharts** | React charting library built on D3. | Simple declarative API for bar and line charts (benchmark results). Well-documented, React-native, handles responsive sizing. | **Chart.js (via react-chartjs-2)**, **Nivo**, **Victory** | Chart.js requires a canvas wrapper and is less React-idiomatic. Nivo is heavier than needed. Victory has a steeper API. Recharts is the simplest for basic charts. |
| **Ruff** | Python linter and formatter (replaces flake8, isort, black). | Single tool for linting and formatting. Extremely fast (written in Rust). Configured via `pyproject.toml`. | **flake8 + black + isort** | Three separate tools with three configs. Ruff replaces all three with one tool and one config, and runs 10–100x faster. |
| **ESLint + Prettier** | JavaScript/TypeScript linter and formatter. | Standard tooling for React/TypeScript projects. ESLint catches bugs and enforces style, Prettier handles formatting. | **Biome** | Biome is promising but newer and less widely adopted. ESLint + Prettier are the industry standard and have better plugin support. |
| **GitHub Actions** | CI/CD platform. | The repo is on GitHub. GitHub Actions is free for public repos, well-documented, and YAML-based. Runs linting, tests, and builds on every push. | **GitLab CI**, **CircleCI** | GitLab CI requires GitLab. CircleCI is third-party. GitHub Actions is the native choice for GitHub repos. |

### Honest Weaknesses

| Technology | Known Weakness |
|---|---|
| **Neo4j Community** | No role-based access control, no clustering, no online backup. Fine for a portfolio project, but a production system would need Enterprise or Aura. |
| **Neo4j** (general) | Slower than relational DBs for simple key-value lookups and aggregations. Memory-hungry for large datasets. The Cypher query language has a learning curve. |
| **FastAPI** | Async is opt-in and requires async drivers. The Neo4j Python driver supports async but adds complexity. We will use synchronous operations for simplicity and document why. |
| **Cytoscape.js** | The `react-cytoscapejs` wrapper sometimes lags behind core Cytoscape updates. No 3D support. Canvas rendering can be less smooth than WebGL for very large graphs (not an issue here with ≤100 nodes). |
| **Docker Compose** | Adds a layer of indirection for debugging. Service startup order needs handling (Neo4j takes 10–15s to become ready). |

---

## 4. Graph Data Model

### ESCO Dataset Summary

| Fact | Value |
|---|---|
| **Version** | ESCO v1.2.1 (last update 10/12/2025), English CSV — confirmed by the student at download (2026-11-19), see ADR-003 |
| **Source** | https://esco.ec.europa.eu → Download section → CSV format, English |
| **Licence** | Commission Decision 2011/833/EU — free reuse with attribution: *"This service uses the ESCO classification of the European Commission."* Must indicate if data is modified. |
| **Occupations** | 3,039 distinct occupations (conceptType `Occupation`; 3,043 rows, 4 URIs duplicated) + 619 ISCO groups (conceptType `ISCOGroup`) |
| **Skills** | 13,939 distinct skills (conceptType `KnowledgeSkillCompetence`; 13,960 rows, 21 URIs duplicated) + 640 skill groups (conceptType `SkillGroup`) |
| **Occupation–Skill relations** | 126,051 rows: 67,600 essential + 58,451 optional (verified Phase 1) |
| **Skill–Skill relations** | 5,818 rows: 5,629 optional + 189 essential. DIRECTED (`esco:relatedEssentialSkill` / `esco:relatedOptionalSkill`), not symmetric `skos:related`. Sparse: see BUILD_LOG Phase 1 (verified Phase 1) |
| **Skill hierarchy** | `broaderRelationsSkillPillar_en.csv` — 20,819 rows (skill→group 13,723, skill→skill 6,460, group→group 636) |
| **Occupation hierarchy** | `broaderRelationsOccPillar_en.csv` — 3,648 rows (occupation→ISCO 1,791, occupation→occupation 1,248, ISCO→ISCO 609) |
| **In Neo4j after import (Phase 2, verified)** | Nodes: 3,039 Occupation, 13,939 Skill, 619 ISCOGroup, 640 SkillGroup (18,237). Relationships: 126,051 REQUIRES_SKILL, 5,818 RELATED_TO, 20,819 BROADER_THAN, 3,648 PART_OF (156,336). Identical after a second run. |

### CSV Files Used

| File | What We Import | Key Columns |
|---|---|---|
| `occupations_en.csv` | Occupation nodes | `conceptUri`, `conceptType` (`Occupation`), `iscoGroup` (4-digit code), `preferredLabel`, `description`, `code` |
| `skills_en.csv` | Skill/Knowledge nodes | `conceptUri`, `conceptType` (`KnowledgeSkillCompetence`), `skillType`, `reuseLevel`, `preferredLabel`, `description` |
| `occupationSkillRelations_en.csv` | REQUIRES_SKILL relationships | `occupationUri`, `skillUri`, `relationType` (essential/optional), `skillType` |
| `skillSkillRelations_en.csv` | Skill→skill relationships (directed) | `originalSkillUri`, `originalSkillType`, `relationType` (essential/optional), `relatedSkillType`, `relatedSkillUri` |
| `broaderRelationsSkillPillar_en.csv` | BROADER_THAN relationships (skill hierarchy) | `conceptType`, `conceptUri`, `broaderType`, `broaderUri` |
| `broaderRelationsOccPillar_en.csv` | PART_OF relationships (occupation hierarchy) | `conceptType`, `conceptUri`, `broaderType`, `broaderUri` |
| `ISCOGroups_en.csv` | ISCOGroup nodes (top-level occupation groupings) | `conceptUri`, `code`, `preferredLabel`, `description` |
| `skillGroups_en.csv` | SkillGroup nodes | `conceptUri`, `preferredLabel`, `description`, `code` |

> **Note:** Column names verified against the real ESCO v1.2.1 headers in Phase 1 (`scripts/download_esco.py` checks them). Differences from the original research are listed in BUILD_LOG.md, Phase 1.

### Node Labels and Properties

```
(:Occupation {
    uri: String        -- ESCO concept URI (unique identifier, indexed)
    preferredLabel: String  -- e.g. "Software developer"
    description: String     -- full ESCO description (nullable)
    iscoGroup: String       -- ISCO-08 code, e.g. "2512"
})

(:Skill {
    uri: String        -- ESCO concept URI (unique identifier, indexed)
    preferredLabel: String  -- e.g. "Python programming"
    description: String     -- full ESCO description (nullable)
    skillType: String       -- "skill/competence" or "knowledge"
    reuseLevel: String      -- "transversal", "cross-sector", "sector-specific", "occupation-specific"
})

(:ISCOGroup {
    uri: String        -- ESCO concept URI (unique identifier, indexed)
    code: String       -- ISCO-08 code, e.g. "25"
    preferredLabel: String  -- e.g. "Information and communications technology professionals"
    description: String
})

(:SkillGroup {
    uri: String        -- ESCO concept URI (unique identifier, indexed)
    preferredLabel: String
    description: String
})
```

### Relationship Types

```
(:Occupation)-[:REQUIRES_SKILL {relationType: "essential" | "optional"}]->(:Skill)
    -- An occupation requires a skill. relationType is stored as a property to
    -- distinguish essential from optional without needing two relationship types.
    -- WHY a property instead of two separate relationship types (REQUIRES_ESSENTIAL,
    -- REQUIRES_OPTIONAL): fewer relationship types simplifies queries that need
    -- "all skills for an occupation" (one MATCH instead of a UNION). The filter
    -- `WHERE r.relationType = 'essential'` is cheap on a small property.
    -- Trade-off: two separate types would allow Neo4j to skip scanning the
    -- property, but this matters only at scale we won't reach.

(:Skill)-[:RELATED_TO {relationType: "essential" | "optional"}]->(:Skill)
    -- From ESCO's skillSkillRelations: "skill A needs (essential) or benefits
    -- from (optional) skill B" (esco:relatedEssentialSkill / relatedOptionalSkill).
    -- DIRECTED, stored exactly as ESCO gives it (original -> related). No symmetry
    -- is assumed and no reverse edges are created (ADR-005).
    -- Related-skills and learning-path queries traverse it WITHOUT direction
    -- (-[:RELATED_TO]-), because they ask "are these skills connected?".
    -- Sparse: 5,818 edges, 40.5% of skills involved (Phase 1).

-- Co-occurrence (NOT stored, computed at query time, ADR-004):
(:Skill)<-[:REQUIRES_SKILL]-(:Occupation)-[:REQUIRES_SKILL]->(:Skill)
    -- Two skills are "co-occurring" when they are required by the same
    -- occupations. Score = Jaccard over their occupation sets.
    -- Counted as related when shared >= 2 AND jaccard >= 0.2.

(:Skill)-[:BROADER_THAN]->(:Skill)
    -- Hierarchical: a skill is broader than (more general than) another.
    -- Direction: broad → narrow. From broaderRelationsSkillPillar.csv.
    -- Used to traverse up/down the skill taxonomy.

(:SkillGroup)-[:BROADER_THAN]->(:Skill | :SkillGroup)
    -- Skill group hierarchy.

(:Occupation)-[:PART_OF]->(:ISCOGroup)
    -- Occupation belongs to an ISCO group (1,791 rows).

(:Occupation)-[:PART_OF]->(:Occupation)
    -- Narrower occupation under a broader occupation (1,248 rows, found in Phase 1).

(:ISCOGroup)-[:PART_OF]->(:ISCOGroup)
    -- ISCO group hierarchy (e.g. "2512" PART_OF "251" PART_OF "25" PART_OF "2").
```

### Modelling Decisions Explained

| Decision | Rationale |
|---|---|
| **Occupation and Skill as separate node labels** (not one generic "Concept" label) | Cypher queries are clearer with explicit labels. Label-based filtering is faster in Neo4j (label scan vs property filter). It matches the ESCO domain model. |
| **`relationType` as a relationship property** (not separate relationship types) | Simplifies "give me all skills for this occupation" queries. See note above. |
| **RELATED_TO stored with ESCO's direction, queried without direction** | ESCO's relation is directed ("A needs B"), not symmetric. We store it faithfully (with `relationType`) and let each query decide whether direction matters. For "are these skills connected?" it does not (ADR-005). |
| **Co-occurrence computed at query time, not stored** | ESCO's own skill-skill edges are too sparse. Shared occupations give a dense, data-driven second signal. Computing it in the query keeps the database 100% ESCO data, with no derived edges to keep in sync (ADR-004). |
| **Jaccard + minimum 2 shared occupations** | Raw counts favour generic skills ("manage staff": 334 occupations). Jaccard divides by the union, so generic skills score low. The minimum of 2 removes one-off coincidences (62% of pairs share only 1 occupation). |
| **BROADER_THAN direction: broad → narrow** | Intuitive: "Python programming" is narrower than "programming". Following the edge means "get more specific". Traversing against the edge means "get more general". |
| **SkillGroup and ISCOGroup as separate labels** | They exist in the ESCO data and provide hierarchy. Omitting them would lose the taxonomic structure. They are needed for navigating the skill/occupation tree, but not for the core API queries. |
| **URI as the unique identifier** (not an auto-increment ID) | ESCO concepts are identified by URIs globally. Using the URI as our ID ensures idempotent imports (MERGE on URI), cross-referencing with ESCO, and no artificial ID mapping. |
| **Description stored on nodes** | Useful for search and display in the frontend. Could be omitted to save space, but at ~17k nodes the space cost is negligible. |

### Constraints and Indexes

```cypher
-- Uniqueness constraints (also create indexes automatically)
CREATE CONSTRAINT occupation_uri IF NOT EXISTS FOR (o:Occupation) REQUIRE o.uri IS UNIQUE;
CREATE CONSTRAINT skill_uri IF NOT EXISTS FOR (s:Skill) REQUIRE s.uri IS UNIQUE;
CREATE CONSTRAINT isco_group_uri IF NOT EXISTS FOR (g:ISCOGroup) REQUIRE g.uri IS UNIQUE;
CREATE CONSTRAINT skill_group_uri IF NOT EXISTS FOR (g:SkillGroup) REQUIRE g.uri IS UNIQUE;

-- Full-text index for skill/occupation search (autocomplete in frontend)
CREATE FULLTEXT INDEX skill_label_fulltext IF NOT EXISTS FOR (s:Skill) ON EACH [s.preferredLabel];
CREATE FULLTEXT INDEX occupation_label_fulltext IF NOT EXISTS FOR (o:Occupation) ON EACH [o.preferredLabel];
```

### Example Cypher Queries

```cypher
-- Find a skill by name
MATCH (s:Skill)
WHERE s.preferredLabel =~ '(?i).*python.*'
RETURN s.uri, s.preferredLabel
LIMIT 10;

-- All essential skills for an occupation
MATCH (o:Occupation {uri: $occupationUri})-[r:REQUIRES_SKILL {relationType: 'essential'}]->(s:Skill)
RETURN s.uri, s.preferredLabel;

-- ESCO-related skills within 2 hops (direction ignored)
MATCH path = (start:Skill {uri: $skillUri})-[:RELATED_TO*1..2]-(related:Skill)
WHERE related <> start
RETURN related.uri, related.preferredLabel, min(length(path)) AS distance
ORDER BY distance;

-- Co-occurring skills (computed at query time, see section 6.1)
MATCH (s:Skill {uri: $skillUri})<-[:REQUIRES_SKILL]-(:Occupation)-[:REQUIRES_SKILL]->(other:Skill)
WHERE other <> s
WITH s, other, count(*) AS shared
WHERE shared >= 2
WITH other, shared,
     toFloat(shared) / (COUNT { (s)<-[:REQUIRES_SKILL]-() }
                        + COUNT { (other)<-[:REQUIRES_SKILL]-() } - shared) AS jaccard
WHERE jaccard >= 0.2
RETURN other.uri, other.preferredLabel, shared, jaccard
ORDER BY jaccard DESC;
```

---

## 5. API Design

**Base URL:** `http://localhost:8000/api/v1`

All responses use JSON. Errors return a standard error object.

### Standard Error Response

Every error has this shape (Phase 7):
```json
{
  "detail": "Skill with URI 'http://...' not found",
  "status_code": 404
}
```

| Status | When |
|---|---|
| 404 | Occupation or skill not found (well-formed URI), or unknown route |
| 405 | Wrong HTTP method |
| 422 | Invalid input. The response also has `"errors": [{"field": "query.depth", "message": "..."}]`. URIs must start with `http://data.europa.eu/esco/skill/` or `.../occupation/` (max 200 characters) |
| 503 | Neo4j unreachable |
| 500 | Unexpected error (logged with traceback, no internals in the response) |

### Endpoints

#### 5.1 `GET /api/v1/skills/search?q={query}&limit={limit}`

Search skills by name (prefix/substring match using full-text index).

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `q` | string (required) | — | Search query (min 2 characters) |
| `limit` | integer | 20 | Max results (1–100) |

**Response 200:**
```json
{
  "query": "python",
  "results": [
    {
      "uri": "http://data.europa.eu/esco/skill/abcdef",
      "preferredLabel": "Python programming",
      "skillType": "skill/competence",
      "reuseLevel": "cross-sector"
    }
  ],
  "count": 1
}
```

**Error 422:** query too short (< 2 chars).

#### 5.2 `GET /api/v1/occupations/search?q={query}&limit={limit}`

Search occupations by name. Same structure as skill search.

**Response 200:**
```json
{
  "query": "software",
  "results": [
    {
      "uri": "http://data.europa.eu/esco/occupation/123456",
      "preferredLabel": "Software developer",
      "iscoGroup": "2512"
    }
  ],
  "count": 1
}
```

#### 5.3 `GET /api/v1/skills/{skill_uri}/related?source={source}&depth={depth}&limit={limit}`

**Related Skills** — skills related to a starting skill, from ESCO's own relations, from co-occurrence, or from both (section 6.1).

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `skill_uri` | string (path, required) | — | URL-encoded ESCO skill URI |
| `source` | `esco` \| `cooccurrence` \| `both` | `both` | `esco` = multi-hop traversal over RELATED_TO; `cooccurrence` = skills that share occupations (Jaccard); `both` = ESCO results first, then co-occurrence |
| `depth` | integer | 2 | Max RELATED_TO traversal depth (1–4). Only applies to `esco`; co-occurrence is always one step (skill → occupation → skill) |
| `limit` | integer | 50 | Max results (1–200) |

**Response 200:**
```json
{
  "startSkill": {
    "uri": "http://data.europa.eu/esco/skill/abcdef",
    "preferredLabel": "Python (computer programming)"
  },
  "source": "both",
  "depth": 2,
  "relatedSkills": [
    {
      "uri": "http://data.europa.eu/esco/skill/5ef0c719-5bcb-49f8-b8eb-824388225333",
      "preferredLabel": "use scripting programming",
      "source": "esco",
      "distance": 1,
      "jaccard": null,
      "sharedOccupations": null
    },
    {
      "uri": "http://data.europa.eu/esco/skill/3cd569a2-4f88-4c1e-9995-8dce8c5e51a7",
      "preferredLabel": "JavaScript",
      "source": "both",
      "distance": 2,
      "jaccard": 0.746,
      "sharedOccupations": 44
    }
  ],
  "count": 2
}
```
(Real response for "Python (computer programming)", `source=both&depth=2`, shortened to 2 items; Phase 3.)

- `distance` = RELATED_TO hops (null if the skill was found only through co-occurrence).
- `jaccard` and `sharedOccupations` are null if the skill was found only through ESCO.
- `source: "both"` on an item means that both methods found it.

**Error 404:** skill not found.
**Error 422:** depth out of range, or unknown `source` value.

#### 5.4 `POST /api/v1/skill-gap`

**Skill Gap** — compare a person's skills against a target occupation.

**Request body:**
```json
{
  "occupationUri": "http://data.europa.eu/esco/occupation/123456",
  "currentSkillUris": [
    "http://data.europa.eu/esco/skill/aaa",
    "http://data.europa.eu/esco/skill/bbb"
  ]
}
```

**Response 200:**
```json
{
  "occupation": {
    "uri": "http://data.europa.eu/esco/occupation/123456",
    "preferredLabel": "Software developer"
  },
  "coveredSkills": {
    "essential": [
      {"uri": "http://data.europa.eu/esco/skill/aaa", "preferredLabel": "Python programming"}
    ],
    "optional": []
  },
  "missingSkills": {
    "essential": [
      {"uri": "http://data.europa.eu/esco/skill/ccc", "preferredLabel": "software testing"}
    ],
    "optional": [
      {"uri": "http://data.europa.eu/esco/skill/ddd", "preferredLabel": "agile development"}
    ]
  },
  "coverage": {
    "essentialTotal": 5,
    "essentialCovered": 1,
    "essentialPercentage": 20.0,
    "optionalTotal": 8,
    "optionalCovered": 0,
    "optionalPercentage": 0.0
  }
}
```

**Rules (Phase 4, ADR-007):**
- `currentSkillUris` is optional (default `[]`), with max 500 items. Duplicates are counted once.
- Current skills that the occupation does not require are ignored.
- Percentages have 1 decimal and are **`null` when the total is 0**. Example: 182 occupations have no optional skills.

**Error 404:** occupation not found, or one or more skill URIs not found (the detail lists the unknown URIs).
**Error 422:** `occupationUri` missing or empty, `currentSkillUris` not a list or more than 500 items.

#### 5.5 `POST /api/v1/learning-path`

**Learning Path** — of the missing skills (from the skill gap), suggest a learning order based on graph proximity to the person's current skills.

**Request body:** same as skill gap.

**Response 200:**
```json
{
  "occupation": {
    "uri": "http://data.europa.eu/esco/occupation/123456",
    "preferredLabel": "Software developer"
  },
  "learningPath": [
    {
      "rank": 1,
      "skill": {
        "uri": "http://data.europa.eu/esco/skill/ccc",
        "preferredLabel": "software testing"
      },
      "relationType": "essential",
      "proximity": {"source": "esco", "hops": 1, "jaccard": null, "sharedOccupations": null},
      "closestCurrentSkill": {
        "uri": "http://data.europa.eu/esco/skill/aaa",
        "preferredLabel": "Python programming"
      },
      "reason": "1 hop from 'Python programming' via ESCO relation"
    },
    {
      "rank": 2,
      "skill": {
        "uri": "http://data.europa.eu/esco/skill/ddd",
        "preferredLabel": "agile development"
      },
      "relationType": "optional",
      "proximity": {"source": "cooccurrence", "hops": null, "jaccard": 0.34, "sharedOccupations": 5},
      "closestCurrentSkill": {
        "uri": "http://data.europa.eu/esco/skill/bbb",
        "preferredLabel": "software design"
      },
      "reason": "often required together with 'software design' (Jaccard 0.34, 5 shared occupations)"
    }
  ],
  "count": 2
}
```
(Illustrative example: real values come from Phase 5. `proximity.source` is `esco`, `cooccurrence` or `none`; see section 6.3 for the priority order.)

**Error 404:** occupation or skill not found.

#### 5.6 `GET /api/v1/skills/{skill_uri}/neighbourhood?depth={depth}&limit={limit}`

**Graph Neighbourhood** — returns nodes and edges for the frontend graph visualisation.

Implemented in Phase 7. The node budget `limit` (centre included) is filled in this order:
1. the ESCO RELATED_TO skills up to `depth` hops (both directions, nearest first);
2. the occupations that require the centre skill (essential first, then by label).

Edges are only stored relationships:
- RELATED_TO between the returned skills, in their stored direction;
- REQUIRES_SKILL from the returned occupations to the centre.

Co-occurrence is not included: it is not a stored edge, and it has its own endpoint (5.3).

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `skill_uri` | string (path, required) | — | URL-encoded ESCO skill URI |
| `depth` | integer | 1 | Traversal depth (1–2) |
| `limit` | integer | 50 | Max nodes (1–100) |

**Response 200:**
```json
{
  "nodes": [
    {"id": "http://...uri...", "label": "Python programming", "type": "Skill", "isCenter": true},
    {"id": "http://...uri2...", "label": "Java programming", "type": "Skill", "isCenter": false},
    {"id": "http://...uri3...", "label": "Software developer", "type": "Occupation", "isCenter": false}
  ],
  "edges": [
    {"source": "http://...uri...", "target": "http://...uri2...", "type": "RELATED_TO"},
    {"source": "http://...uri3...", "target": "http://...uri...", "type": "REQUIRES_SKILL", "relationType": "essential"}
  ]
}
```

#### 5.7 `GET /api/v1/benchmark/results`

> **Not built (Phase 10, ADR-015):** the Results tab imports `benchmark/results/` at build time instead; no backend endpoint.

Returns stored benchmark results.

**Response 200:**
```json
{
  "generatedAt": "2026-11-20T14:30:00Z",
  "queries": [
    {
      "name": "related_skills_depth_1",
      "description": "Find related skills at depth 1",
      "results": [
        {"database": "neo4j", "depth": 1, "avgLatencyMs": 2.3, "medianLatencyMs": 2.1, "p95LatencyMs": 3.5, "runs": 100},
        {"database": "postgresql", "depth": 1, "avgLatencyMs": 1.8, "medianLatencyMs": 1.7, "p95LatencyMs": 2.9, "runs": 100}
      ]
    }
  ]
}
```

#### 5.8 `GET /api/v1/health`

Health check endpoint.

**Response 200:**
```json
{
  "status": "healthy",
  "neo4j": "connected",
  "version": "0.1.0"
}
```

---

## 6. Algorithms

### 6.1 Related Skills (Two Sources)

**Why two sources:** ESCO's own skill-skill relations cover only 40.5% of skills (Phase 1). Co-occurrence over occupations covers 71.0% (ADR-004). Each source answers a slightly different question:

| Source | Question it answers | Strength | Weakness |
|---|---|---|---|
| `esco` | "Does ESCO say these skills belong together?" | Curated by experts | Sparse |
| `cooccurrence` | "Are these skills required by the same jobs?" | Dense, data-driven | Means "used together", not "similar" |

**A. `source=esco` — multi-hop traversal over RELATED_TO**

*Plain words:* From the start skill, follow RELATED_TO edges in either direction (ADR-005), up to `depth` hops. For every skill reached, keep the shortest number of hops. Sort by distance, then alphabetically.

```cypher
MATCH path = (start:Skill {uri: $skillUri})-[:RELATED_TO*1..$depth]-(related:Skill)
WHERE related <> start
WITH related, min(length(path)) AS distance
RETURN related.uri AS uri, related.preferredLabel AS preferredLabel, distance
ORDER BY distance, preferredLabel
LIMIT $limit
```
(`$depth` cannot be a query parameter inside a variable-length pattern in Cypher. The service puts the validated integer 1–4 into the query string. This is safe because Pydantic has already checked that it is an int.)

**B. `source=cooccurrence` — shared occupations, scored with Jaccard**

*Plain words:* Find every skill that is required by an occupation that also requires the start skill. Count how many occupations they share. Divide by the number of occupations that require either skill (the union): that is the Jaccard score. Keep pairs with at least 2 shared occupations and a Jaccard of at least 0.2. Sort by Jaccard, highest first.

```cypher
MATCH (s:Skill {uri: $skillUri})<-[:REQUIRES_SKILL]-(:Occupation)-[:REQUIRES_SKILL]->(other:Skill)
WHERE other <> s
WITH s, other, count(*) AS shared
WHERE shared >= $minShared                                      // 2
WITH other, shared,
     toFloat(shared) / (COUNT { (s)<-[:REQUIRES_SKILL]-() }
                        + COUNT { (other)<-[:REQUIRES_SKILL]-() } - shared) AS jaccard
WHERE jaccard >= $minJaccard                                    // 0.2
RETURN other.uri AS uri, other.preferredLabel AS preferredLabel, shared, jaccard
ORDER BY jaccard DESC, shared DESC, preferredLabel
LIMIT $limit
```

*Why Jaccard corrects for generic skills:* "manage staff" is required by 334 occupations. Against a skill with 10 occupations, the union is at least 334, so Jaccard ≤ 10/334 ≈ 0.03, far below 0.2. A raw shared count would rank such generic skills at the top of every list.

**C. `source=both` (default)**

Run A and B. Merge the results by URI:
1. ESCO results come first (sorted by distance), because they are curated statements.
2. Then the co-occurrence-only results (sorted by Jaccard).
3. A skill found by both is marked `source: "both"`, carries both scores, and keeps its ESCO position.
4. Apply `limit` after the merge.

**Limitations:**
- ESCO edges have no weights: every hop counts the same.
- At depth 3–4 the ESCO traversal can grow fast. The largest component has 2,724 skills (risk #4).
- Co-occurrence cost grows with the start skill's number of occupations (max 340).
- The thresholds (2, 0.2) come from the distribution in ADR-004. They are a judgement call, not a ground truth.

**Alternatives considered:** raw shared count, Jaccard only, PMI/cosine, stored co-occurrence edges, hierarchy siblings, embeddings. See ADR-004.

### 6.2 Skill Gap

**Plain words:** Given a target occupation and a list of skills the person already has:
1. Fetch all skills required by the occupation (both essential and optional), grouped by `relationType`.
2. For each required skill, check if it is in the person's current skill list (URI match).
3. Partition into covered and missing, maintaining the essential/optional grouping.
4. Compute coverage percentages.

**Cypher:**
```cypher
// Fetch all required skills for the occupation
MATCH (o:Occupation {uri: $occupationUri})-[r:REQUIRES_SKILL]->(s:Skill)
RETURN s.uri AS uri, s.preferredLabel AS preferredLabel, r.relationType AS relationType
```

Before this query, the service checks that the occupation exists and that every current skill URI exists (one `UNWIND $uris ... MATCH` query). Unknown URIs give a 404 (ADR-007).

The set comparison (covered vs missing) is done in Python, not Cypher. This is a deliberate choice: the logic is a simple set difference, and doing it in Python is clearer, easier to test, and avoids a complex Cypher query with `CASE WHEN ... IN [...]` on a list of URIs.

### 6.3 Learning Path

**Plain words:** Given the missing skills (from the skill gap) and the person's current skills, find for each missing skill how close it is to something the person already knows. Learn the closest skills first, because they build on existing knowledge. Closeness uses **both sources, in a fixed priority**:

| Priority | Proximity source | Condition | Sorted within the tier by |
|---|---|---|---|
| 1 | `esco` | An ESCO RELATED_TO path (any direction) of **at most 2 hops** to any current skill | hops, ascending |
| 2 | `cooccurrence` | No such ESCO path, but co-occurrence with a current skill (shared ≥ 2, Jaccard ≥ 0.2) | best Jaccard, descending |
| 3 | `none` | Neither | — (ranked last) |

**Final ranking:**
1. Essential before optional.
2. Then by tier (1 → 2 → 3).
3. Then by the score within the tier.
4. Then alphabetically, so the result is deterministic.

**Why this priority (defensible in one sentence each):**
- ESCO relations are explicit expert statements. A short ESCO link (≤ 2 hops) is the strongest evidence that two skills belong together.
- After 2 hops on a sparse, curated graph, the link becomes indirect. A strong co-occurrence (the same jobs need both) is then more informative, so 3–4 hop ESCO paths are not used here.
- Essential first, because an occupation cannot be done without its essential skills.

**Cypher (two batched queries for ALL missing skills, ADR-008):**
```cypher
// Tier 1: closest current skill via ESCO, at most 2 hops (no arrow = both directions)
UNWIND $missingUris AS missingUri
MATCH path = (missing:Skill {uri: missingUri})-[:RELATED_TO*1..2]-(current:Skill)
WHERE current.uri IN $currentUris
RETURN missing.uri AS missingUri, current.uri AS currentUri,
       current.preferredLabel AS currentLabel, min(length(path)) AS hops

// Tier 2 (only for missing skills without a tier-1 result): co-occurrence with a current skill
UNWIND $missingUris AS missingUri
MATCH (missing:Skill {uri: missingUri})<-[:REQUIRES_SKILL]-(:Occupation)-[:REQUIRES_SKILL]->(current:Skill)
WHERE current.uri IN $currentUris
WITH missing, current, count(*) AS shared
WHERE shared >= 2
WITH missing, current, shared,
     toFloat(shared) / (COUNT { (missing)<-[:REQUIRES_SKILL]-() }
                        + COUNT { (current)<-[:REQUIRES_SKILL]-() } - shared) AS jaccard
WHERE jaccard >= 0.2
RETURN missing.uri AS missingUri, current.uri AS currentUri,
       current.preferredLabel AS currentLabel, shared, jaccard
```
Both queries return every (missing, current) pair that qualifies. Python keeps the best pair per missing skill (fewest hops, or highest Jaccard; label as tie-breaker) and then sorts all items with the ranking above.

**Reasons shown to the user:**
- "1 hop from 'X' via ESCO relation"
- "often required together with 'X' (Jaccard 0.31, 19 shared occupations)"
- "no ESCO relation (max 2 hops) or co-occurrence with your current skills"
- "no current skills given, so no proximity can be computed" (when the list of current skills is empty)

**Complexity:**
- Always at most 2 proximity queries (plus the 3 skill-gap queries), whatever the number of missing skills M (at most 178).
- Tier 1 expands at most 2 hops per missing skill on the sparse ESCO graph. Tier 2 is bounded by the occupations of each missing skill.
- Measured, warm, local Docker: 104 missing skills in 229 ms; the largest occupation (178 skills) in 228 ms.

**Limitations:**
- Proximity is a heuristic. Being close in the graph does not guarantee that a skill is easier to learn.
- The path is a flat ranking, not a prerequisite order. ESCO's direction ("A needs B") could support that later (ADR-005, "when I would choose differently").
- Tier 3 skills have no meaningful order among themselves (alphabetical).
- Mixing two kinds of score means hops and Jaccard are never compared directly: the tiers keep them apart.

**Alternatives considered:**
- **Topological sort on prerequisites:** possible with RELATED_TO's direction, but the relation is too sparse to order most skills.
- **One combined numeric score** (e.g. 1/hops mixed with Jaccard): it needs an arbitrary weight between the two, and it is hard to explain. Tiers are simpler.
- **Community detection (Louvain):** harder to explain, and it adds a library (GDS).
- **BROADER_THAN siblings:** groups are too broad (ADR-004).

---

## 7. Benchmark Design

### Goal

Provide honest, reproducible evidence for the question: "When does a graph database outperform a relational database for multi-hop traversal queries?"

### Queries

Chosen by the student at the start of Phase 6 (ADR-009):

| Query | Description | Neo4j (Cypher) | PostgreSQL (SQL) |
|-------|-------------|----------------|------------------|
| `cooccurrence` (main) | Skills sharing occupations, Jaccard ≥ 0.2, shared ≥ 2 (ADR-004) | API's `COOCCURRENCE_QUERY` | CTEs: start occupations → pairs (GROUP BY) → Jaccard |
| `related_depth_1..4` (secondary) | ESCO RELATED_TO traversal, both directions | API's `ESCO_RELATED_QUERY` (`*1..N`) | Recursive CTE over both edge directions |

The skill-gap query from the first version of this plan is not benchmarked: it is a 1-hop lookup, not a traversal. All SQL is in `scripts/benchmark_queries.py`; identical results are verified before measuring.

### PostgreSQL Schema (Benchmark Only)

```sql
CREATE TABLE skills (
    uri TEXT PRIMARY KEY,
    preferred_label TEXT NOT NULL,
    skill_type TEXT,
    reuse_level TEXT,
    description TEXT
);

CREATE TABLE occupations (
    uri TEXT PRIMARY KEY,
    preferred_label TEXT NOT NULL,
    isco_group TEXT,
    description TEXT
);

CREATE TABLE occupation_skill_relations (
    occupation_uri TEXT REFERENCES occupations(uri),
    skill_uri TEXT REFERENCES skills(uri),
    relation_type TEXT NOT NULL,  -- 'essential' or 'optional'
    PRIMARY KEY (occupation_uri, skill_uri)
);

CREATE TABLE skill_skill_relations (
    source_skill_uri TEXT REFERENCES skills(uri),
    target_skill_uri TEXT REFERENCES skills(uri),
    relation_type TEXT NOT NULL,
    PRIMARY KEY (source_skill_uri, target_skill_uri)
);

-- Indexes to ensure fair comparison (as implemented in Phase 6). The primary keys
-- already index occupation -> skill and source -> target; the covering reverse
-- indexes allow index-only scans in the other direction.
CREATE INDEX idx_osr_skill_occupation ON occupation_skill_relations (skill_uri, occupation_uri);
CREATE INDEX idx_ssr_target_source ON skill_skill_relations (target_skill_uri, source_skill_uri);
-- followed by VACUUM ANALYZE
```

### PostgreSQL Recursive CTE (first sketch — the implemented, faster version is in `scripts/benchmark_queries.py`, see BENCHMARK.md section 5)

```sql
WITH RECURSIVE related AS (
    -- Base case: direct neighbours
    SELECT target_skill_uri AS uri, 1 AS depth
    FROM skill_skill_relations
    WHERE source_skill_uri = :skill_uri
    UNION
    SELECT source_skill_uri AS uri, 1 AS depth
    FROM skill_skill_relations
    WHERE target_skill_uri = :skill_uri

    UNION

    -- Recursive case
    SELECT CASE
             WHEN ssr.source_skill_uri = r.uri THEN ssr.target_skill_uri
             ELSE ssr.source_skill_uri
           END AS uri,
           r.depth + 1 AS depth
    FROM related r
    JOIN skill_skill_relations ssr
      ON ssr.source_skill_uri = r.uri OR ssr.target_skill_uri = r.uri
    WHERE r.depth < :max_depth
)
SELECT DISTINCT s.uri, s.preferred_label, MIN(r.depth) AS distance
FROM related r
JOIN skills s ON s.uri = r.uri
WHERE r.uri <> :skill_uri
GROUP BY s.uri, s.preferred_label
ORDER BY distance, s.preferred_label
LIMIT :limit;
```

### Fairness Rules

1. **Same data.** Both databases contain exactly the same nodes and relationships, imported from the same CSV files.
2. **Same hardware.** Both run as Docker containers on the same machine. No `mem_limit` was set (Phase 6): both datasets fit in memory with default settings; the configuration is recorded in the results.
3. **Indexes on both sides.** Neo4j has uniqueness constraints (which create indexes) on `uri`. PostgreSQL has primary keys and explicit indexes on foreign key columns.
4. **Warm-up.** Before measuring, run each query 10 times to warm caches. Discard warm-up results.
5. **Repetitions.** Each measured query runs 100 times. Report mean, median, P95, min, max.
6. **Same starting nodes.** 3 skills per size stratum (fixed seed 42), the same for both databases and all depths (Phase 6: stratified instead of 10 random, because cost depends on skill size).
7. **Cold start.** 3 rounds: restart both containers, time the first execution of every case (done in Phase 6).
8. **Client-side measurement.** Measure wall-clock time from the Python driver's perspective (including network to container), not database-internal execution time. This is more realistic.

### Expected Outcome (Hypothesis — Not Results)

- At **depth 1**, PostgreSQL may be faster or comparable. A single join is what relational databases are optimised for.
- At **depth 2–3**, Neo4j should become faster. Multi-hop traversal is native to graph databases; recursive CTEs add overhead per recursion level.
- At **depth 4+**, Neo4j's advantage should be more pronounced, but absolute times increase for both.
- The **skill gap query** (a set operation, not deep traversal) may favour PostgreSQL.

> **Outcome (Phase 6):** the depth hypothesis did NOT hold on ESCO: PostgreSQL was 1.5–2× faster at every RELATED_TO depth (sparse graph); Neo4j won only co-occurrence for large skills (1.24×). See `docs/BENCHMARK.md` and ADR-009.

> **Important:** These are hypotheses. If the actual results differ, report them honestly and explain why. A benchmark that shows SQL winning in some cases is more credible than one that always favours the predetermined conclusion.

### Output

- `benchmark/results/benchmark_results.json` — structured results with metadata
- `benchmark/results/benchmark_results.csv` — flat table for easy charting
- `docs/BENCHMARK.md` — written analysis with charts (generated by the frontend, screenshots in docs)

---

## 8. Repository Structure

```
esco-skills-graph/
├── .github/
│   └── workflows/
│       └── ci.yml                    # GitHub Actions CI pipeline
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI app entry point
│   │   ├── config.py                 # Settings (from env vars)
│   │   ├── database.py               # Neo4j driver setup
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── skill.py              # Pydantic models for skills
│   │   │   ├── occupation.py         # Pydantic models for occupations
│   │   │   └── benchmark.py          # Pydantic models for benchmark results
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── skills.py             # /skills endpoints
│   │   │   ├── occupations.py        # /occupations endpoints
│   │   │   ├── skill_gap.py          # /skill-gap endpoint
│   │   │   ├── learning_path.py      # /learning-path endpoint
│   │   │   └── benchmark.py          # /benchmark/results endpoint
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── skill_service.py      # Skill-related Cypher queries
│   │       ├── occupation_service.py # Occupation-related Cypher queries
│   │       ├── gap_service.py        # Skill gap logic
│   │       └── path_service.py       # Learning path logic
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py               # Shared fixtures (test Neo4j connection)
│   │   ├── test_skill_service.py
│   │   ├── test_occupation_service.py
│   │   ├── test_gap_service.py
│   │   ├── test_path_service.py
│   │   ├── test_routers/
│   │   │   ├── __init__.py
│   │   │   ├── test_skills_router.py
│   │   │   ├── test_skill_gap_router.py
│   │   │   └── test_learning_path_router.py
│   │   └── integration/
│   │       ├── __init__.py
│   │       └── test_neo4j_integration.py
│   ├── Dockerfile                    # Multi-stage: build → runtime
│   ├── pyproject.toml                # Dependencies, ruff config
│   └── requirements.txt              # Pinned deps (or use pyproject.toml)
├── scripts/
│   ├── import_neo4j.py               # ESCO → Neo4j import (idempotent)
│   ├── import_postgres.py            # ESCO → PostgreSQL import (benchmark)
│   ├── download_esco.py              # Download ESCO CSV (or instructions)
│   └── run_benchmark.py              # Benchmark harness
├── benchmark/
│   └── results/
│       ├── benchmark_results.json    # Generated by benchmark harness
│       └── benchmark_results.csv     # Generated by benchmark harness
├── frontend/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── api/
│   │   │   └── client.ts             # API client (fetch wrapper)
│   │   ├── components/
│   │   │   ├── GraphExplorer.tsx      # Cytoscape.js graph view
│   │   │   ├── BenchmarkResults.tsx  # Results tab: tables + CSS bars from benchmark/results (Phase 10)
│   │   │   ├── RelatedSkills.tsx     # Related skills list (esco / cooccurrence / both) — Phase 8
│   │   │   ├── SearchBox.tsx         # Generic autocomplete (skills, occupations) — Phase 9
│   │   │   ├── SkillGapTab.tsx       # Phase 9 tab: inputs, request state, both results
│   │   │   ├── SkillGapResult.tsx    # Coverage bars + covered/missing lists
│   │   │   ├── LearningPathResult.tsx # Ranked path: rank, proximity, closest skill, reason
│   │   │   └── ErrorMessage.tsx      # One error box for 0/404/422/5xx
│   │   ├── lib/
│   │   │   ├── graphElements.ts      # API neighbourhood -> Cytoscape elements (pure, tested)
│   │   │   ├── errors.ts             # describeError(): status -> user text (tested)
│   │   │   ├── format.ts             # percentages, proximity text (tested)
│   │   │   ├── profile.ts            # add/remove "my skills" (tested)
│   │   │   └── benchmark.ts          # parse/compare benchmark rows (tested) — Phase 10
│   │   ├── data/
│   │   │   └── benchmarkData.ts      # imports benchmark/results/ at build time — Phase 10
│   │   ├── types/
│   │   │   └── index.ts             # TypeScript interfaces matching API
│   │   └── hooks/
│   │       └── useDebouncedValue.ts # Debounce for search-as-you-type
│   ├── index.html
│   ├── vite.config.ts                # dev server + /api proxy + Vitest
│   ├── tsconfig.json
│   ├── package.json                  # exact versions
│   ├── Dockerfile                    # Multi-stage: node build → nginx
│   ├── nginx.conf                    # serves the app, proxies /api to the api service
│   └── eslint.config.js              # ESLint 9 flat config
├── data/
│   └── .gitkeep                      # ESCO CSVs go here (gitignored)
├── docker-compose.yml                # All services
├── .env.example                      # Template for environment variables
├── .gitignore
├── LICENSE
├── README.md
├── PROJECT_PLAN.md                   # This file
└── docs/
    ├── BUILD_LOG.md
    ├── PROGRESS.md
    ├── GLOSSARY.md
    ├── BENCHMARK.md
    ├── STUDY_GUIDE.md                # Dutch interview study guide
    └── decisions/
        └── ADR-000-template.md
```

---

## 9. Phases

---

### Phase 0: Repository & Infrastructure Setup

**Goal:** A working development environment where `docker compose up` starts Neo4j and PostgreSQL, a CI pipeline runs (even if tests are placeholder), and the documentation structure exists.

**Tasks:**

- [ ] Create `docker-compose.yml` with services:
  - `neo4j` (image: `neo4j:5-community`, ports 7474/7687, volume for data, env vars for auth)
  - `postgres` (image: `postgres:16-alpine`, port 5432, volume for data, env vars)
  - `api` (placeholder — a minimal FastAPI app returning `{"status": "ok"}` on `/api/v1/health`)
  - No frontend service yet
- [ ] Create `.env.example` with all required environment variables:
  ```
  NEO4J_AUTH=neo4j/skillsgraph
  NEO4J_URI=bolt://neo4j:7687
  POSTGRES_USER=benchmark
  POSTGRES_PASSWORD=benchmark
  POSTGRES_DB=esco_benchmark
  POSTGRES_HOST=postgres
  POSTGRES_PORT=5432
  ```
- [ ] Create `backend/Dockerfile` (multi-stage: `python:3.12-slim` base, install deps, copy code)
- [ ] Create `backend/pyproject.toml` with initial dependencies:
  ```
  fastapi==0.115.6
  uvicorn[standard]==0.34.0
  neo4j==5.27.0
  pydantic==2.10.3
  python-dotenv==1.0.1
  ```
  Ruff configuration in the same file.
- [ ] Create `backend/app/main.py` — minimal FastAPI app with health endpoint
- [ ] Create `backend/app/config.py` — settings loaded from environment
- [ ] Create `.gitignore` (Python, Node, Docker, `.env`, `data/*.csv`, `__pycache__`, `node_modules`, `.venv`, `benchmark/results/`)
- [ ] Create `.github/workflows/ci.yml`:
  - Trigger on push and pull request
  - Job 1: Python — install deps, run ruff check, run ruff format --check, run pytest
  - Job 2: (placeholder for frontend, added in Phase 8)
- [ ] Create `README.md` with:
  - Project title and one-paragraph description
  - Prerequisites (Docker, Docker Compose)
  - "How to run" section (even if only Neo4j + Postgres work at this point)
  - Attribution: "This service uses the ESCO classification of the European Commission."
- [ ] Create `docs/` folder structure with template files (BUILD_LOG.md, PROGRESS.md, GLOSSARY.md, BENCHMARK.md, STUDY_GUIDE templates, decisions/ADR-000-template.md)
- [ ] Verify `docker compose up` starts Neo4j and Postgres successfully
- [ ] Verify `docker compose up api` starts the FastAPI placeholder and responds to `/api/v1/health`

**Deliverables:** Working Docker Compose stack, CI pipeline (green with placeholder test), doc structure, README.

**Acceptance criteria:**
- `docker compose up -d neo4j postgres` starts both databases, accessible at their ports.
- `curl http://localhost:8000/api/v1/health` returns `{"status": "healthy", ...}` (when API is running).
- GitHub Actions CI passes (lint + placeholder test).
- All doc template files exist with correct headers.

**Tests:** One placeholder test (`test_health.py`) that tests the health endpoint.

**Docs to write:**
- `BUILD_LOG.md`: first entry (setup description)
- `PROGRESS.md`: all phases listed as unchecked
- `ADR-001-graph-database-neo4j.md`: why Neo4j over alternatives
- `ADR-002-api-framework-fastapi.md`: why FastAPI over alternatives
- `GLOSSARY.md`: first terms (graph database, node, relationship, Docker, Docker Compose, CI/CD, FastAPI)

**Questions the student must be able to answer after this phase:**
1. What does each service in `docker-compose.yml` do, and what ports does it expose?
2. What is a multi-stage Dockerfile and why do we use one?
3. What does the `depends_on` directive do in Docker Compose, and what does it NOT do?
4. What is a health check endpoint and why is it useful?
5. What does `ruff` do and how does it differ from running `black` + `flake8` separately?

---

### Phase 1: ESCO Data Acquisition & Inspection

**Goal:** Download the ESCO dataset, inspect the CSV files, understand the data structure, and document data quality findings.

**Tasks:**

- [ ] Create `scripts/download_esco.py`:
  - Document the download process (ESCO requires email submission; the script should contain instructions, not automated download)
  - Alternatively: provide a manual download guide in `README.md` and a script that verifies expected files exist in `data/`
- [ ] Download ESCO v1.2.1 CSV (English) manually from https://esco.ec.europa.eu
- [ ] Place CSV files in `data/` directory
- [ ] Create `scripts/inspect_esco.py` — a script that:
  - Lists all CSV files found
  - Prints the column headers of each file
  - Counts rows in each file
  - Samples 5 rows from each key file
  - Checks for nulls, duplicates in URI columns
  - Prints summary statistics
- [ ] Run the inspection script and save output to `data/inspection_report.txt`
- [ ] Document findings in BUILD_LOG.md:
  - Exact file names and column headers (verify against plan)
  - Row counts for each file
  - Any data quality issues found (nulls, encoding, unexpected values)
  - Any deviations from expected format

**Deliverables:** ESCO CSVs in `data/`, inspection script, inspection report, updated docs.

**Acceptance criteria:**
- All required CSV files are present in `data/` and correctly identified
- Inspection script runs without errors and produces a report
- Column headers are documented and any deviations from this plan are noted
- BUILD_LOG.md has a detailed entry about the data

**Tests:** The inspection script is self-verifying (asserts expected files exist, URIs are non-null, etc.).

**Docs to write:**
- `BUILD_LOG.md`: data inspection findings, file list, counts, quality notes
- `GLOSSARY.md`: add ESCO, ISCO, URI, CSV, ETL
- `ADR-003-esco-version.md`: which version was downloaded and why

**Questions the student must be able to answer after this phase:**
1. What is ESCO and who publishes it? What is ISCO-08?
2. How many occupations, skills, and relations does the dataset contain? (Real numbers from inspection.)
3. What is the difference between a skill, a competence, and knowledge in ESCO?
4. What does `reuseLevel` mean and what are the possible values?
5. What are the licence requirements for using this data?

---

### Phase 2: Graph Modelling & Neo4j Import

**Goal:** Import the ESCO data into Neo4j with proper constraints, indexes, and an idempotent script. Verify with sanity queries.

**Tasks:**

- [ ] Create `scripts/import_neo4j.py`:
  - Connect to Neo4j using the official driver
  - Create constraints and indexes (as specified in section 4)
  - Import Occupations from `occupations.csv` using `MERGE` on `uri` (idempotent)
  - Import Skills from `skills.csv` using `MERGE` on `uri`
  - Import ISCOGroups from `ISCOGroups.csv` using `MERGE` on `uri`
  - Import SkillGroups from `skillGroups.csv` using `MERGE` on `uri`
  - Import REQUIRES_SKILL relationships from `occupationSkillRelations.csv`
  - Import RELATED_TO relationships from `skillSkillRelations.csv`
  - Import BROADER_THAN relationships from `broaderRelationsSkillPillar.csv`
  - Import PART_OF relationships from `broaderRelationsOccPillar.csv`
  - Use `LOAD CSV` (via Cypher) or batch the Python driver — choose and document which approach and why
  - Print progress and final counts
  - Handle errors gracefully (log and continue, or fail loudly — decide and document)
- [ ] Run the import script against the Docker Neo4j instance
- [ ] Verify import with sanity queries (run manually or via script):
  ```cypher
  // Node counts
  MATCH (n) RETURN labels(n)[0] AS label, count(n) AS count;

  // Relationship counts
  MATCH ()-[r]->() RETURN type(r) AS type, count(r) AS count;

  // Sample: skills for "Software developer"
  MATCH (o:Occupation)-[r:REQUIRES_SKILL]->(s:Skill)
  WHERE o.preferredLabel =~ '(?i).*software developer.*'
  RETURN o.preferredLabel, r.relationType, s.preferredLabel
  LIMIT 20;

  // Sample: related skills for a known skill
  MATCH (s:Skill {preferredLabel: "Python (computer programming)"})-[:RELATED_TO]-(r:Skill)
  RETURN r.preferredLabel LIMIT 10;

  // Verify no orphan nodes (skills with no relationships)
  MATCH (s:Skill) WHERE NOT (s)--() RETURN count(s) AS orphanSkills;
  ```
- [ ] Document actual counts (nodes, relationships per type) in BUILD_LOG.md — these are the real numbers
- [ ] Update the plan with real counts (replace "TO VERIFY" placeholders)
- [ ] Test idempotency: run the import script a second time and verify counts are unchanged

**Deliverables:** Working import script, populated Neo4j database, verified counts, sanity query results.

**Acceptance criteria:**
- `python scripts/import_neo4j.py` runs successfully and imports all data
- Running it a second time does not create duplicates (MERGE is idempotent)
- All sanity queries return reasonable results
- Node and relationship counts are documented in BUILD_LOG.md

**Tests:** A test script (`scripts/verify_import.py` or pytest tests) that connects to Neo4j and asserts:
- Node counts match expected (±5% tolerance for ESCO version differences)
- Key relationships exist (spot checks)
- Constraints are in place

**Docs to write:**
- `BUILD_LOG.md`: import process, commands, time taken, counts, decisions made
- `ADR-004-cooccurrence-relatedness.md`: co-occurrence as second relatedness source, Jaccard + thresholds from data
- `ADR-005-relationship-direction.md`: RELATED_TO stored with ESCO's direction, queried without direction
- `ADR-006-import-strategy.md`: MERGE vs CREATE, batch size, LOAD CSV vs driver batching
- `GLOSSARY.md`: add Cypher, MERGE, constraint, index, LOAD CSV, idempotent

**Questions the student must be able to answer after this phase:**
1. What is the difference between `CREATE` and `MERGE` in Cypher, and why do we use `MERGE`?
2. What is a uniqueness constraint in Neo4j, and what happens if you try to create a duplicate?
3. How many skills and occupations were actually imported? How many REQUIRES_SKILL relationships?
4. Why do we store RELATED_TO in ESCO's direction but query it without one, and why is co-occurrence not stored?
5. What makes the import script idempotent, and why does that matter?

---

### Phase 3: Backend API — Related Skills

**Goal:** A working `/api/v1/skills/{skill_uri}/related` endpoint and a `/api/v1/skills/search` endpoint.

**Tasks:**

- [ ] Create `backend/app/database.py`:
  - Neo4j driver initialisation (sync, from config)
  - Dependency injection function for FastAPI (`get_driver` or similar)
  - Proper shutdown (close driver on app shutdown)
- [ ] Create `backend/app/models/skill.py`:
  - `SkillBase`, `SkillSearchResult`, `RelatedSkillsResponse` Pydantic models
  - Input validation (source in esco|cooccurrence|both, depth 1–4, limit 1–200, query min 2 chars)
- [ ] Create `backend/app/services/skill_service.py`:
  - `search_skills(query, limit)` — full-text search query
  - `get_related_skills(skill_uri, source, depth, limit)` — `esco` traversal, `cooccurrence` (Jaccard), or `both` merged (section 6.1)
  - `get_skill_by_uri(uri)` — single skill lookup
- [ ] Create `backend/app/routers/skills.py`:
  - `GET /api/v1/skills/search`
  - `GET /api/v1/skills/{skill_uri}/related`
  - Error handling (404 if skill not found, 422 for invalid params)
- [ ] Register the router in `main.py`
- [ ] Test manually with Swagger UI (`/docs`)
- [ ] Create `backend/tests/test_skill_service.py` — unit tests with mocked Neo4j driver
- [ ] Create `backend/tests/test_routers/test_skills_router.py` — API tests with FastAPI TestClient

**Deliverables:** Working search and related-skills endpoints, tests passing.

**Acceptance criteria:**
- `GET /api/v1/skills/search?q=python` returns matching skills
- `GET /api/v1/skills/{uri}/related?depth=2` returns related skills with distances; `source=esco|cooccurrence|both` each work as in section 6.1
- Invalid inputs return 422 with clear error messages
- Non-existent skill URI returns 404
- Tests pass (`pytest backend/tests/`)
- Ruff passes (`ruff check backend/`)

**Tests:**
- Unit: search returns results, related-skills returns correct distances, edge cases (no results, depth=1 vs depth=4)
- API: correct status codes, response schema validation, error responses

**Docs to write:**
- `BUILD_LOG.md`: how the endpoint works, data flow from request to Cypher to response, code explained
- `GLOSSARY.md`: add REST, endpoint, query parameter, path parameter, dependency injection

**Questions the student must be able to answer after this phase:**
1. How does FastAPI's dependency injection work, and how do we use it for the Neo4j driver?
2. Walk through the data flow: a request hits `/api/v1/skills/{uri}/related` — what happens step by step?
3. What does `*1..2` mean in a Cypher path pattern?
4. Why do we use a full-text index instead of `CONTAINS` for search?
5. What happens if the depth is set to 10? Why do we limit it to 4?

---

### Phase 4: Backend API — Skill Gap

**Goal:** A working `/api/v1/skill-gap` endpoint.

**Tasks:**

- [ ] Create `backend/app/models/occupation.py`:
  - `OccupationBase`, `OccupationSearchResult` Pydantic models
- [ ] Extend `backend/app/models/skill.py`:
  - `SkillGapRequest`, `SkillGapResponse`, `CoverageStats` models
- [ ] Create `backend/app/services/occupation_service.py`:
  - `search_occupations(query, limit)`
  - `get_occupation_by_uri(uri)`
  - `get_occupation_skills(uri)` — returns all required skills grouped by relationType
- [ ] Create `backend/app/services/gap_service.py`:
  - `compute_skill_gap(occupation_uri, current_skill_uris)`:
    1. Fetch occupation's required skills
    2. Partition into covered/missing by comparing with current_skill_uris
    3. Compute coverage stats
    4. Return structured result
- [ ] Create `backend/app/routers/occupations.py`:
  - `GET /api/v1/occupations/search`
- [ ] Create `backend/app/routers/skill_gap.py`:
  - `POST /api/v1/skill-gap`
  - Validate that occupation exists, validate that all skill URIs exist (or decide to skip invalid ones — document the choice)
- [ ] Register routers in `main.py`
- [ ] Write tests

**Deliverables:** Working search and skill-gap endpoints, tests passing.

**Acceptance criteria:**
- `POST /api/v1/skill-gap` with a valid occupation and skill list returns correct covered/missing breakdown
- Coverage percentages are correct (manually verify against ESCO data)
- 404 for non-existent occupation
- Tests pass, ruff passes

**Tests:**
- Unit: gap computation with known inputs (mock the Cypher results)
- API: correct response schema, edge cases (empty current skills, all skills covered, occupation with no skills)

**Docs to write:**
- `BUILD_LOG.md`: skill gap logic explained step by step, why set difference is done in Python
- `ADR-007-gap-computation-python-vs-cypher.md`: why the set logic is in Python, not a complex Cypher query

**Questions the student must be able to answer after this phase:**
1. Why is the skill gap endpoint POST instead of GET?
2. Why do we compute the set difference in Python rather than Cypher?
3. What is the difference between essential and optional skills in ESCO?
4. How do you validate a list of URIs in the request body using Pydantic?
5. What happens if a user sends a skill URI that doesn't exist in the database?

---

### Phase 5: Backend API — Learning Path

**Goal:** A working `/api/v1/learning-path` endpoint.

**Tasks:**

- [ ] Create `backend/app/services/path_service.py`:
  - `compute_learning_path(occupation_uri, current_skill_uris)`:
    1. Compute skill gap (reuse `gap_service`)
    2. For each missing skill: tier 1 = ESCO RELATED_TO path <= 2 hops to a current skill; else tier 2 = best co-occurrence (Jaccard); else tier 3 = none (section 6.3)
    3. Build the proximity object (source, hops, jaccard)
    4. Sort: essential first, then tier, then score within tier, then alphabetically
    5. Build response with rank, reason, closest current skill
- [ ] Create `backend/app/routers/learning_path.py`:
  - `POST /api/v1/learning-path`
- [ ] Handle edge case: missing skill not connected to any current skill (proximity source = "none", reason = "no connection found")
- [ ] Handle edge case: current skills list is empty (all missing skills get source "none")
- [ ] Register router, test manually
- [ ] Write tests

**Deliverables:** Working learning-path endpoint, tests passing.

**Acceptance criteria:**
- `POST /api/v1/learning-path` returns a ranked list of missing skills with a proximity object
- Essential skills appear before optional skills
- Within essential/optional: ESCO tier, then co-occurrence tier, then "none" last
- Results are deterministic (same input → same output)
- Tests pass, ruff passes

**Tests:**
- Unit: learning path with mocked graph data (known distances)
- Integration: learning path with real Neo4j data (spot-check a known occupation)
- Edge cases: no missing skills (returns empty path), all skills disconnected

**Docs to write:**
- `BUILD_LOG.md`: algorithm explained, example walkthrough with real data, performance notes
- `ADR-008-proximity-metric.md`: tiered proximity (ESCO <= 2 hops, then co-occurrence), alternatives, limitations

**Questions the student must be able to answer after this phase:**
1. How do we find the closest current skill for every missing skill in only two queries, and why is `min(length(path))` over `*1..2` enough here (no `shortestPath` needed)?
2. What is the cost of the learning path in number of queries and in graph work, for M missing skills and C current skills?
3. Why do we prioritise essential skills over optional skills in the learning path?
4. Why are ESCO paths (<= 2 hops) ranked before co-occurrence, and why are hops and Jaccard never compared directly?
5. What are the limitations of using hop count as a proxy for "learning difficulty"?

---

### Phase 6: PostgreSQL Benchmark

**Goal:** Import data into PostgreSQL, implement the benchmark harness, run benchmarks, and produce honest results.

**Tasks:**

- [ ] Create `scripts/import_postgres.py`:
  - Create tables and indexes (as specified in section 7)
  - Import the same data from the same CSVs
  - Use `COPY` or batch inserts for speed
  - Print counts to verify match with Neo4j
- [ ] Create `scripts/run_benchmark.py`:
  - Config: list of queries, depth levels, number of warm-up runs, number of measured runs, starting skill URIs
  - Select 10 starting skills (fixed seed random sample, document the URIs)
  - For each query × depth × starting skill:
    - Neo4j: execute Cypher, measure wall-clock time
    - PostgreSQL: execute SQL (recursive CTE), measure wall-clock time
  - Warm-up: 10 runs per query (discarded)
  - Measured: 100 runs per query
  - Collect: mean, median, P5, P95, min, max
  - Write results to `benchmark/results/benchmark_results.json` and `.csv`
- [ ] Run the benchmark
- [ ] Write analysis in `docs/BENCHMARK.md`:
  - Method description
  - Raw numbers table
  - Analysis: at what depth does Neo4j become faster? By how much?
  - Honest: where does PostgreSQL win?
  - Limitations: single machine, Docker overhead, dataset size, cache effects
  - Conclusion: when to use a graph database vs when not to

**Deliverables:** PostgreSQL import script, benchmark harness, results files, written analysis.

**Acceptance criteria:**
- PostgreSQL contains the same node and relationship counts as Neo4j (verified)
- Benchmark runs without errors
- Results are reproducible (running again gives similar numbers)
- `docs/BENCHMARK.md` contains honest analysis, not just "Neo4j is faster"
- Results files are committed (they are small JSON/CSV, not large datasets)

**Tests:**
- Verify PostgreSQL import: count queries match expected
- Benchmark harness: test with a tiny run (2 warm-ups, 5 measured) to verify it produces valid output

**Docs to write:**
- `BUILD_LOG.md`: benchmark setup, how to run it, initial findings
- `docs/BENCHMARK.md`: full analysis
- `ADR-009-benchmark-methodology.md`: why this specific approach, what it measures and doesn't
- `GLOSSARY.md`: add recursive CTE, wall-clock time, percentile, warm-up, benchmark

**Questions the student must be able to answer after this phase:**
1. What is a recursive CTE and how does it simulate graph traversal in SQL?
2. Why do we warm up the database before measuring?
3. At what depth did Neo4j become faster than PostgreSQL in your results? Why?
4. What are the limitations of this benchmark? What would make it more rigorous?
5. In what scenario would you choose PostgreSQL over Neo4j for a graph-like workload?

---

### Phase 7: Backend Hardening

**Goal:** Production-quality backend: comprehensive tests, proper error handling, logging, CI green, documentation complete.

**Tasks:**

- [ ] Review and improve error handling across all endpoints:
  - Custom exception classes
  - Consistent error response format
  - Proper HTTP status codes
- [ ] Add structured logging (Python `logging` module):
  - Log level configurable via env var
  - Request/response logging (not in production detail, but enough for debugging)
- [ ] Add input validation edge cases:
  - URI format validation (must start with `http://data.europa.eu/esco/`)
  - List length limits (max 500 current skills in gap/path requests; ADR-007 — 50 was too low, occupations need up to 178 skills)
  - Handle URL-encoded URIs in path parameters
- [ ] Create `backend/tests/conftest.py`:
  - Shared fixtures: Neo4j test connection, sample data fixtures
  - Decide on test strategy: mock driver (unit) vs real Neo4j in Docker (integration)
  - Document the choice in an ADR
- [ ] Write comprehensive unit tests for all services:
  - `test_skill_service.py` — search, related, get_by_uri
  - `test_occupation_service.py` — search, get_by_uri, get_skills
  - `test_gap_service.py` — gap computation, coverage stats
  - `test_path_service.py` — path ordering, disconnected skills, empty inputs
- [ ] Write integration tests:
  - Use Docker Compose (test profile) or Testcontainers to spin up a Neo4j instance with a small test dataset
  - Test full flow: import test data → query API → verify response
- [ ] Write API/router tests:
  - All endpoints, all status codes, all error cases
  - Response schema validation
- [ ] Ensure `ruff check` and `ruff format --check` pass with zero issues
- [ ] Ensure all tests pass: `pytest --cov=app backend/tests/`
- [ ] Update CI pipeline:
  - Add test coverage reporting
  - Add `ruff check` / `ruff format --check` for `scripts/` (decided in Phase 2)
  - Ensure CI is green
- [ ] Add the graph neighbourhood endpoint (`GET /api/v1/skills/{skill_uri}/neighbourhood`)
- [ ] Write or update `README.md`:
  - How to run locally (Docker Compose)
  - How to run tests
  - API documentation link (Swagger)
  - Environment variables explained

**Deliverables:** Hardened backend, comprehensive test suite, green CI, complete README.

**Acceptance criteria:**
- `pytest --cov=app backend/tests/` passes with ≥80% code coverage
- `ruff check backend/` and `ruff format --check backend/` pass clean
- CI pipeline is green
- All endpoints return correct error responses for invalid inputs
- README explains how to run everything
- Structured logs appear in container output

**Tests:** All tests from above plus:
- Edge case tests: empty strings, very long inputs, special characters in URIs, negative numbers, zero
- Error response format tests

**Docs to write:**
- `BUILD_LOG.md`: testing strategy, coverage results, error handling approach
- `ADR-010-test-strategy.md`: unit vs integration, mocking vs real DB, Testcontainers decision
- `ADR-011-neo4j-auto-commit-reads.md`: `session.run` instead of `execute_query` (from the Phase 6 benchmark)

**Questions the student must be able to answer after this phase:**
1. What is the difference between unit tests and integration tests? Which do you have?
2. How do you test a FastAPI endpoint without starting a real server?
3. What is code coverage, and why is 100% coverage not necessarily better than 80%?
4. How does the service layer pattern work, and why separate routers from services?
5. What structured logging library do you use, and how are log levels configured?

---

### Phase 8: Frontend — Project Setup & Graph Explorer

**Goal:** A working React/TypeScript frontend with a Graph Explorer tab showing a bounded neighbourhood around a selected skill.

**Tasks:**

> **As built (Phase 8, ADR-012/013):** configuration written by hand with exact versions (React 18.3.1, Vite 6.4.6 — Vite 7+ needs Node ≥ 20.19, the dev machine has 20.17 —, TypeScript 5.9.3, ESLint 9 flat config `eslint.config.js`, Prettier, Vitest 4.1.12); Cytoscape.js used directly (no `react-cytoscapejs`); Recharts not installed yet (Phase 10); no router: Phase 8 has one screen, tabs come in Phase 9; extra "Related skills" panel (`source=esco|cooccurrence|both`) so the co-occurrence story is visible; node description not shown (not in the neighbourhood response); occupations are not re-centred (no occupation neighbourhood endpoint).

- [ ] Initialise frontend project:
  - `npm create vite@latest frontend -- --template react-ts`
  - Install dependencies: `react-cytoscapejs`, `cytoscape`, `recharts`, `react-router-dom` (or tabs without routing — decide and document)
  - Configure ESLint + Prettier
  - Configure Vite proxy to backend (`/api` → `http://localhost:8000`)
- [ ] Create `frontend/Dockerfile`:
  - Multi-stage: `node:20-alpine` → build → `nginx:alpine` serving static files
  - Nginx config to proxy `/api` to the backend container
- [ ] Add `frontend` service to `docker-compose.yml`
- [ ] Create API client (`src/api/client.ts`):
  - Typed fetch wrapper for all endpoints
  - Error handling (parse error responses)
- [ ] Create TypeScript types (`src/types/index.ts`):
  - Interfaces matching all API response schemas
- [ ] Create tab layout (`App.tsx`):
  - Three tabs: Graph Explorer, Skill Gap & Learning Path, Results
  - Simple tab switching (state or react-router)
- [ ] Create `SkillSearch` component:
  - Debounced text input calling `/api/v1/skills/search`
  - Autocomplete dropdown showing results
  - Selecting a result triggers the graph explorer
- [ ] Create `GraphExplorer` component:
  - Fetch neighbourhood data from `/api/v1/skills/{uri}/neighbourhood`
  - Render with Cytoscape.js:
    - Skill nodes in one colour, Occupation nodes in another
    - Center node highlighted
    - Edge labels showing relationship type
    - Layout: `cose` (force-directed but deterministic)
    - Max nodes capped at 100 (request limit parameter)
  - Click a node → re-centre the graph on that node (fetch new neighbourhood)
  - Display node details on hover or click (label, type, description)
- [ ] Test manually: search for a skill, see its graph, click a neighbour, see its graph
- [ ] Update CI: add frontend lint step

**Deliverables:** Working frontend with Graph Explorer tab, running in Docker Compose.

**Acceptance criteria:**
- `docker compose up` starts all services (Neo4j, Postgres, API, frontend)
- Frontend is accessible at `http://localhost:5173` (dev) or `http://localhost:3000` (Docker)
- Search returns results and selecting one shows a graph
- Graph shows ≤100 nodes, is interactive (draggable, clickable)
- Clicking a node re-centres the graph
- No console errors in the browser
- ESLint passes

**Tests:**
- TypeScript compiles without errors
- ESLint passes
- (Optional: basic component tests with Vitest + Testing Library)

**Docs to write:**
- `BUILD_LOG.md`: frontend setup, component structure, how Cytoscape.js is configured
- `ADR-012-graph-library-cytoscape.md`: why Cytoscape.js, comparison with alternatives
- `ADR-013-frontend-framework-react.md`: why React + Vite + TypeScript
- `GLOSSARY.md`: add React, Vite, TypeScript, Cytoscape.js, canvas rendering, HMR, proxy

**Questions the student must be able to answer after this phase:**
1. Why do we limit the graph to 100 nodes? What would happen without a limit?
2. How does the Vite dev server proxy API requests to the backend?
3. What is the `cose` layout in Cytoscape.js and how does it position nodes?
4. Why TypeScript instead of plain JavaScript?
5. How does the multi-stage Dockerfile for the frontend work? What does nginx do?

---

### Phase 9: Frontend — Skill Gap & Learning Path Tab

**Goal:** An interactive tab where the user selects an occupation, enters their current skills, and sees the skill gap and learning path.

> **As built (Phase 9, ADR-014):** two tabs with plain React state (Graph Explorer, Skill Gap & Learning Path; Results follows in Phase 10). The gap tab stays mounted (hidden) so its inputs and results survive tab switches; the graph tab re-mounts (its state lives in `App`). One generic `SearchBox` replaces `SkillSearch` and is used for skills and occupations. `SkillGapTab` (state + calls) renders `SkillGapResult` and `LearningPathResult`; the two results sit side by side ("two sections"). Request state is one discriminated union per call (idle / loading / success / error); changing the inputs clears results and ignores late answers. One `describeError()` + `ErrorMessage` for 0 / 404 / 422 / 500 / 502 / 503 / 504 (retry button where it helps). The learning path shows rank, essential/optional, proximity (ESCO hops or Jaccard + shared occupations), closest current skill and reason, in the backend's order.

- [ ] Create `SkillGap` component:
  - Occupation search (autocomplete, reusing `SkillSearch` pattern)
  - "My skills" multi-select (search and add skills to a list, remove with ×)
  - "Analyse" button → calls `POST /api/v1/skill-gap`
  - Display results:
    - Coverage stats (progress bars or percentage indicators)
    - Lists of covered skills (essential, optional) — green
    - Lists of missing skills (essential, optional) — red
- [ ] Create `LearningPath` component:
  - "Generate learning path" button → calls `POST /api/v1/learning-path`
  - Display ranked list:
    - Rank number
    - Skill name
    - Essential/optional badge
    - Proximity score
    - Closest current skill and reason
  - Visual: numbered cards or a vertical timeline
- [ ] Integration: Skill Gap tab has two sections (gap + path), or a "next step" flow
- [ ] Handle loading states (spinner while API call is in progress)
- [ ] Handle error states (display error message if API fails)
- [ ] Handle empty states (no skills selected, no results)

**Deliverables:** Working Skill Gap & Learning Path tab.

**Acceptance criteria:**
- User can search and select an occupation
- User can search and add/remove current skills
- Clicking "Analyse" shows the skill gap breakdown
- Clicking "Generate learning path" shows the ordered learning path
- Loading, error, and empty states are handled
- The UI is usable (not necessarily beautiful, but functional and clear)

**Tests:**
- TypeScript compiles without errors
- ESLint passes
- Manual test: run through the full flow with a known occupation

**Docs to write:**
- `BUILD_LOG.md`: component structure, state management, API integration, UX decisions

**Questions the student must be able to answer after this phase:**
1. How do you manage the list of selected skills in React state?
2. What is a debounced input, and why is it important for search-as-you-type?
3. How do you handle the loading → success → error state transitions?
4. Why is the learning path a POST request? Could it be GET?
5. What would you improve about the UX if you had more time?

---

### Phase 10: Frontend — Results Tab

**Goal:** A Results tab showing benchmark charts, test summary, and a summary of key technical decisions.

> **As built (Phase 10, ADR-015):** one tab "Benchmark Results" with ONLY the benchmark (student's request). Data: `benchmark_results.json` (`metadata` + `summary`, named imports; the raw samples stay out of the bundle) and the two Phase 7 A/B CSVs, imported at build time — no `GET /benchmark/results` endpoint, no number typed by hand. Plain tables + CSS bars instead of Recharts (no new dependency). Sections: what was measured, computed key results + ADR-009 conclusion, warm table with bars, cold table, Phase 7 A/B table with the computed session drift ("absolute times differ per session"), limitations. No "Decisions" / "Test Results" sections (test counts are in no result file). Frontend Docker build context = repository root (root `.dockerignore` allow-list).

- [ ] Create `BenchmarkResults` component:
  - Fetch data from `GET /api/v1/benchmark/results`
  - Bar chart (Recharts): latency comparison Neo4j vs PostgreSQL, grouped by depth
  - Line chart (Recharts): latency vs depth for each database
  - Table with raw numbers
  - Short explanation text below charts
- [ ] Create a "Decisions" section:
  - List of key ADRs with title and one-line summary
  - Link to full ADR files (or inline accordion)
- [ ] Create a "Test Results" section:
  - Summary of test coverage and test counts
  - (Static content, updated at build time or manually)
- [ ] Style the tab for readability

**Deliverables:** Working Results tab with charts and decision summary.

**Acceptance criteria:**
- Benchmark charts render correctly with real data
- Charts are readable (axis labels, legend, tooltip on hover)
- Decision summary accurately reflects the ADRs
- Tab loads without errors

**Tests:**
- TypeScript compiles, ESLint passes
- Charts render with sample data (visual check)

**Docs to write:**
- `BUILD_LOG.md`: charting library usage, data flow from benchmark JSON to charts

**Questions the student must be able to answer after this phase:**
1. How does Recharts render data? What is a declarative charting API?
2. What do the benchmark charts show, and what is the key takeaway?
3. Why show raw numbers alongside charts?
4. What is an Architecture Decision Record (ADR), and why is it useful?
5. If you had to add a new chart (e.g., memory usage), how would you do it?

---

### Phase 11: Final Polish

**Goal:** Everything runs with one command, demo-ready, documented.

> **As built (Phase 11):** `scripts/demo_setup.py` (Python instead of `.sh`/`.ps1`: same on Windows and Linux) runs `docker compose up -d --build`, waits for Neo4j and the API, imports only when Neo4j is empty, verifies, waits for the frontend and opens the browser. Verified from zero in a clean copy of the repository (separate Compose project, empty volumes): import + 24/24 checks, frontend and API working, 63 s with Docker's layer cache. Data persistence verified (`down` + `up` keeps 13,939 skills and 126,051 PostgreSQL rows). The demo walkthrough (3 scenarios) is in README "Demo Walkthrough" and in detail in `docs/STUDY_GUIDE.md` §7; **screenshots are left to the student** (no browser available to the agent). No new features; unused/duplicate items were reported to the student before any removal.

- [ ] Verify `docker compose up --build` starts all services and the system is usable end-to-end
- [ ] Create `scripts/demo_setup.sh` (or `.ps1` / `.py`):
  - Waits for Neo4j to be ready (poll health endpoint)
  - Runs import scripts if database is empty
  - Opens browser to frontend URL
- [ ] Ensure data volume persistence: `docker compose down` → `docker compose up` retains data
- [ ] Create demo data / demo walkthrough:
  - Document 3 example scenarios with screenshots:
    1. "Show me skills related to Python programming" (Graph Explorer)
    2. "I know X, Y, Z — what's the gap for Software Developer?" (Skill Gap)
    3. "In what order should I learn the missing skills?" (Learning Path)
- [ ] Take screenshots, save to `docs/screenshots/`
- [ ] Final README review:
  - Clear "Quick Start" section
  - System requirements (Docker, Docker Compose, ~4GB RAM for Neo4j)
  - All environment variables documented
  - Link to API docs (Swagger)
  - Link to project documentation (docs/)
  - Attribution
- [ ] Final linting pass: `ruff check`, `eslint`, `prettier --check`
- [ ] Final test pass: all tests green, CI green
- [ ] Review all docs for completeness and accuracy

**Deliverables:** Polished, demo-ready project.

**Acceptance criteria:**
- A fresh clone + `docker compose up --build` results in a working system (after import)
- README is sufficient for someone to run the project without additional instructions
- All docs are complete and accurate
- CI is green
- No secrets, no large files, no generated junk in the repo

**Tests:** Full test suite passes. Manual smoke test of all three frontend tabs.

**Docs to write:**
- `BUILD_LOG.md`: final polish notes, screenshots
- `PROGRESS.md`: all phases checked off

**Questions the student must be able to answer after this phase:**
1. Walk me through what happens when someone clones the repo and runs `docker compose up`.
2. How do you handle the startup order problem (API needs Neo4j to be ready)?
3. What would you change if you had another week?
4. How much disk space does the full system use? How much RAM?
5. If someone wanted to add a new ESCO language, what would need to change?

---

### Phase 12: Study Guide

**Goal:** Comprehensive exam-preparation document for the project presentation and technical interview.

**Tasks:**

> **Changed by the student (after Phase 7):** there is ONE study guide, `docs/STUDY_GUIDE.md`, written in Dutch and already created before the frontend (interview with TechWolf on 27 November 2026). The English/Dutch templates were deleted. Phase 12 now means: keep that guide up to date and extend it.

- [ ] Update `docs/STUDY_GUIDE.md` after every phase that changes the demo, numbers or decisions
- [ ] Extend where useful: Cypher basics with project examples, Docker/CI explained, more questions, a one-page cheat sheet
- [ ] Review for accuracy against the repo (no invented numbers)

**Deliverables:** An up-to-date `docs/STUDY_GUIDE.md` (Dutch).

**Acceptance criteria:**
- The guide matches the current repo: demo script, numbers and decisions
- Every number can be traced to BUILD_LOG, BENCHMARK.md, an ADR or a test run
- All references to project code and docs are accurate (correct file paths, correct counts)

**Docs to write:**
- `PROGRESS.md`: Phase 12 checked off
- `BUILD_LOG.md`: final entry

**Questions the student must be able to answer after this phase:**
1. Can you give your 2-minute pitch right now?
2. Pick any question from the question bank — can you answer it from memory?
3. What is the single most important thing you learned from this project?
4. What would you do differently if you started over?
5. How does this project relate to what TechWolf does?

---

### Phase X (Optional): Extension — Embeddings & Similarity Search

> **Only start this phase if ALL of the above is complete, tested, documented, and the student understands everything.**

**Goal:** Add a skill similarity feature using pre-computed embeddings and vector search.

**Tasks (high-level only — expand when/if starting):**

- [ ] Research embedding options: sentence-transformers (e.g., `all-MiniLM-L6-v2`) to embed skill descriptions
- [ ] Pre-compute embeddings for all skills, store in a vector store (Neo4j vector index, or a separate FAISS/pgvector setup)
- [ ] Add endpoint: `GET /api/v1/skills/{uri}/similar` — returns skills with similar descriptions (semantic, not graph-based)
- [ ] Add comparison: graph-based relatedness vs embedding-based similarity — when do they agree/disagree?
- [ ] Document everything in BUILD_LOG.md and an ADR
- [ ] Update frontend Graph Explorer to optionally show embedding-similar skills in a different colour

**This phase is explicitly optional. It is better to have a perfect core than a half-finished extension.**

---

## 10. Documentation System

### Files and Their Purpose

| File | Purpose | When Updated |
|---|---|---|
| `docs/BUILD_LOG.md` | Running log of what was built, how it works, problems met, decisions made. Written DURING development, not after. | After each task or logical chunk of work. |
| `docs/PROGRESS.md` | Checklist of all phases and tasks. Current status at a glance. | After each task is completed. |
| `docs/GLOSSARY.md` | Every technical concept used in the project, explained in 2–4 sentences with an example. | When a new concept is first used. |
| `docs/BENCHMARK.md` | Benchmark methodology, raw results, charts, honest analysis, limitations. | Written in Phase 6, finalised in Phase 11. |
| `docs/decisions/ADR-XXX-title.md` | One ADR per non-trivial decision: context, options, decision, consequences, when you'd choose differently. | At the moment the decision is made. |
| `docs/STUDY_GUIDE.md` | Interview study guide (Dutch): pitches, decisions, model answers, numbers, demo script. | Written after Phase 7; updated after every phase. |

### ADR Format

```markdown
# ADR-XXX: Title

## Status
Accepted / Superseded by ADR-YYY / Deprecated

## Context
What is the situation? What problem or decision are we facing?

## Options Considered
1. **Option A** — description, pros, cons
2. **Option B** — description, pros, cons
3. **Option C** — description, pros, cons

## Decision
We chose Option A because...

## Consequences
- Positive: ...
- Negative: ...
- Risks: ...

## When I Would Choose Differently
If [different context], I would choose [different option] because [reason].
```

### BUILD_LOG.md Entry Format

````markdown
## Phase N — Task Description
**Date:** YYYY-MM-DD

### What Was Built
- [description of what was implemented]

### How It Works
[Step-by-step explanation of data flow and logic, as if explaining to a colleague who didn't write the code]

### Key Files
- `path/to/file.py` — [what this file does]

### Code Explained
[Important code snippets with line-by-line annotations where the reasoning is not obvious]

### Problems Met and Solutions
- **Problem:** [what went wrong]
  **Solution:** [how it was fixed and why this approach]

### How to Run / Test
```bash
[exact commands]
```

### Student Check — 5 Questions
1. [question]  → [answer]
2. [question]  → [answer]
3. [question]  → [answer]
4. [question]  → [answer]
5. [question]  → [answer]
````

---

## 11. Agent Working Rules

> These rules apply to any coding agent implementing this plan. They are non-negotiable.

1. **Always read `PROJECT_PLAN.md` and `docs/PROGRESS.md` at the start of every session.** Work on one phase at a time and do not start the next phase until acceptance criteria are met and documented.

2. **After each task:** update `BUILD_LOG.md` and `PROGRESS.md`, then run tests and linting.

3. **Create an ADR at the moment of any non-trivial decision.** Non-trivial means: choosing between alternatives, making a trade-off, or deviating from a common approach.

4. **Do not add features, libraries or technologies that are not in the plan without asking the student first and writing an ADR.** If a library from the plan is unavailable or broken, stop and report.

5. **If something is ambiguous or unverified, stop and ask the student.** Never invent data, counts, benchmark numbers, or results. All numbers must come from actual runs.

6. **Keep code simple, typed, readable and commented where the reasoning is not obvious.** Prefer clarity over cleverness. The student must be able to explain every file.

7. **Never commit secrets.** Use `.env.example` with placeholder values. Pin all dependency versions in `pyproject.toml` / `package.json`.

8. **Every phase ends with a short "Student check" in BUILD_LOG.md:** 5 questions the student should now be able to answer, with answers.

9. **Keep changes small and focused, one logical change each,** so they can be reviewed and committed cleanly (see the Git rules in rule 11).

10. **Planning vs execution:** this plan is written by the planning model. Each phase contains enough detail (exact files, commands, expected outputs, example queries) that a faster execution model can implement it without making architectural decisions. If an execution agent finds a decision is needed, it must stop and flag it.

11. **GIT RULES (strict):**
    - The remote repository is `BooneThomas/esco-skills-graph` (GitHub), already cloned locally. Work on the `main` branch unless the student says otherwise.
    - The agent NEVER runs write commands in git: no `git add`, `git commit`, `git push`, `git merge`, `git rebase`, `git reset`, `git tag`, and no changes to the git config. Read-only commands (`git status`, `git diff`, `git log`) are allowed.
    - The student makes ALL commits and pushes personally. Therefore no "Co-authored-by", "Generated with", "Claude", "AI" or similar mention may appear in any file, README, code comment, doc or proposed commit message.
    - At the end of each completed phase (and only then):
      1. Make sure all tasks are done, tests and linting pass, and BUILD_LOG.md, PROGRESS.md, ADRs and the phase's "Student check" are updated.
      2. Show a summary: what was built, files changed (`git status`, `git diff --stat`), test results.
      3. Check that no secrets, `.env` files, large raw datasets or generated junk would be included (verify `.gitignore`).
      4. Give the student the exact commands to run themselves, in a code block, for example:
         ```bash
         git status
         git add <explicit list of files or folders>
         git commit -m "Phase 3: related skills endpoint"
         git push origin main
         ```
      5. Then STOP and wait. Do not start the next phase until the student confirms the commit was made.
    - If a phase is large, propose several logical commits (each with its own `git add` list and message) in order.
    - Commit message style: imperative mood, short, e.g. `Add ESCO import script for Neo4j`. No emojis.
    - Never suggest `git add .` or `git add -A` blindly; list explicit paths so nothing unwanted is staged.

---

## 12. Risks and Mitigations

| # | Risk | Impact | Likelihood | Mitigation |
|---|------|--------|------------|------------|
| 1 | **ESCO download requires email and manual steps** | Blocks Phase 1 | High | Document the manual download process clearly. Provide a verification script. Consider caching the CSV files locally (gitignored). |
| 2 | **ESCO CSV column names differ from documentation** | Blocks Phase 2 import | Medium | Phase 1 inspection script verifies actual columns. Import script adapts based on actual headers, not assumed ones. |
| 3 | **Neo4j takes too long to start in Docker** | Slows development and CI | Medium | Add health check in Docker Compose. Backend waits for Neo4j with retry logic. CI uses service containers with health checks. |
| 4 | **Multi-hop Cypher queries at depth 4+ are slow** | Bad UX, benchmark inconclusive | Medium | Limit max depth to 4 in the API. Document the performance cliff and explain why (exponential path explosion). Profile with `EXPLAIN` / `PROFILE`. |
| 5 | **skillSkillRelations.csv has few rows** | Graph is sparse, traversals return few results | **Occurred** (Phase 1: 5,818 rows, 40.5% coverage) | Resolved with option D: co-occurrence over shared occupations, computed at query time with Jaccard ≥ 0.2 and ≥ 2 shared occupations (71.0% coverage). API `source=esco|cooccurrence|both`. See ADR-004, sections 6.1 and 6.3. |
| 6 | **React + Cytoscape.js integration issues** | Blocks frontend Phase 8 | Low-Medium | The `react-cytoscapejs` wrapper is well-documented. Fallback: use Cytoscape.js directly with React refs. |
| 7 | **PostgreSQL recursive CTE hits performance wall** | Benchmark is one-sided | Low | This is actually an expected and documentable result. If PostgreSQL is always slower, explain why (CTE materialisation, join explosion). If PostgreSQL is competitive, explain that too. |
| 8 | **Student cannot explain a technical choice** | Fails interview | Medium | Every phase has "Student Check" questions. The Study Guide has 60+ questions with answers. Build understanding incrementally, not at the end. |
| 9 | **Scope creep: temptation to add features** | Project takes too long, core is incomplete | Medium | Agent Rule 4: no unplanned additions. The optional Phase X is explicitly gated behind core completion. |
| 10 | **Docker Compose port conflicts on student's machine** | Cannot run locally | Low | Use non-standard ports (7474, 7687, 8000, 5173). Document port requirements. `.env` allows overriding. |
| 11 | **CI/CD is slow or flaky** | Frustration, slows development | Low | Keep CI simple: lint + unit tests only (no integration tests requiring Docker services in CI, unless GitHub Actions services are configured). |
| 12 | **ESCO licence violation** | Legal risk | Low | Include attribution in README and frontend. Document licence requirements. Do not modify ESCO data without noting it. |

---

## 13. Open Questions for the Student

Before starting Phase 0, please answer these questions:

1. **ESCO Download:** Have you already downloaded the ESCO CSV files, or do you need instructions? The download process requires submitting your email on the ESCO website. If you have them already, which version?

2. **Docker Experience:** Are Docker and Docker Compose installed and working on your machine? Have you used them before, or do you need a refresher?

3. **Neo4j Experience:** Have you used Neo4j before (e.g., in coursework)? If so, are you comfortable with basic Cypher syntax, or would you like extra explanations in the build log?

4. **Python Environment:** Do you use a Python version manager (pyenv, conda)? Do you have Python 3.12 installed locally (for development outside Docker), or do you prefer to develop entirely inside containers?

5. **Frontend Experience:** How comfortable are you with React and TypeScript? Have you used them before, or will this be a learning opportunity? This affects how much explanation goes into the frontend phases.

6. **Node.js:** Do you have Node.js and npm installed locally (for frontend development with HMR)? Which version?

7. **Time Budget:** You mentioned ~2–3 weeks part-time. Roughly how many hours per day/week do you plan to spend? This helps calibrate whether Phase X is realistic.

8. **Operating System:** You appear to be on Windows. Do you use WSL2 for development, or native Windows? Docker Desktop or an alternative?

9. **IDE:** Which IDE/editor do you use? (Relevant for extensions like ESLint integration, Cypher syntax highlighting.)

10. **Demo Audience:** When you present this project, will the interviewers have access to a running version, or will you present from screenshots/recordings? This affects how much effort goes into visual polish.

11. **Git Branching:** The plan assumes working on `main`. Would you prefer to use feature branches per phase (e.g., `phase-3-related-skills`)?

12. **Language Preference:** The study guides will be in English and Dutch. For the BUILD_LOG and other docs, do you want English only, or also Dutch?

---

> **Next step:** Answer the questions above. Once answered, the coding agent will begin Phase 0 implementation.
