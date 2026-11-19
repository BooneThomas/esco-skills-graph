"""Inspect the ESCO CSV files in data/ and write a data-quality report.

What it does, in order:
  1. Lists every CSV in data/ with its size, row count and column headers.
  2. For each of the 8 files the import needs: prints 5 sample rows, counts empty
     values per column, and checks for duplicate URIs (node files) or duplicate
     pairs (relation files).
  3. Prints value distributions of the categorical columns (conceptType, skillType,
     reuseLevel, relationType, status).
  4. Analyses the graph structure: referential integrity (do relation URIs exist in
     the node files?), coverage and connectivity of the skill-skill graph.
  5. Runs self-checks (FAIL = something the import cannot work with) and exits 1 if
     any check fails.

Usage (from the repository root):
    python scripts/inspect_esco.py

Output goes to the console and to data/inspection_report.txt (gitignored, because
it contains raw ESCO rows). Only the Python standard library is used.
"""

from __future__ import annotations

import csv
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Reuse the file list and paths from the verification script (same folder).
from download_esco import DATA_DIR, ESCO_VERSION, REQUIRED_FILES, csv_path, verify_files

REPORT_PATH = DATA_DIR / "inspection_report.txt"
SAMPLE_ROWS = 5
MAX_CELL_WIDTH = 60  # truncate long text (descriptions) in samples

# ESCO descriptions can be longer than the csv module's default field limit (128 KB).
csv.field_size_limit(10_000_000)

Row = dict[str, str]


