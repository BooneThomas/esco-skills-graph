# Glossary

> Every technical concept used in this project, explained in 2–4 sentences with an example. Terms are added as they first appear in the project.

---

## Graph database
A database that stores data as **nodes** (things) and **relationships** (connections between things), instead of rows and columns. Graph databases excel at traversal queries: "find everything connected to X within N steps." Example: Neo4j stores "Software developer" (Occupation node) connected to "Python programming" (Skill node) via a `REQUIRES_SKILL` relationship.

## Node
The fundamental unit in a graph database — represents a thing or entity. Nodes have **labels** (their type) and **properties** (their attributes). Example: `(:Skill {uri: "http://...", preferredLabel: "Python programming"})`.

## Relationship
A directed, typed connection between two nodes in a graph database. Like nodes, relationships can have properties. Example: `(:Occupation)-[:REQUIRES_SKILL {relationType: "essential"}]->(:Skill)`. In Neo4j, relationships always have a direction, but queries can match them in either direction.

## Label
A tag on a node that indicates its type or category. A node can have multiple labels. Example: `Skill`, `Occupation`, `ISCOGroup`. Labels enable fast filtering: `MATCH (s:Skill)` only scans Skill nodes, not all nodes.

## Property
A key-value pair stored on a node or relationship. Example: `{preferredLabel: "Python programming", reuseLevel: "cross-sector"}`. Properties are like columns in a relational table, but each node can have different properties.

## Cypher
The declarative query language for Neo4j (similar to SQL for relational databases). Cypher uses ASCII art patterns to describe graph shapes: `(a)-[:REL]->(b)` means "find node a connected to node b via a REL relationship." Example: `MATCH (o:Occupation)-[:REQUIRES_SKILL]->(s:Skill) RETURN s.preferredLabel`.

## Traversal
Following relationships from one node to other nodes, potentially across multiple hops. Example: a 2-hop traversal from "Python programming" via `RELATED_TO` edges finds skills that are related to Python's related skills. This is what graph databases do natively and what SQL must simulate with recursive queries.

## Index
A data structure that speeds up lookups. Without an index, the database scans every node/row. With an index on `Skill.uri`, finding a skill by URI is instant regardless of how many skills exist. Neo4j creates an index automatically when you create a uniqueness constraint.

## Constraint
A rule that the database enforces. A uniqueness constraint ensures that no two nodes with the same label can have the same value for a property. Example: `REQUIRE (s:Skill) s.uri IS UNIQUE` — no two Skill nodes can have the same URI. Creating a constraint also creates an index.

## ESCO
**European Skills, Competences, Qualifications and Occupations** — an open classification system published by the European Commission. Version v1.2.1 (used here, see ADR-003) contains 3,039 occupations and 13,939 skill/knowledge concepts, linked by 126,051 occupation-skill relations. Skills are typed as "skill/competence" (what you can do) or "knowledge" (what you know), and have a `reuseLevel` (transversal, cross-sector, sector-specific, occupation-specific). It is the dataset this project is built on. Available at https://esco.ec.europa.eu.

## ISCO
**International Standard Classification of Occupations** — a hierarchical classification of occupations published by the International Labour Organization (ILO). ESCO occupations are grounded in ISCO-08 (the 2008 version). Example: ISCO group "2512" = "Software developers."

## URI
**Uniform Resource Identifier** — a string that uniquely identifies a resource. ESCO uses HTTP URIs to identify every concept, e.g. `http://data.europa.eu/esco/skill/abcdef`. Using URIs as identifiers means concepts are globally unique and can be cross-referenced with other linked data sources.

## CSV
**Comma-Separated Values** — a plain text file format where each line is a record and fields are separated by commas (or semicolons). The ESCO dataset is distributed as CSV files. Easy to open in Excel and easy to parse in Python with the `csv` module or pandas.

