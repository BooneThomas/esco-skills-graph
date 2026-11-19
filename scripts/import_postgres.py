"""Import the same ESCO data into PostgreSQL (benchmark baseline only). Idempotent.

Same data as Neo4j: the rows come from the SAME loader functions as
scripts/import_neo4j.py (deduplicated URIs, empty strings -> NULL), so both databases
contain exactly the same skills, occupations and relations.

Only the tables the benchmark needs (PROJECT_PLAN section 7):
  skills, occupations, occupation_skill_relations, skill_skill_relations

Steps:
  1. DROP + CREATE the tables (so a re-run gives the same result).
  2. COPY the rows in (PostgreSQL's bulk loader; much faster than INSERTs).
  3. Create the indexes (after loading, which is faster than maintaining them per row).
  4. VACUUM ANALYZE: planner statistics + visibility map (needed for index-only scans).
  5. Compare the counts with the CSV rows AND with Neo4j; exit 1 on any mismatch.

Usage (from the repository root, `docker compose up -d postgres neo4j`):
    python scripts/import_postgres.py

Connection: POSTGRES_HOST_LOCAL (default localhost), POSTGRES_PORT, POSTGRES_USER,
POSTGRES_PASSWORD, POSTGRES_DB (defaults from .env.example).
"""

from __future__ import annotations

import csv
import io
import os
import sys
import time
from typing import Any

import psycopg2
from import_neo4j import connect as connect_neo4j
from import_neo4j import load_nodes, load_relationships

SCHEMA = """
DROP TABLE IF EXISTS skill_skill_relations, occupation_skill_relations, skills, occupations;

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
    occupation_uri TEXT NOT NULL REFERENCES occupations(uri),
    skill_uri TEXT NOT NULL REFERENCES skills(uri),
    relation_type TEXT NOT NULL,              -- 'essential' or 'optional'
    PRIMARY KEY (occupation_uri, skill_uri)   -- also the index for occupation -> skills
);

-- Directed, exactly as in ESCO and Neo4j (ADR-005).
CREATE TABLE skill_skill_relations (
    source_skill_uri TEXT NOT NULL REFERENCES skills(uri),
    target_skill_uri TEXT NOT NULL REFERENCES skills(uri),
    relation_type TEXT NOT NULL,
    PRIMARY KEY (source_skill_uri, target_skill_uri)   -- also the index for source -> target
);
"""

# Indexes for a fair comparison (ADR-009). Each lookup direction a query needs has an
# index whose leading column is the lookup column. The second column makes the index
# "covering", so PostgreSQL can answer from the index alone (index-only scan), just as
# Neo4j follows relationships without reading extra data.
INDEXES = """
CREATE INDEX idx_osr_skill_occupation ON occupation_skill_relations (skill_uri, occupation_uri);
CREATE INDEX idx_ssr_target_source ON skill_skill_relations (target_skill_uri, source_skill_uri);
"""

TABLES = {
    "skills": ["uri", "preferred_label", "skill_type", "reuse_level", "description"],
    "occupations": ["uri", "preferred_label", "isco_group", "description"],
    "occupation_skill_relations": ["occupation_uri", "skill_uri", "relation_type"],
    "skill_skill_relations": ["source_skill_uri", "target_skill_uri", "relation_type"],
}


def connect_postgres() -> Any:
    return psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST_LOCAL", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        user=os.environ.get("POSTGRES_USER", "benchmark"),
        password=os.environ.get("POSTGRES_PASSWORD", "benchmark"),
        dbname=os.environ.get("POSTGRES_DB", "esco_benchmark"),
    )


def table_rows() -> dict[str, list[tuple]]:
    """Rows per table, built from the Neo4j import's loaders (same cleaning)."""
    nodes = load_nodes()
    rels = {
        rel_type: rows
        for _, rel_type, _, rows, _ in load_relationships()
        if rel_type in ("REQUIRES_SKILL", "RELATED_TO")
    }
    return {
        "skills": [
            (n["uri"], n["preferredLabel"], n["skillType"], n["reuseLevel"], n["description"])
            for n in nodes["Skill"]
        ],
        "occupations": [
            (n["uri"], n["preferredLabel"], n["iscoGroup"], n["description"])
            for n in nodes["Occupation"]
        ],
        "occupation_skill_relations": [
            (r["from"], r["to"], r["relationType"]) for r in rels["REQUIRES_SKILL"]
        ],
        "skill_skill_relations": [
            (r["from"], r["to"], r["relationType"]) for r in rels["RELATED_TO"]
        ],
    }


def copy_rows(cursor: Any, table: str, rows: list[tuple]) -> None:
    """Bulk-load rows with COPY ... FROM STDIN (CSV). None becomes an empty unquoted
    field, which COPY's CSV format reads as NULL."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerows(rows)
    buffer.seek(0)
    columns = ", ".join(TABLES[table])
    cursor.copy_expert(f"COPY {table} ({columns}) FROM STDIN WITH (FORMAT csv)", buffer)


def neo4j_counts() -> dict[str, int]:
    queries = {
        "skills": "MATCH (n:Skill) RETURN count(n)",
        "occupations": "MATCH (n:Occupation) RETURN count(n)",
        "occupation_skill_relations": "MATCH ()-[r:REQUIRES_SKILL]->() RETURN count(r)",
        "skill_skill_relations": "MATCH ()-[r:RELATED_TO]->() RETURN count(r)",
    }
    with connect_neo4j() as driver:
        return {t: driver.execute_query(q).records[0][0] for t, q in queries.items()}


def main() -> int:
    started = time.perf_counter()
    rows = table_rows()
    conn = connect_postgres()
    try:
        with conn, conn.cursor() as cursor:  # one transaction: all or nothing
            cursor.execute(SCHEMA)
            for table, table_data in rows.items():  # parents before children (FKs)
                t0 = time.perf_counter()
                copy_rows(cursor, table, table_data)
                print(f"  {table:<28} {len(table_data):>7} rows  {time.perf_counter() - t0:5.1f} s")
            cursor.execute(INDEXES)
        conn.autocommit = True  # VACUUM cannot run inside a transaction
        with conn.cursor() as cursor:
            cursor.execute("VACUUM ANALYZE")
            counts = {}
            for table in TABLES:
                cursor.execute(f"SELECT count(*) FROM {table}")
                counts[table] = cursor.fetchone()[0]
    finally:
        conn.close()

    graph = neo4j_counts()
    print("\nCounts (PostgreSQL / CSV rows / Neo4j):")
    ok = True
    for table in TABLES:
        match = counts[table] == len(rows[table]) == graph[table]
        ok &= match
        status = "OK  " if match else "FAIL"
        print(
            f"  [{status}] {table:<28} {counts[table]:>7} / {len(rows[table]):>7} / {graph[table]:>7}"
        )
    print(f"\nImport finished in {time.perf_counter() - started:.1f} s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