class Report:
    """Collects output lines so they can go to the console and to a file at once."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.checks: list[tuple[bool, str]] = []

    def add(self, text: str = "") -> None:
        print(text)
        self.lines.append(text)

    def section(self, title: str) -> None:
        self.add()
        self.add("=" * 78)
        self.add(title)
        self.add("=" * 78)

    def check(self, passed: bool, description: str) -> None:
        """Record a self-check. A failed check makes the script exit with code 1."""
        self.checks.append((passed, description))
        self.add(f"  [{'PASS' if passed else 'FAIL'}] {description}")

    def save(self) -> None:
        REPORT_PATH.write_text("\n".join(self.lines) + "\n", encoding="utf-8")


def load_rows(path: Path) -> tuple[list[str], list[Row]]:
    """Read a CSV fully into memory (largest file is ~28 MB, so this is fine).

    csv.DictReader handles quoted fields that contain commas and newlines, which
    ESCO uses for altLabels and descriptions. Counting lines with `wc -l` would
    therefore give a wrong row count.
    """
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def shorten(value: str) -> str:
    value = value.replace("\n", " | ")
    return value if len(value) <= MAX_CELL_WIDTH else value[: MAX_CELL_WIDTH - 3] + "..."


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


def print_counter(report: Report, title: str, counter: Counter[str]) -> None:
    report.add(f"  {title}:")
    for value, count in counter.most_common():
        report.add(f"    {value or '<empty>'!s:<45} {count:>8}")


# --------------------------------------------------------------------------------------
# Step 1: overview of every CSV file
# --------------------------------------------------------------------------------------
def overview(report: Report) -> None:
    report.section("1. ALL CSV FILES IN data/")
    for path in sorted(DATA_DIR.glob("*.csv"), key=lambda p: p.name.lower()):
        header, rows = load_rows(path)
        size_mb = path.stat().st_size / 1_000_000
        report.add(f"{path.name}  ({size_mb:.2f} MB, {len(rows)} rows)")
        report.add(f"  columns: {', '.join(header)}")


# --------------------------------------------------------------------------------------
# Step 2 + 3: per-file quality checks for the 8 required files
# --------------------------------------------------------------------------------------
def inspect_file(report: Report, name: str, header: list[str], rows: list[Row]) -> None:
    report.section(f"2. FILE: {csv_path(name).name}  ({len(rows)} rows)")

    report.add(f"  Sample ({SAMPLE_ROWS} rows, key columns only):")
    key_columns = REQUIRED_FILES[name]
    for row in rows[:SAMPLE_ROWS]:
        report.add("    " + " ; ".join(f"{col}={shorten(row[col])}" for col in key_columns))

    report.add("  Empty values per column:")
    for col in header:
        empty = sum(1 for row in rows if not (row[col] or "").strip())
        report.add(f"    {col:<25} {empty:>8}  ({percent(empty, len(rows))})")

    # Node files should have one row per concept. ESCO v1.2.1 contains a few concepts
    # twice; we accept that only if the copies differ in nothing but modifiedDate,
    # because then the import can safely keep one row per URI (MERGE on uri).
    if "conceptUri" in header and not name.startswith("broader"):
        report.check(all(row["conceptUri"] for row in rows), f"{name}: no empty conceptUri")
        by_uri: dict[str, list[Row]] = defaultdict(list)
        for row in rows:
            by_uri[row["conceptUri"]].append(row)
        groups = [group for group in by_uri.values() if len(group) > 1]
        differing = {col for group in groups for col in header if len({r[col] for r in group}) > 1}
        report.add(
            f"  duplicate conceptUri: {len(groups)} URIs appear more than once "
            f"({len(rows)} rows, {len(by_uri)} distinct URIs); "
            f"columns that differ between copies: {sorted(differing) or 'none'}"
        )
        report.check(
            differing <= {"modifiedDate"},
            f"{name}: duplicate rows differ only in modifiedDate (safe to merge on URI)",
        )

    for col in ("conceptType", "skillType", "reuseLevel", "relationType", "status", "broaderType"):
        if col in header:
            print_counter(report, f"distribution of {col}", Counter(row[col] for row in rows))


def pair_duplicates(rows: list[Row], a: str, b: str) -> int:
    pairs = [(row[a], row[b]) for row in rows]
    return len(pairs) - len(set(pairs))


# --------------------------------------------------------------------------------------
# Step 4: graph structure
# --------------------------------------------------------------------------------------
def connected_components(nodes: set[str], edges: list[tuple[str, str]]) -> list[int]:
    """Sizes of the connected components when edges are treated as undirected.

    Union-find (disjoint set): every node starts in its own set; each edge merges
    two sets. Path halving in find() keeps the trees flat, so this is near-linear.
    """
    parent = {node: node for node in nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        root_a, root_b = find(a), find(b)
        if root_a != root_b:
            parent[root_a] = root_b

    sizes = Counter(find(node) for node in nodes)
    return sorted(sizes.values(), reverse=True)


def analyse_occupation_skill(
    report: Report, rows: list[Row], occupation_uris: set[str], skill_uris: set[str]
) -> None:
    report.section("3. OCCUPATION -> SKILL RELATIONS (occupationSkillRelations)")
    used_occupations = {row["occupationUri"] for row in rows}
    used_skills = {row["skillUri"] for row in rows}
    per_occupation = Counter(row["occupationUri"] for row in rows)
    counts = list(per_occupation.values())

    report.add(f"  rows: {len(rows)}")
    print_counter(report, "relationType", Counter(row["relationType"] for row in rows))
    report.add(
        f"  distinct occupations with >=1 skill: {len(used_occupations)} of {len(occupation_uris)}"
    )
    report.add(f"  distinct skills used by >=1 occupation: {len(used_skills)} of {len(skill_uris)}")
    report.add(
        f"  skills per occupation: min {min(counts)}, median {statistics.median(counts)}, "
        f"mean {statistics.mean(counts):.1f}, max {max(counts)}"
    )
    duplicates = pair_duplicates(rows, "occupationUri", "skillUri")
    report.check(duplicates == 0, f"no duplicate (occupation, skill) pairs ({duplicates} found)")
    unknown_occ = used_occupations - occupation_uris
    unknown_skill = used_skills - skill_uris
    report.check(
        not unknown_occ, f"every occupationUri exists in occupations ({len(unknown_occ)} unknown)"
    )
    report.check(
        not unknown_skill, f"every skillUri exists in skills ({len(unknown_skill)} unknown)"
    )


def analyse_skill_skill(report: Report, rows: list[Row], skill_uris: set[str]) -> None:
    """The key analysis for risk #5: is the skill-skill graph dense enough to traverse?"""
    report.section("4. SKILL -> SKILL RELATIONS (skillSkillRelations)")
    edges = [(row["originalSkillUri"], row["relatedSkillUri"]) for row in rows]
    edge_set = set(edges)
    sources = {a for a, _ in edges}
    targets = {b for _, b in edges}
    involved = sources | targets

    report.add(f"  rows: {len(rows)}")
    print_counter(report, "relationType", Counter(row["relationType"] for row in rows))
    print_counter(
        report,
        "originalSkillType -> relatedSkillType",
        Counter(f"{row['originalSkillType']} -> {row['relatedSkillType']}" for row in rows),
    )

    # If ESCO stored a symmetric relation, (A,B) would usually also appear as (B,A).
    reciprocal = sum(1 for a, b in edge_set if (b, a) in edge_set)
    self_loops = sum(1 for a, b in edges if a == b)
    report.add(f"  edges whose reverse (B->A) also exists: {reciprocal} of {len(edge_set)}")
    report.add(f"  self-loops (A->A): {self_loops}")
    report.add(f"  distinct source skills:  {len(sources)}")
    report.add(f"  distinct target skills:  {len(targets)}")
    report.add(
        f"  skills involved in >=1 skill-skill relation: {len(involved)} of {len(skill_uris)} "
        f"({percent(len(involved), len(skill_uris))})"
    )

    out_degree = Counter(a for a, _ in edges)
    in_degree = Counter(b for _, b in edges)
    for label, degree in (("out-degree (sources)", out_degree), ("in-degree (targets)", in_degree)):
        values = list(degree.values())
        report.add(
            f"  {label}: min {min(values)}, median {statistics.median(values)}, "
            f"mean {statistics.mean(values):.2f}, max {max(values)}"
        )

    # Connectivity: only skills that take part in a relation are counted as nodes here.
    sizes = connected_components(involved, edges)
    report.add(f"  connected components (undirected, among involved skills): {len(sizes)}")
    report.add(f"  largest component sizes: {sizes[:10]}")
    report.add(f"  components of size 2 (isolated pairs): {sum(1 for s in sizes if s == 2)}")

    duplicates = pair_duplicates(rows, "originalSkillUri", "relatedSkillUri")
    report.check(duplicates == 0, f"no duplicate (original, related) pairs ({duplicates} found)")
    unknown = involved - skill_uris
    report.check(not unknown, f"every skill URI exists in skills ({len(unknown)} unknown)")