## ETL
**Extract, Transform, Load** — the process of taking data from a source (Extract), cleaning/reshaping it (Transform), and inserting it into a target database (Load). The ESCO import scripts in Phase 2 perform an ETL: read CSV files → parse and validate → load into Neo4j.

## Docker
A platform for running applications in isolated **containers**. A container packages the application code together with its runtime environment (Python version, libraries, etc.), so it runs the same way on every machine. Example: the `neo4j:5-community` Docker image contains Neo4j and everything it needs to run.

## Docker Compose
A tool for defining and running multiple Docker containers as a single service. Using a `docker-compose.yml` file, one command (`docker compose up`) starts all services (Neo4j, PostgreSQL, API). Services can communicate with each other by name (e.g. the API connects to `neo4j:7687`).

## CI/CD
**Continuous Integration / Continuous Delivery** — the practice of automatically running tests, linting, and builds every time code is pushed to a repository. This project uses GitHub Actions as the CI platform. If a test fails, the CI pipeline turns red and the developer is notified before the broken code merges.

## FastAPI
A modern Python web framework for building REST APIs. It automatically validates request data using Pydantic type hints and generates interactive API documentation (Swagger UI). Example: `@app.get("/api/v1/health")` creates an HTTP GET endpoint that the browser or curl can call.

## REST
**Representational State Transfer** — an architectural style for web APIs. REST APIs use HTTP verbs (GET, POST, PUT, DELETE) and URLs to represent resources and actions. Example: `GET /api/v1/skills/search?q=python` retrieves skills matching "python." The response is JSON.

## Pydantic
A Python library for data validation using type hints. Define a class with typed fields, and Pydantic automatically validates incoming data and raises clear errors if something is wrong. Example: a `SkillGapRequest` model ensures `occupationUri` is a non-empty string and `currentSkillUris` is a list.

## Multi-stage Dockerfile
A Dockerfile with multiple `FROM` instructions. The first stage (builder) compiles or installs dependencies. The final stage (runtime) copies only what's needed from the builder, resulting in a smaller, cleaner image. Example: install Python packages in stage 1 (needs build tools), copy only the installed packages to stage 2 (no build tools needed at runtime).

## Volume (Docker)
A persistent storage location managed by Docker. Data written to a volume survives `docker compose down` (unlike data written inside the container, which disappears). Example: `neo4j_data` volume stores the Neo4j database files so the imported ESCO data is not lost when you restart the container.

## Ruff
A fast Python linter and formatter written in Rust. It replaces three separate tools: `flake8` (linting), `black` (formatting), and `isort` (import sorting). Configured via `pyproject.toml`. Running `ruff check` finds code errors and style issues; `ruff format` applies automatic formatting.

## HMR
**Hot Module Replacement** — a feature of modern JavaScript bundlers (like Vite) that automatically updates the browser when you save a file, without a full page reload. This makes frontend development much faster.

## Lifespan (FastAPI)
A modern way to handle startup and shutdown events in FastAPI. Using `@asynccontextmanager`, code before `yield` runs at application startup and code after `yield` runs at shutdown. Preferred over the deprecated `@app.on_event("startup")` pattern.

## Data quality
How fit a dataset is for its purpose: complete (no missing values where they matter), unique (no unintended duplicates), consistent (references point to things that exist) and valid (values from the expected set). Example: the Phase 1 inspection found 21 skill URIs that appear twice in `skills_en.csv`; the copies differ only in `modifiedDate`, so they are harmless if the import keeps one node per URI.

## Referential integrity
Every reference in one table (or file) points to a record that actually exists in another. Example: every `skillUri` in `occupationSkillRelations_en.csv` must exist as a `conceptUri` in `skills_en.csv`. The inspection script checks this for all relation files; in ESCO v1.2.1 there are 0 broken references.

## Idempotent
An operation is idempotent if running it once or many times gives the same result. Example: an import that uses Cypher `MERGE (s:Skill {uri: $uri})` creates the node the first time and finds the existing node the second time, so re-running the import never creates duplicates. `CREATE` would not be idempotent.

