"""Verify the Neo4j import against the CSV files. Exit code 1 if any check fails.

Checks (PASS/FAIL):
  - node counts per label equal the deduplicated CSV rows
  - relationship counts per (label)-[type]->(label) equal the distinct CSV pairs
  - constraints and full-text indexes exist
  - no duplicate relationships, no empty-string properties
  - relationType values are only 'essential' / 'optional'
  - RELATED_TO keeps ESCO's direction (spot check)
  - the co-occurrence Cypher query gives the same numbers as the Python analysis

Then prints the sanity queries from the plan (informational, not asserted).

Usage (from the repository root, after `python scripts/import_neo4j.py`):
    python scripts/verify_import.py
"""

from __future__ import annotations

import sys
import time

from import_neo4j import connect, load_nodes, load_relationships, read_csv
from neo4j import Driver

COOCCURRENCE_QUERY = """
MATCH (s:Skill {uri: $uri})<-[:REQUIRES_SKILL]-(:Occupation)-[:REQUIRES_SKILL]->(other:Skill)
WHERE other <> s
WITH s, other, count(*) AS shared
WHERE shared >= $minShared
WITH other, shared,
     toFloat(shared) / (COUNT { (s)<-[:REQUIRES_SKILL]-() }
                        + COUNT { (other)<-[:REQUIRES_SKILL]-() } - shared) AS jaccard
WHERE jaccard >= $minJaccard
RETURN other.preferredLabel AS label, shared, jaccard
ORDER BY jaccard DESC, shared DESC, label
LIMIT $limit
"""

results: list[tuple[bool, str]] = []


def check(passed: bool, description: str) -> None:
    results.append((passed, description))
    print(f"  [{'PASS' if passed else 'FAIL'}] {description}")


def scalar(driver: Driver, query: str, **params: object) -> object:
    with driver.session() as session:
        return session.run(query, **params).single(strict=True)[0]


def verify_counts(driver: Driver) -> None:
    print("Counts")
    for label, rows in load_nodes().items():
        actual = scalar(driver, f"MATCH (n:{label}) RETURN count(n)")
        check(actual == len(rows), f"{label}: {actual} nodes (expected {len(rows)})")

    for from_label, rel_type, to_label, rows, _ in load_relationships():
        expected = len({(r["from"], r["to"]) for r in rows})
        actual = scalar(
            driver, f"MATCH (:{from_label})-[r:{rel_type}]->(:{to_label}) RETURN count(r)"
        )
        check(
            actual == expected,
            f"({from_label})-[:{rel_type}]->({to_label}): {actual} (expected {expected})",
        )


def verify_schema(driver: Driver) -> None:
    print("Schema")
    with driver.session() as session:
        constraints = {r["name"] for r in session.run("SHOW CONSTRAINTS YIELD name")}
        indexes = {r["name"] for r in session.run("SHOW FULLTEXT INDEXES YIELD name")}
    for name in ("occupation_uri", "skill_uri", "isco_group_uri", "skill_group_uri"):
        check(name in constraints, f"constraint {name} exists")
    for name in ("skill_label_fulltext", "occupation_label_fulltext"):
        check(name in indexes, f"full-text index {name} exists")


