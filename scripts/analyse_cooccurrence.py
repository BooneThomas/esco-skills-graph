"""Analyse skill co-occurrence in ESCO to choose the thresholds for "related skills".

Two skills co-occur when the same occupation requires both. This script computes, from
occupationSkillRelations_en.csv, the distributions needed to choose thresholds
(see ADR-004). Nothing is written to the database: in the API, co-occurrence is
computed at query time in Cypher. This script only provides the evidence.

Definitions (O(x) = set of occupations that require skill x, essential or optional):
    shared(a, b)  = |O(a) ∩ O(b)|
    jaccard(a, b) = |O(a) ∩ O(b)| / |O(a) ∪ O(b)|
                  = shared / (|O(a)| + |O(b)| - shared)

Usage (from the repository root):
    python scripts/analyse_cooccurrence.py

Output goes to the console and to data/cooccurrence_report.txt (gitignored).
Only the Python standard library is used.
"""

from __future__ import annotations

import csv
import statistics
import sys
from bisect import bisect_left
from collections import Counter, defaultdict

from download_esco import DATA_DIR, csv_path

REPORT_PATH = DATA_DIR / "cooccurrence_report.txt"

# Candidate thresholds evaluated in the grid (minimum shared occupations x minimum Jaccard).
MIN_SHARED_OPTIONS = (1, 2, 3, 5)
MIN_JACCARD_OPTIONS = (0.0, 0.05, 0.1, 0.15, 0.2, 0.3)

# Skills used to sanity-check the ranking by eye.
SAMPLE_LABELS = ("Python (computer programming)", "SQL", "manage musical staff")

lines: list[str] = []


def out(text: str = "") -> None:
    print(text)
    lines.append(text)


def load() -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, str]]:
    """Return occupation -> skills, skill -> occupations, and skill URI -> label."""
    occ_skills: dict[str, set[str]] = defaultdict(set)
    skill_occs: dict[str, set[str]] = defaultdict(set)
    labels: dict[str, str] = {}
    path = csv_path("occupationSkillRelations")
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            occ_skills[row["occupationUri"]].add(row["skillUri"])
            skill_occs[row["skillUri"]].add(row["occupationUri"])
            labels[row["skillUri"]] = row["skillLabel"]
    return occ_skills, skill_occs, labels


def neighbours(
    skill: str, occ_skills: dict[str, set[str]], skill_occs: dict[str, set[str]]
) -> list[tuple[str, int, float]]:
    """All skills that share >= 1 occupation with `skill`: (uri, shared, jaccard).

    This is exactly what the Cypher query does at request time:
    (s)<-[:REQUIRES_SKILL]-(o:Occupation)-[:REQUIRES_SKILL]->(other)
    """
    shared = Counter(other for occ in skill_occs[skill] for other in occ_skills[occ])
    del shared[skill]
    degree = len(skill_occs[skill])
    return [
        (other, count, count / (degree + len(skill_occs[other]) - count))
        for other, count in shared.items()
    ]


def percentiles(values: list[int] | list[float]) -> str:
    q = statistics.quantiles(values, n=100, method="inclusive")
    return (
        f"min {min(values)}, p25 {q[24]:.3g}, median {statistics.median(values):.3g}, "
        f"p75 {q[74]:.3g}, p90 {q[89]:.3g}, p99 {q[98]:.3g}, max {max(values)}"
    )


def main() -> int:
    occ_skills, skill_occs, labels = load()
    total_skills = 13_939  # distinct skills in skills_en.csv (Phase 1 inspection)
    out("ESCO skill co-occurrence analysis (source: occupationSkillRelations_en.csv)")
    out(f"occupations: {len(occ_skills)}, skills with >= 1 occupation: {len(skill_occs)}")

    # 1. How generic are skills? (number of occupations per skill)
    degrees = [len(occs) for occs in skill_occs.values()]
    out("\n1. OCCUPATIONS PER SKILL")
    out(f"  {percentiles(degrees)}")
    out("  most generic skills (top 10):")
    for uri, occs in sorted(skill_occs.items(), key=lambda kv: -len(kv[1]))[:10]:
        out(f"    {len(occs):>5}  {labels[uri]}")

    # 2. Pair statistics + threshold grid. One pass over all skills.
    shared_hist: Counter[str] = Counter()
    jaccard_hist: Counter[str] = Counter()
    # grid[(k, t)] = list of neighbour counts per skill (only skills with >= 1 neighbour)
    grid: dict[tuple[int, float], list[int]] = defaultdict(list)
    shared_buckets = ((1, "1"), (2, "2"), (3, "3"), (5, "4-5"), (10, "6-10"), (10**9, ">10"))
    for skill in skill_occs:
        result = neighbours(skill, occ_skills, skill_occs)
        for other, count, jac in result:
            if other > skill:  # count each unordered pair once
                shared_hist[next(name for limit, name in shared_buckets if count <= limit)] += 1
                jaccard_hist[
                    f"{min(int(jac * 10), 9) / 10:.1f}-{min(int(jac * 10), 9) / 10 + 0.1:.1f}"
                ] += 1
        for k in MIN_SHARED_OPTIONS:
            jaccards = sorted(jac for _, count, jac in result if count >= k)
            for t in MIN_JACCARD_OPTIONS:
                n = len(jaccards) - bisect_left(jaccards, t)
                if n:
                    grid[(k, t)].append(n)

    out("\n2. SKILL PAIRS THAT SHARE >= 1 OCCUPATION")
    out(f"  distinct pairs: {sum(shared_hist.values())}")
    out("  shared occupations per pair:")
    for _, name in shared_buckets:
        out(f"    {name:>5}: {shared_hist[name]}")
    out("  Jaccard per pair:")
    for key in sorted(jaccard_hist):
        out(f"    {key}: {jaccard_hist[key]}")

    out("\n3. THRESHOLD GRID (per skill: number of co-occurring skills that pass)")
    out("  minShared  minJaccard  skills with >=1 result (of 13,939)  median  p90   max")
    for k in MIN_SHARED_OPTIONS:
        for t in MIN_JACCARD_OPTIONS:
            counts = grid[(k, t)]
            if not counts:
                out(f"  {k:>9}  {t:>10}  {0:>8}")
                continue
            p90 = statistics.quantiles(counts, n=10, method="inclusive")[8]
            out(
                f"  {k:>9}  {t:>10}  {len(counts):>8} ({100 * len(counts) / total_skills:5.1f}%)"
                f"            {statistics.median(counts):>6} {p90:>5.0f} {max(counts):>5}"
            )

    out("\n4. SAMPLES: top 8 by raw shared count vs top 8 by Jaccard (minShared >= 2)")
    by_label = {label: uri for uri, label in labels.items()}
    for label in SAMPLE_LABELS:
        uri = by_label.get(label)
        if uri is None:
            out(f"  '{label}': not found")
            continue
        result = neighbours(uri, occ_skills, skill_occs)
        out(f"  '{label}' ({len(skill_occs[uri])} occupations)")
        out("    by shared count:")
        for other, count, jac in sorted(result, key=lambda r: (-r[1], -r[2]))[:8]:
            out(f"      shared {count:>3}  jaccard {jac:.3f}  {labels[other]}")
        out("    by Jaccard (shared >= 2):")
        ranked = sorted((r for r in result if r[1] >= 2), key=lambda r: (-r[2], -r[1]))
        for other, count, jac in ranked[:8]:
            out(f"      shared {count:>3}  jaccard {jac:.3f}  {labels[other]}")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nReport written to {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