## Connected component
A group of nodes in which every node can reach every other node by following edges (ignoring direction), with no edges to nodes outside the group. Example: the ESCO skill-skill relations form 631 components; the largest contains 2,724 skills, and 247 are isolated pairs. A path between two skills only exists if they are in the same component.

## MERGE (Cypher)
"Find this pattern, or create it if it does not exist." `MERGE (s:Skill {uri: $uri})` returns the existing node when there is one, otherwise it creates it. This is what makes our import idempotent. `CREATE` always adds a new node, so a second run would double the graph.

## UNWIND (Cypher)
Turns a list into rows, one row per element. The import sends 1,000 CSV rows as one list parameter and uses `UNWIND $rows AS row` to process them in a single query and transaction. That is much faster than 1,000 separate queries.

## LOAD CSV
A Cypher command that reads a CSV file directly inside Neo4j: `LOAD CSV WITH HEADERS FROM 'file:///skills.csv' AS row`. It is fast, but the file must be in Neo4j's `import/` folder. We chose Python batches instead (ADR-006).

## Batch / transaction
A transaction is a unit of work that either succeeds completely or not at all. The import sends one transaction per batch of 1,000 rows. That is small enough to keep memory low, and large enough to avoid one network round trip per row.

## Co-occurrence
Two items co-occur when they appear together in the same context. In this project, two skills co-occur when the same occupation requires both. Example: "Python" and "C++" are both required by 46 occupations. We compute co-occurrence at query time and do not store it (ADR-004).

## Jaccard similarity
Overlap of two sets divided by their union: |A ∩ B| / |A ∪ B|, between 0 (nothing in common) and 1 (identical). For skills, A and B are the sets of occupations that require them. It corrects for generic skills: a skill required by 334 occupations has a large union with everything, so its Jaccard stays low. Example: Python vs C++ = 46 / (49 + 47 − 46) = 0.92.

## Endpoint
One URL plus HTTP method that the API answers, e.g. `GET /api/v1/skills/search`. In FastAPI, every endpoint is a Python function with a decorator such as `@router.get("/search")`.

## Path parameter / query parameter
A path parameter is part of the URL path and identifies a resource: in `/api/v1/skills/{skill_uri}/related`, `skill_uri` is a path parameter. A query parameter comes after `?` and modifies the request: `?source=esco&depth=2`. FastAPI reads both from the function signature and validates them (e.g. `depth` must be 1–4, otherwise 422).

## URL encoding
Replacing characters that have a meaning in URLs with `%XX` codes. An ESCO URI contains `:` and `/`, so it is sent as `http%3A%2F%2Fdata.europa.eu%2F...`. The server decodes it before routing. That is why the route uses `{skill_uri:path}`, which allows slashes inside the parameter.

## Dependency injection
A function does not create what it needs; it receives it from outside. In FastAPI, `driver: Driver = Depends(get_driver)` means "call get_driver for each request and pass the result in". Tests swap the dependency with `app.dependency_overrides[get_driver] = ...`, so no database is needed.

## Connection pool
A set of open database connections that are reused instead of opened per request. The Neo4j driver keeps a pool. That is why we create ONE driver at startup (in the lifespan) and close it at shutdown.

## Full-text index
An index that splits text into words (tokens) and finds nodes by word or prefix, ranked by relevance, like a search engine. Neo4j's full-text indexes use Apache Lucene. Example: `CALL db.index.fulltext.queryNodes('skill_label_fulltext', 'pyth*')` finds "Python (computer programming)". It is much faster than `WHERE label CONTAINS 'pyth'`, which scans every node.

## Lucene query syntax
The query language of full-text indexes: `*` (prefix), `AND`/`OR`, `+`, `-`, `"..."`, `:` and others have a special meaning. User input such as `c++` would break the query, so the service escapes these characters with a backslash.

