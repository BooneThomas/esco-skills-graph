# ADR-010: Test Strategy — Four Layers, Real Neo4j for a Small Fixture Graph

## Status
Accepted (Phase 7)

## Context
The backend must be tested at several levels:
- the logic: set operations, ranking, merging;
- the HTTP layer: validation, status codes, error format;
- the Cypher: does it return the right rows on a real database?

The full ESCO data is not in git (the CSVs are gitignored), so CI cannot use it. The plan
suggested Testcontainers or a Docker Compose test profile.

## Options Considered
1. **Only mocks** (fake driver everywhere).
   - Pros: fast, no infrastructure.
   - Cons: the Cypher itself is never executed. A typo in a query passes every test.
2. **Testcontainers** (Python library that starts a Neo4j container from the tests).
   - Pros: self-contained.
   - Cons: a new dependency (agent rule 4), and it needs Docker inside the test process.
     CI already offers service containers.
3. **Tests against the developer's ESCO database only.**
   - Pros: real data, real numbers.
   - Cons: impossible in CI, and the expected values come from earlier measurements
     rather than from first principles.
4. **Layered approach** (chosen): mocks where they are enough, plus a real Neo4j with a
   tiny hand-made graph for end-to-end tests, plus the real ESCO data locally.

## Decision
| Layer | Folder | Database | Runs in CI | Checks |
|---|---|---|---|---|
| Unit | `tests/test_*_service.py` | `FakeDriver` (`tests/fakes.py`) | yes | pure logic: partition, ranking, merge, query parameters, which queries are sent |
| API | `tests/test_routers/` | services replaced with `monkeypatch` | yes | routing, validation (422), error format, status codes, camelCase JSON, logging |
| Fixture graph (end-to-end) | `tests/graph_fixture/` | real Neo4j with 7 skills and 4 occupations, loaded by the tests | yes (service container) | HTTP → router → service → real Cypher → JSON; every expected value computed by hand |
| ESCO data | `tests/integration/` | real Neo4j with the full import | no, local only (skipped otherwise) | the queries on the real data, e.g. C++ with Jaccard 0.920 |

- **Test database:**
  - locally: Docker Compose service `neo4j-test`, profile `test`, port 7688 (not started by a plain `docker compose up`);
  - in CI: a GitHub Actions service container.
  - Both use the pinned image `neo4j:5.26.33-community`.
- **Safety:** the fixture empties the test database before loading. It refuses (it skips) when the database holds more than 100 skills, so it can never wipe the ESCO data (verified against the dev database).
- **Skipping instead of failing:** a missing database makes those tests skip with a reason (`-rs` in CI shows it). The unit and API tests always run.
- **Coverage:** CI fails below 80% (`--cov-fail-under=80`). Measured coverage: 97% locally with both databases, 96% without any database.

## Consequences
- **Positive:**
  - The Cypher is executed in CI, not only mocked.
  - Expected values can be explained on a whiteboard, e.g. Jaccard(A, G) = 3 / (3 + 4 − 3) = 0.75.
  - No new library.
- **Negative:**
  - The fixture graph cannot show performance or data-quality problems; that is what the local ESCO tests and the benchmark are for.
  - CI takes longer because Neo4j has to start (about 30 s).
- **Risk:** the fixture graph could drift away from the real model. Mitigation: it uses the same labels, properties, relationship types and directions as the import, and the same full-text index names.

## When I Would Choose Differently
- With several databases or services to orchestrate per test, I would use Testcontainers, so every test module gets an isolated, freshly started instance.
- With large anonymised production data, I would add a nightly job that runs the ESCO-scale tests.