def verify_quality(driver: Driver) -> None:
    print("Data quality")
    duplicates = scalar(
        driver,
        "MATCH (a)-[r]->(b) WITH a, b, type(r) AS t, count(*) AS c WHERE c > 1 RETURN count(*)",
    )
    check(duplicates == 0, f"no duplicate relationships ({duplicates} found)")
    empty = scalar(driver, "MATCH (n) WHERE any(k IN keys(n) WHERE n[k] = '') RETURN count(n)")
    check(empty == 0, f"no empty-string properties ({empty} nodes)")
    for rel_type in ("REQUIRES_SKILL", "RELATED_TO"):
        values = scalar(
            driver, f"MATCH ()-[r:{rel_type}]->() RETURN collect(DISTINCT r.relationType)"
        )
        check(
            sorted(values) == ["essential", "optional"],  # type: ignore[arg-type]
            f"{rel_type}.relationType values: {sorted(values)}",  # type: ignore[arg-type]
        )

    # Direction: take a CSV edge whose reverse is not in the CSV.
    pairs = {(r["originalSkillUri"], r["relatedSkillUri"]) for r in read_csv("skillSkillRelations")}
    a, b = next((a, b) for a, b in sorted(pairs) if (b, a) not in pairs)
    query = "MATCH (:Skill {uri: $a})-[r:RELATED_TO]->(:Skill {uri: $b}) RETURN count(r)"
    forward = scalar(driver, query, a=a, b=b)
    backward = scalar(driver, query, a=b, b=a)
    check(forward == 1 and backward == 0, "RELATED_TO keeps ESCO's direction (spot check)")


def verify_cooccurrence(driver: Driver) -> None:
    """Cross-check: Cypher must reproduce the Python analysis (ADR-004)."""
    print("Co-occurrence query (computed at query time)")
    uri = scalar(
        driver, "MATCH (s:Skill {preferredLabel: 'Python (computer programming)'}) RETURN s.uri"
    )
    t0 = time.perf_counter()
    with driver.session() as session:
        rows = session.run(COOCCURRENCE_QUERY, uri=uri, minShared=2, minJaccard=0.2, limit=5).data()
    elapsed_ms = (time.perf_counter() - t0) * 1000
    for row in rows:
        print(f"    shared {row['shared']:>3}  jaccard {row['jaccard']:.3f}  {row['label']}")
    print(f"    (first run, uncached: {elapsed_ms:.0f} ms)")
    top = rows[0] if rows else {}
    check(
        top.get("label") == "C++" and top.get("shared") == 46 and round(top["jaccard"], 3) == 0.920,
        "Cypher top result for 'Python (computer programming)' matches analysis (C++, 46, 0.920)",
    )


def sanity_queries(driver: Driver) -> None:
    print("\nSanity queries (informational)")
    with driver.session() as session:
        print("  Skills of an occupation matching 'software developer' (first 5):")
        for r in session.run(
            "MATCH (o:Occupation)-[r:REQUIRES_SKILL]->(s:Skill) "
            "WHERE o.preferredLabel =~ '(?i).*software developer.*' "
            "RETURN o.preferredLabel AS occ, r.relationType AS type, s.preferredLabel AS skill "
            "ORDER BY occ, type, skill LIMIT 5"
        ):
            print(f"    {r['occ']} | {r['type']} | {r['skill']}")

        print("  ESCO-related skills of 'Python (computer programming)' (any direction):")
        related = session.run(
            "MATCH (:Skill {preferredLabel: 'Python (computer programming)'})-[:RELATED_TO]-(r:Skill) "
            "RETURN r.preferredLabel AS label ORDER BY label LIMIT 10"
        ).value()
        print(f"    {related or 'none'}")

        orphans = session.run("MATCH (s:Skill) WHERE NOT (s)--() RETURN count(s)").single()[0]
        print(f"  Skills without any relationship: {orphans}")
        esco = session.run("MATCH (s:Skill) WHERE (s)-[:RELATED_TO]-() RETURN count(s)").single()[0]
        print(f"  Skills with >= 1 RELATED_TO relationship: {esco}")
        no_occ = session.run(
            "MATCH (s:Skill) WHERE NOT (s)<-[:REQUIRES_SKILL]-() RETURN count(s)"
        ).single()[0]
        print(f"  Skills not required by any occupation: {no_occ}")


def main() -> int:
    with connect() as driver:
        verify_counts(driver)
        verify_schema(driver)
        verify_quality(driver)
        verify_cooccurrence(driver)
        sanity_queries(driver)
    failed = [d for ok, d in results if not ok]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