## Integration test
A test that uses real components together, e.g. the service with a real Neo4j database. It is slower than a unit test (which replaces the database with a fake), but proves that the Cypher works on the real data. Our integration tests are skipped automatically when Neo4j is not running, e.g. in CI.

## Request body
Data sent with the request itself (here as JSON), instead of in the URL. `POST /api/v1/skill-gap` receives `{"occupationUri": ..., "currentSkillUris": [...]}`. FastAPI validates it against a Pydantic model (`SkillGapRequest`) and returns 422 if it does not match.

## HTTP status codes (used in this API)
- `200 OK`: success.
- `404 Not Found`: the requested occupation or skill does not exist.
- `405 Method Not Allowed`: wrong method, e.g. `GET` on `/skill-gap`.
- `422 Unprocessable Entity`: the input fails validation, e.g. `depth=5` or a missing `occupationUri`.
- `500 Internal Server Error`: a bug or a database failure.

## Set difference / intersection
Operations on sets. Intersection A ∩ B: elements in both sets. Difference A − B: elements in A that are not in B. The skill gap is exactly this: covered = required ∩ current, missing = required − current. Python's `set` makes membership checks O(1).

## Domain error
An exception that describes a problem in terms of the application, not of HTTP. Example: `NotFoundError("Occupation ... not found")`. Services raise it and the router translates it into a 404, so the services do not depend on FastAPI and can be reused and tested on their own.

## Heuristic
A practical rule that gives a good-enough answer without proof that it is optimal. The learning path ranking is a heuristic: "learn first what is closest to what you know". Being close in the graph does not guarantee that a skill is easier to learn.

## Tiered ranking
Sorting by a fixed sequence of criteria, where a later criterion only breaks ties of the earlier ones. The learning path sorts by essential/optional, then tier (esco, cooccurrence, none), then the score within the tier, then the label. That way, scores in different units (hops vs Jaccard) are never compared with each other.

## Deterministic
The same input always gives the same output. The learning path ends every sort with the label as tie-breaker, so two requests with the same skills give an identical ranking. That makes it testable and predictable for the user.

## Batching (queries)
Sending the work for many items in one query instead of one query per item. The learning path asks the proximity of all missing skills in one `UNWIND $missingUris` query (plus one for tier 2) instead of up to 2 queries per skill. That means fewer network round trips and lets the database plan the work once.

## Benchmark
A repeatable measurement that compares the performance of systems under the same conditions: same data, same queries, same machine, same method. Our benchmark compares Neo4j and PostgreSQL on two queries and first checks that both return exactly the same rows. Otherwise you would be comparing different work.

## Recursive CTE
A SQL query that refers to itself: `WITH RECURSIVE walk AS (base case UNION recursive case)`. The base case gives the direct neighbours; the recursive case joins the previous level with the edge table again, until a depth limit. It is how SQL simulates a graph traversal: each level is one extra join.

## Wall-clock time
The real elapsed time as a clock on the wall would measure it, including network, driver and waiting, not only the database's internal work. We measure client-side wall-clock time (`time.perf_counter`) from sending the query until all rows are received, because that is what the API experiences.

## Percentile (median, p95)
The value below which a given share of the measurements falls. The median (p50) is the middle value: half the runs are faster. p95: 95% of runs are faster, so it describes the "slow but normal" case. Both are more robust than the mean, which a few outliers (e.g. a garbage-collection pause) can pull up.

## Warm-up / cold vs warm
The first executions of a query are slower: data has to be read into memory (cache), the query plan has to be compiled, and the JVM (Neo4j) still has to optimise its code. Warm-up runs are executed and thrown away before measuring the "warm" state. A "cold" measurement is the first execution after a restart of the database containers.

## Query planner / cardinality estimate
Before running SQL, PostgreSQL's planner chooses how to execute it (which index, which join type), based on estimated row counts. A wrong estimate leads to a bad plan. In Phase 6 the planner guessed about 50,000 rows for a recursive CTE that produced 41, chose a full table scan, and was 2.6–4.6× slower than necessary (measured). Rewriting the query fixed it.