def analyse_broader(report: Report, name: str, rows: list[Row], known_uris: set[str]) -> None:
    report.section(f"5. HIERARCHY: {name}")
    report.add(f"  rows: {len(rows)}")
    print_counter(
        report,
        "conceptType -> broaderType",
        Counter(f"{row['conceptType']} -> {row['broaderType']}" for row in rows),
    )
    children_per_concept = Counter(row["conceptUri"] for row in rows)
    multi_parent = sum(1 for count in children_per_concept.values() if count > 1)
    report.add(f"  concepts with more than one broader concept: {multi_parent}")
    referenced = {row["conceptUri"] for row in rows} | {row["broaderUri"] for row in rows}
    unknown = referenced - known_uris
    report.check(
        not unknown, f"{name}: every URI exists in the node files ({len(unknown)} unknown)"
    )


def analyse_isco(report: Report, occupations: list[Row], isco: list[Row]) -> None:
    report.section("6. ISCO GROUPS")
    print_counter(
        report, "ISCO code length (= hierarchy level)", Counter(str(len(r["code"])) for r in isco)
    )
    isco_codes = {row["code"] for row in isco}
    occ_codes = {row["iscoGroup"] for row in occupations}
    unknown = occ_codes - isco_codes
    report.check(
        not unknown, f"every occupation.iscoGroup exists in ISCOGroups ({len(unknown)} unknown)"
    )


def main() -> int:
    problems = verify_files()
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print("Run `python scripts/download_esco.py` for download instructions.")
        return 1

    report = Report()
    report.add(f"ESCO {ESCO_VERSION} inspection report (English CSV)")
    overview(report)

    data: dict[str, list[Row]] = {}
    for name in REQUIRED_FILES:
        header, rows = load_rows(csv_path(name))
        data[name] = rows
        inspect_file(report, name, header, rows)

    occupation_uris = {row["conceptUri"] for row in data["occupations"]}
    skill_uris = {row["conceptUri"] for row in data["skills"]}
    isco_uris = {row["conceptUri"] for row in data["ISCOGroups"]}
    skill_group_uris = {row["conceptUri"] for row in data["skillGroups"]}

    analyse_occupation_skill(report, data["occupationSkillRelations"], occupation_uris, skill_uris)
    analyse_skill_skill(report, data["skillSkillRelations"], skill_uris)
    analyse_broader(
        report,
        "broaderRelationsSkillPillar",
        data["broaderRelationsSkillPillar"],
        skill_uris | skill_group_uris,
    )
    analyse_broader(
        report,
        "broaderRelationsOccPillar",
        data["broaderRelationsOccPillar"],
        occupation_uris | isco_uris,
    )
    analyse_isco(report, data["occupations"], data["ISCOGroups"])

    report.section("SUMMARY OF SELF-CHECKS")
    failed = [description for passed, description in report.checks if not passed]
    report.add(f"  {len(report.checks) - len(failed)} passed, {len(failed)} failed")
    for description in failed:
        report.add(f"  FAILED: {description}")

    report.save()
    print(f"\nReport written to {REPORT_PATH}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
