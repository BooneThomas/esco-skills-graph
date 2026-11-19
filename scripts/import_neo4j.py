"""Import the ESCO CSV files from data/ into Neo4j. Idempotent: safe to run again.

Steps:
  1. Create uniqueness constraints and full-text indexes (IF NOT EXISTS).
  2. Import nodes: Occupation, Skill, ISCOGroup, SkillGroup (MERGE on uri).
  3. Import relationships: REQUIRES_SKILL, RELATED_TO, BROADER_THAN, PART_OF (MERGE).
  4. Print node and relationship counts.

Design (see ADR-006):
  - Python driver + UNWIND batches instead of LOAD CSV: the CSVs live on the host,
    not in the Neo4j container, and Python lets us clean the data (deduplicate rows,
    turn empty strings into nulls) with the same CSV reader used in Phase 1.
  - MERGE instead of CREATE: running the script twice gives the same graph.
  - Fail loudly: any error stops the import with exit code 1. Because the import is
    idempotent, you simply fix the cause and run it again.
  - Co-occurrence is NOT stored; it is computed at query time (ADR-004).

Usage (from the repository root, Neo4j running via `docker compose up -d neo4j`):
    python scripts/import_neo4j.py

Connection settings come from environment variables, with the defaults of .env.example:
    NEO4J_URI_LOCAL (default bolt://localhost:7687), NEO4J_AUTH (default neo4j/skillsgraph)
"""

from __future__ import annotations

import csv
import os
import sys
import time
from collections.abc import Iterable
from typing import Any

from download_esco import csv_path, verify_files
from neo4j import Driver, GraphDatabase

csv.field_size_limit(10_000_000)

BATCH_SIZE = 1000

Row = dict[str, Any]

# ESCO conceptType values -> our Neo4j labels. Labels cannot be query parameters in
# Cypher, so they are inserted into the query text. Only values from this whitelist
# are ever inserted, which keeps that safe.
LABELS = {
    "Occupation": "Occupation",
    "ISCOGroup": "ISCOGroup",
    "KnowledgeSkillCompetence": "Skill",
    "SkillGroup": "SkillGroup",
}

SCHEMA = [
    "CREATE CONSTRAINT occupation_uri IF NOT EXISTS FOR (o:Occupation) REQUIRE o.uri IS UNIQUE",
    "CREATE CONSTRAINT skill_uri IF NOT EXISTS FOR (s:Skill) REQUIRE s.uri IS UNIQUE",
    "CREATE CONSTRAINT isco_group_uri IF NOT EXISTS FOR (g:ISCOGroup) REQUIRE g.uri IS UNIQUE",
    "CREATE CONSTRAINT skill_group_uri IF NOT EXISTS FOR (g:SkillGroup) REQUIRE g.uri IS UNIQUE",
    "CREATE FULLTEXT INDEX skill_label_fulltext IF NOT EXISTS "
    "FOR (s:Skill) ON EACH [s.preferredLabel]",
    "CREATE FULLTEXT INDEX occupation_label_fulltext IF NOT EXISTS "
    "FOR (o:Occupation) ON EACH [o.preferredLabel]",
]