## Index-only scan
PostgreSQL answers a query from the index alone, without reading the table rows, because all needed columns are in the index. Our covering index `(skill_uri, occupation_uri)` makes the co-occurrence lookups index-only. `VACUUM` keeps the visibility map up to date, which index-only scans need.

## Index-free adjacency
The storage principle of a native graph database: each node stores direct references to its relationships, so following a relationship costs the same regardless of the total graph size. A relational database instead looks up neighbours through an index (O(log n) per step). Our benchmark shows that this advantage does not automatically win at this data size.

## Unit test vs integration test vs end-to-end test
- A unit test checks one function in isolation, with fakes for everything outside it (our `FakeDriver`).
- An integration test checks several real parts together, e.g. a service with a real Neo4j.
- An end-to-end test goes through the whole chain: HTTP request → router → service → database → JSON response.

Our fixture-graph tests are end-to-end on a tiny graph; our ESCO tests are integration tests on the real data.

## Test fixture
Prepared state or objects that tests need, created by setup code. In pytest a fixture is a function marked `@pytest.fixture` that a test receives by naming it as a parameter, e.g. `client` or `fixture_driver`. The "fixture graph" is a small, known dataset loaded into a test database, so expected results can be computed by hand.

## Code coverage
The share of code lines executed by the tests (measured with `pytest-cov`). Our coverage is 96–97%, and CI fails below 80%. High coverage only says that lines *ran*, not that their results were *checked*. 100% is not automatically better: the last percent is often trivial code, and chasing it costs time without catching more bugs.

## Service layer pattern
Splitting the code into routers (HTTP: validation, status codes) and services (logic and queries, with no HTTP). The router translates the service's domain errors into HTTP errors. Benefits: services can be tested without FastAPI and reused (the learning path reuses the skill gap), and each layer has one job.

## Structured logging
Log lines with a fixed set of named fields instead of free text, e.g. `level=INFO logger=app request method=GET path=/api/v1/health status=200 duration_ms=1.2`. We use Python's standard `logging` module with a key=value format; no extra library. The level comes from `LOG_LEVEL`.

## Middleware
Code that runs around every request: before the endpoint and after the response. Our request-logging middleware starts a timer, calls the endpoint, then logs the method, path, status and duration.

## Auto-commit vs managed transaction (Neo4j)
- `session.run(query)` is an auto-commit transaction: Neo4j commits it by itself, so there is no separate BEGIN/COMMIT exchange. It is cheaper, but the driver does not retry it on transient errors.
- `driver.execute_query` / `session.execute_read` are managed transactions: BEGIN + RUN + COMMIT, retried automatically.

The API uses auto-commit for its short reads (ADR-011); the import uses managed transactions for its writes.

## CI service container
An extra container that GitHub Actions starts next to the job, e.g. a Neo4j database, reachable on `localhost`. Our CI starts `neo4j:5.26.33-community` and runs the fixture-graph tests against it.

## Pinning (versions)
Fixing an exact version (`neo4j:5.26.33-community`, `fastapi==0.115.6`) instead of a moving tag (`neo4j:5-community`), so every build uses exactly the same software. It makes benchmarks and bugs reproducible.

## React
A JavaScript library for building user interfaces from **components**: functions that receive data (props) and return what should be on screen. When the **state** changes (e.g. the selected skill), React re-renders the affected components. Example: `<GraphExplorer center={skill} />` redraws the graph when `skill` changes.

## Hook (React)
A function starting with `use` that gives a component state or side effects.
- `useState`: remember a value between renders.
- `useEffect`: run code after rendering, e.g. fetch data, with a cleanup function.
- `useRef`: keep a reference to a DOM element or object without re-rendering.
- `useCallback`: keep the same function between renders.

Our own hook `useDebouncedValue` combines `useState` and `useEffect`.

