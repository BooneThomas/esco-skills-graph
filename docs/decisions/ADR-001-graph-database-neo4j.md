# ADR-001: Graph Database — Neo4j

## Status
Accepted

## Context
The core of this project is graph traversal: finding related skills through multi-hop paths, and computing shortest paths between skills. The dataset (ESCO) is naturally a graph: nodes (skills, occupations) connected by typed relationships (requires, related-to, broader-than). We need to choose a database that stores and queries this structure efficiently.

## Options Considered

1. **Neo4j (Community Edition)** — purpose-built graph database, Cypher query language, official Python driver, Docker image available, most widely adopted graph DB.
   - Pros: native graph storage, variable-length path queries are first-class (`[:REL*1..N]`), excellent documentation, the Python driver is mature, familiar to the ESCO/skills domain (TechWolf uses it).
   - Cons: memory-hungry (needs 1–2 GB for this dataset), Community Edition lacks role-based access control and clustering, Cypher has a learning curve.

2. **PostgreSQL with recursive CTEs** — relational database that can simulate graph traversal via `WITH RECURSIVE`.
   - Pros: standard SQL, familiar, great performance for flat queries.
   - Cons: recursive CTEs are verbose, slow at depth 3+, not designed for multi-hop traversal. This is the benchmark *baseline*, not the primary store.

3. **ArangoDB** — multi-model database (document + graph + key-value).
   - Pros: flexible, one database for multiple use cases.
   - Cons: adds complexity we don't need. The multi-model approach is harder to explain and defend. Smaller community than Neo4j.

4. **Memgraph** — in-memory graph database, Cypher-compatible.
   - Pros: fast, Cypher syntax identical to Neo4j, good for streaming.
   - Cons: much smaller community, fewer learning resources, the Docker image is less battle-tested. Data is in-memory by default (persistence needs configuration).

## Decision
We chose **Neo4j (Community Edition, v5.x)** because:
- The project's primary use case (multi-hop traversal) is exactly what graph databases are built for.
- Cypher makes variable-length path queries readable and concise.
- The official Python driver is well-maintained and simple to use.
- Neo4j is the most likely tool a skills intelligence company (like TechWolf) would use, making it directly relevant to the internship target.

## Consequences
- **Positive:** Multi-hop queries are concise and efficient. The data model maps directly to the domain. No ORM or complex query builder needed.
- **Negative:** Neo4j Community needs ~1–2 GB RAM. It is not suitable for production without Enterprise or Aura. The Cypher learning curve is real.
- **Risks:** If the student's machine has less than 4 GB available RAM, Neo4j may be slow or crash.

## When I Would Choose Differently
If the project needed to handle tens of millions of nodes with real-time updates and horizontal scaling, I would evaluate **Neo4j AuraDB** (managed) or **Amazon Neptune**. If the graph queries stayed simple (depth 1–2 only) and the team was SQL-expert, **PostgreSQL with recursive CTEs** might be sufficient.

## Update after the benchmark (Phases 6–7)
This ADR was written in Phase 0, before any measurement. Two statements above do not hold up:
- **"Recursive CTEs are ... slow at depth 3+":** not confirmed on ESCO. PostgreSQL was faster at every RELATED_TO depth from 1 to 4 (1.5–2× in Phase 6, 1.0–1.3× after ADR-011), because the ESCO skill-skill graph is sparse. Neo4j was faster only for co-occurrence on large skills (1.24× in Phase 6, 1.48× in the Phase 7 A/B run). See ADR-009 and `docs/BENCHMARK.md`.
- **"TechWolf uses it":** this was an assumption, not verified anywhere in this project. Do not present it as a fact.

The decision itself stands, but its justification is now the measured one: Cypher expresses the multi-hop and co-occurrence queries much more simply (6–11 lines vs 24–29 lines of SQL, without the planner trap of ADR-009), and the co-occurrence workload is where Neo4j wins. It is not "graph databases are always faster".