# --------------------------------------------------------------------------------------
# Reading and cleaning the CSV files
# --------------------------------------------------------------------------------------
def read_csv(name: str) -> list[dict[str, str]]:
    with csv_path(name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def clean(value: str) -> str | None:
    """Empty strings become None, so Neo4j stores no property instead of ''."""
    value = value.strip()
    return value or None


def dedupe_by_uri(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Keep one row per conceptUri: the one with the latest modifiedDate.

    Phase 1 found 4 occupations and 21 skills listed twice, differing only in
    modifiedDate. ISO dates compare correctly as strings.
    """
    latest: dict[str, dict[str, str]] = {}
    for row in rows:
        uri = row["conceptUri"]
        current = latest.get(uri)
        if current is None or row.get("modifiedDate", "") > current.get("modifiedDate", ""):
            latest[uri] = row
    return list(latest.values())


def node_rows(name: str, columns: dict[str, str]) -> list[Row]:
    """Map CSV columns to node properties. `columns` = {property: csv column}."""
    return [
        {prop: clean(row[col]) for prop, col in columns.items()}
        for row in dedupe_by_uri(read_csv(name))
    ]


def load_nodes() -> dict[str, list[Row]]:
    """All node rows per label, cleaned and deduplicated."""
    return {
        "Occupation": node_rows(
            "occupations",
            {
                "uri": "conceptUri",
                "preferredLabel": "preferredLabel",
                "description": "description",
                "iscoGroup": "iscoGroup",
                "code": "code",
            },
        ),
        "Skill": node_rows(
            "skills",
            {
                "uri": "conceptUri",
                "preferredLabel": "preferredLabel",
                "description": "description",
                "skillType": "skillType",
                "reuseLevel": "reuseLevel",
            },
        ),
        "ISCOGroup": node_rows(
            "ISCOGroups",
            {
                "uri": "conceptUri",
                "code": "code",
                "preferredLabel": "preferredLabel",
                "description": "description",
            },
        ),
        "SkillGroup": node_rows(
            "skillGroups",
            {
                "uri": "conceptUri",
                "code": "code",
                "preferredLabel": "preferredLabel",
                "description": "description",
            },
        ),
    }


def load_relationships() -> list[tuple[str, str, str, list[Row], bool]]:
    """All relationship groups as (from_label, rel_type, to_label, rows, has_relation_type).

    Each row has 'from' and 'to' URIs (and 'relationType' where relevant).
    """
    groups: list[tuple[str, str, str, list[Row], bool]] = []

    # Occupation -[:REQUIRES_SKILL {relationType}]-> Skill
    requires = [
        {"from": r["occupationUri"], "to": r["skillUri"], "relationType": r["relationType"]}
        for r in read_csv("occupationSkillRelations")
    ]
    groups.append(("Occupation", "REQUIRES_SKILL", "Skill", requires, True))

    # Skill -[:RELATED_TO {relationType}]-> Skill, in ESCO's direction (ADR-005)
    related = [
        {
            "from": r["originalSkillUri"],
            "to": r["relatedSkillUri"],
            "relationType": r["relationType"],
        }
        for r in read_csv("skillSkillRelations")
    ]
    groups.append(("Skill", "RELATED_TO", "Skill", related, True))

    # BROADER_THAN points broad -> narrow, so the CSV's broaderUri is the start node.
    groups.extend(hierarchy_groups("broaderRelationsSkillPillar", "BROADER_THAN", broad_first=True))
    # PART_OF points narrow -> broad: the CSV's conceptUri is the start node.
    groups.extend(hierarchy_groups("broaderRelationsOccPillar", "PART_OF", broad_first=False))
    return groups


def hierarchy_groups(
    name: str, rel_type: str, broad_first: bool
) -> list[tuple[str, str, str, list[Row], bool]]:
    """Split a hierarchy file per (label, label) combination, because labels go in the query."""
    by_labels: dict[tuple[str, str], list[Row]] = {}
    for r in read_csv(name):
        narrow = (LABELS[r["conceptType"]], r["conceptUri"])
        broad = (LABELS[r["broaderType"]], r["broaderUri"])
        start, end = (broad, narrow) if broad_first else (narrow, broad)
        by_labels.setdefault((start[0], end[0]), []).append({"from": start[1], "to": end[1]})
    return [(a, rel_type, b, rows, False) for (a, b), rows in sorted(by_labels.items())]


# --------------------------------------------------------------------------------------
# Writing to Neo4j
# --------------------------------------------------------------------------------------
def batches(rows: list[Row], size: int = BATCH_SIZE) -> Iterable[list[Row]]:
    for start in range(0, len(rows), size):
        yield rows[start : start + size]


def write_batches(driver: Driver, query: str, rows: list[Row]) -> None:
    """Send rows in batches. Each batch is one transaction (retried on transient errors)."""
    with driver.session() as session:
        for batch in batches(rows):
            session.execute_write(lambda tx, b=batch: tx.run(query, rows=b).consume())


def import_nodes(driver: Driver, label: str, rows: list[Row]) -> None:
    # MERGE finds the node by uri (using the constraint's index) or creates it.
    # SET += overwrites the other properties, so a re-run refreshes them.
    query = f"""
    UNWIND $rows AS row
    MERGE (n:{label} {{uri: row.uri}})
    SET n += row
    """
    write_batches(driver, query, rows)


def import_relationships(
    driver: Driver, from_label: str, rel_type: str, to_label: str, rows: list[Row], typed: bool
) -> None:
    # MATCH both ends first, then MERGE the relationship WITHOUT the property, so a
    # pair always has exactly one relationship even if its relationType changed.
    set_clause = "SET r.relationType = row.relationType" if typed else ""
    query = f"""
    UNWIND $rows AS row
    MATCH (a:{from_label} {{uri: row.from}})
    MATCH (b:{to_label} {{uri: row.to}})
    MERGE (a)-[r:{rel_type}]->(b)
    {set_clause}
    """
    write_batches(driver, query, rows)


def print_counts(driver: Driver) -> None:
    with driver.session() as session:
        print("\nNode counts:")
        for record in session.run(
            "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count ORDER BY label"
        ):
            print(f"  {record['label']:<15} {record['count']:>8}")
        print("Relationship counts:")
        for record in session.run(
            "MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS count ORDER BY type"
        ):
            print(f"  {record['type']:<15} {record['count']:>8}")


def connect() -> Driver:
    uri = os.environ.get("NEO4J_URI_LOCAL", "bolt://localhost:7687")
    user, password = os.environ.get("NEO4J_AUTH", "neo4j/skillsgraph").split("/", 1)
    driver = GraphDatabase.driver(uri, auth=(user, password))
    driver.verify_connectivity()  # fail fast with a clear error if Neo4j is not running
    return driver


def main() -> int:
    problems = verify_files()
    if problems:
        print("\n".join(f"FAIL {p}" for p in problems))
        return 1

    started = time.perf_counter()
    with connect() as driver:
        print("1. Constraints and indexes")
        with driver.session() as session:
            for statement in SCHEMA:
                session.run(statement).consume()

        print("2. Nodes")
        for label, rows in load_nodes().items():
            t0 = time.perf_counter()
            import_nodes(driver, label, rows)
            print(f"  {label:<12} {len(rows):>7} rows  {time.perf_counter() - t0:6.1f} s")

        print("3. Relationships")
        for from_label, rel_type, to_label, rows, typed in load_relationships():
            t0 = time.perf_counter()
            import_relationships(driver, from_label, rel_type, to_label, rows, typed)
            name = f"({from_label})-[:{rel_type}]->({to_label})"
            print(f"  {name:<45} {len(rows):>7} rows  {time.perf_counter() - t0:6.1f} s")

        print_counts(driver)
    print(f"\nImport finished in {time.perf_counter() - started:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