## Vite
A build tool and development server for frontend code. `npm run dev` serves the app with hot reloading; `npm run build` produces optimised static files in `dist/`. It replaces older bundlers such as webpack and has a simpler configuration.

## TypeScript
JavaScript with types. `interface RelatedSkill { jaccard: number | null }` describes the API's JSON. If the code uses a field that does not exist, or forgets that it can be `null`, `tsc` reports an error before the code runs. It is checked in CI with `npm run typecheck`.

## Cytoscape.js
A JavaScript library for drawing and interacting with graphs (nodes and edges) in the browser. It has layouts (e.g. `cose`), CSS-like styling, and events such as a click on a node. We use it directly: React gives it an empty `<div>`, and Cytoscape draws inside it (ADR-012).

## Canvas rendering
Drawing pixels on an HTML `<canvas>` element instead of creating one HTML element per node. It is fast for hundreds of nodes, but the drawn nodes are not visible in the browser's element inspector. Cytoscape.js renders on a canvas.

## Force-directed layout (cose)
A layout that treats edges as springs and nodes as repelling charges, then moves the nodes until the forces balance. Connected nodes end up close together. `cose` (Compound Spring Embedder) is Cytoscape's built-in version. We start it from a `circle` layout so that it does not start from random positions.

## Proxy (dev server / nginx)
A server that forwards requests to another server. The browser calls `/api/v1/...` on the frontend's own address. Vite (development) or nginx (Docker) forwards the call to the FastAPI backend. Because the browser sees one origin, no CORS configuration is needed, and the code uses the same URLs everywhere.

## Debounce
Waiting until input has stopped changing for a short time before acting on it. Search-as-you-type waits 250 ms after the last keystroke, so typing "python" sends one request instead of six.

## Race condition (in the UI)
When two asynchronous requests overlap and finish in the wrong order, e.g. the results for "py" arrive after those for "python" and overwrite them. Our effects set a `cancelled` flag in their cleanup and ignore responses for an outdated query.

## nginx
A small, fast web server. In the frontend Docker image it serves the built static files and forwards `/api` to the backend container. Unknown paths fall back to `index.html`, so the app also loads on a deep link.

## Multi-stage Docker build
A Dockerfile with several `FROM` stages. The frontend's first stage (Node) installs the dependencies and builds the app; the second stage (nginx) copies only the built files. The final image (74.4 MB) contains no Node.js and no `node_modules`.

## npm ci / package-lock.json
`package.json` lists the dependencies with exact versions; `package-lock.json` records the exact version of every package, including indirect ones. `npm ci` installs exactly what the lock file says, so CI, Docker and every laptop get the same code.

## State (React) and lifting state up
State is data that a component remembers between renders (`useState`); changing it re-renders the component. "Lifting state up" means keeping state in a common parent, so that it survives when a child disappears, or so that two children can share it. The graph history lives in `App`; that is why switching tabs does not lose the centre skill.

## Container vs presentational component
- A container component owns state and calls the API: `SkillGapTab`.
- A presentational component only receives data through props and renders it: `SkillGapResult`, `LearningPathResult`.

This split makes the display parts simple and reusable.

## Discriminated union (TypeScript)
A type that is one of several shapes, told apart by a common field. For example: `{state: 'loading'} | {state: 'success', data} | {state: 'error', error}`. After checking `call.state === 'success'`, TypeScript knows that `call.data` exists. Impossible combinations, such as "loading and failed at the same time", cannot be written.

## Immutable update
Creating a new array or object instead of changing the old one, e.g. `[...list, skill]` instead of `list.push(skill)`. React compares references to decide whether something changed; a mutated array has the same reference, so the screen would not update.

## Stale response
An answer that arrives for a request whose inputs have changed in the meantime. Showing it would display a result that does not match the screen. The search boxes use a `cancelled` flag; the gap tab uses a `generation` counter in a `useRef` and ignores old answers.

## Generic component (TypeScript)
A component with a type parameter, e.g. `SearchBox<T>`. It works for any item type, as long as you pass functions that say how to get a key and a label from an item. One component serves skills and occupations.

## HTTP 502 / 504 (gateway errors)
Errors from a proxy (nginx or the Vite dev server), not from the backend itself. 502 Bad Gateway or 504 Gateway Timeout mean the proxy could not get an answer from the API container. Measured in Phase 9: with the API container stopped, nginx answered 504. Since the nginx DNS resolver (Phase 11) it answers 502 ("api could not be resolved") after about 4 s. The frontend shows both as "API not reachable".

## Build-time data (static import)
Data that is put into the app when it is built, not fetched while it runs. The Results tab imports `benchmark/results/*.json` and `*.csv` during `npm run build`, so the numbers are part of the JavaScript bundle. It needs no API call and cannot drift from the files, but a new benchmark run means rebuilding the frontend (ADR-015).

## Tree-shaking
The bundler removes code and data that nothing uses. Because the Results tab imports only `metadata` and `summary` from the benchmark JSON (named imports), Vite leaves the large `per_skill` raw samples out of the bundle. Verified: `samples_ms` does not occur in the built JavaScript.

## Docker build context and .dockerignore
The build context is the folder whose files Docker may copy into an image (`context:` in docker-compose.yml). The frontend's context became the repository root, because the build needs `benchmark/results/`. A `.dockerignore` file decides what is left out. Ours is an allow-list: ignore everything (`*`), then let in only `frontend/` and `benchmark/results/`. That keeps out the ESCO CSVs, `node_modules` and `.git`.

## Ratio / speed factor (benchmark)
Our ratio is the PostgreSQL median divided by the Neo4j median. Above 1, Neo4j is faster: 1.24 means PostgreSQL needs 24% more time. Below 1, PostgreSQL is faster: 0.51 means Neo4j needs about 1.96× as long. Within 5% of 1, the tab calls it "about equal" instead of declaring a winner on noise.

## Smoke test
A quick check that the system starts and its main paths work end-to-end, without testing every detail. Example (Phase 11): start from a clean copy, run `scripts/demo_setup.py`, call the API and open the three tabs. If smoke comes out, there is no point in deeper testing.

## Health check and startup order
A health check is a command Docker runs regularly to decide whether a container is "healthy", e.g. "does Neo4j's web port answer?". `depends_on: condition: service_healthy` makes the API container wait for that. It is not a full guarantee: Neo4j's Bolt port can open a little later. That is why `demo_setup.py` also waits for a real Neo4j connection and for `/api/v1/health`, and why the API answers 503 instead of crashing when Neo4j is not reachable.

## Docker Compose project
Compose groups the containers, networks and volumes of one `docker-compose.yml` under a project name, by default the folder name (`esco-skills-graph`). Volume names get it as a prefix: `esco-skills-graph_neo4j_data`. The Phase 11 clean-start test ran as the separate project `esco-fresh-test`, with its own empty volumes, so `down -v` there could not touch the real data.

## Clean clone test
Checking that the project works for someone who has nothing but the repository: no local caches, no data in the database, no installed packages besides the stated prerequisites. It catches files that were never committed, steps that were never documented, and dependencies that are only on the developer's machine. (Example from Phase 8: a gitignore rule silently hid `frontend/src/lib/`.)

## DNS resolver (nginx in Docker)
DNS turns a name (`api`) into an IP address. Docker runs a small DNS server in every user-defined network at `127.0.0.11`, which knows the containers by their service names. By default nginx looks a name in `proxy_pass` up **once**, at start-up, and keeps that address. With `resolver 127.0.0.11 valid=10s;` and the address in a variable (`set $api_upstream http://api:8000; proxy_pass $api_upstream;`), nginx asks again at request time, at most every 10 s. A rebuilt API container with a new IP is therefore found without restarting the frontend.
