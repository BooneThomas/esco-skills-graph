# ADR-004: Co-occurrence as a Second Source of Skill Relatedness

## Status
Accepted (choice of the student: option D, simple form)

## Context
The Phase 1 inspection showed that ESCO's own skill-skill relations
(`skillSkillRelations_en.csv`, 5,818 rows) are sparse and fragmented:
- only 40.5% of skills (5,650 of 13,939) take part in any relation;
- median out-degree 1;
- 631 separate components, the largest holding 2,724 skills (19.5%).

With only these edges, "related skills" would be empty for most skills, and a learning
path between two skills would usually not exist.

ESCO also contains 126,051 occupation-skill relations. Two skills that are required by
the same occupations are probably used together in practice. This is called
**co-occurrence**. We need to decide how to compute it, and how to stop very generic
skills from being "related" to everything.

Data (from `scripts/analyse_cooccurrence.py`, report in `data/cooccurrence_report.txt`):
- Occupations per skill: median 4, p90 20, p99 104, max 340. The most generic skills
  are "use different communication channels" (340), "create solutions to problems"
  (339), "manage staff" (334) and "keep records of work progress" (321).
- 1,369,202 distinct skill pairs share at least one occupation. 854,027 of them (62%)
  share exactly one occupation.

Threshold grid, giving per skill the number of co-occurring skills that pass:

| minShared | minJaccard | skills with >= 1 result | median | p90 | max |
|---|---|---|---|---|---|
| 1 | 0.0 | 13,475 (96.7%) | 117 | 434 | 4,297 |
| 1 | 0.2 | 13,336 (95.7%) | 17 | 42 | 143 |
| 2 | 0.0 | 10,445 (74.9%) | 54 | 217 | 2,234 |
| 2 | 0.1 | 10,185 (73.1%) | 28 | 77 | 213 |
| **2** | **0.2** | **9,890 (71.0%)** | **13** | **38** | **87** |
| 2 | 0.3 | 8,925 (64.0%) | 7 | 24 | 72 |
| 3 | 0.2 | 7,277 (52.2%) | 11 | 36 | 87 |
| 5 | 0.2 | 4,452 (31.9%) | 10 | 37 | 87 |

The full grid is in the report.

## Options Considered
1. **Raw shared count** (rank by number of shared occupations).
   - Pros: simplest.
   - Cons: generic skills win every time. A skill required by 340 occupations shares
     occupations with almost everything, so it would top every list.
2. **Minimum shared occupations only.**
   - Pros: removes coincidences.
   - Cons: does nothing against generic skills. With minShared 2 and no Jaccard
     filter, the max is 2,234 results for one skill.
3. **Jaccard only.**
   - Pros: corrects for generic skills, because the union in the denominator is large
     for them.
   - Cons: two rare skills that occur in one single occupation get Jaccard 1.0 from one
     data point. That is 9,237 pairs in the 0.9-1.0 bucket.
4. **Jaccard + minimum shared occupations** (chosen).
   - Pros: corrects for both problems with two numbers that are easy to explain.
5. **PMI / lift or cosine similarity.**
   - Pros: statistically richer.
   - Cons: harder to explain. PMI is unstable for rare skills. No clear gain at this
     scale.
6. **Precompute co-occurrence edges** (`CO_OCCURS_WITH` relationships with a weight).
   - Pros: faster queries.
   - Cons: adds about 10^5 to 10^6 derived edges that are not ESCO data, plus an extra
     import step that must be kept in sync. Rejected by the student: co-occurrence is
     computed at query time.
7. **Use the skill hierarchy (siblings under the same SkillGroup).**
   - Cons: groups such as "knowledge" are so broad that everything becomes related.

## Decision
Co-occurrence is **computed at query time** over the existing `REQUIRES_SKILL`
relationships (`skill <- occupation -> skill`). Nothing extra is stored. Essential and
optional requirements both count.

```
shared(a, b)  = number of occupations that require both a and b
jaccard(a, b) = shared / (occupations(a) + occupations(b) - shared)
```

A pair counts as related when **shared >= 2 AND jaccard >= 0.2**.

Why these values:
- **minShared = 2:** one shared occupation is a single data point, and it is the case
  for 62% of all pairs. Requiring two independent occupations removes coincidences.
- **minJaccard = 0.2:** at least 20% overlap between the two skills' occupation sets.
  This removes generic skills. Example: "manage staff" (334 occupations) against a
  skill with 10 occupations has Jaccard at most 10/334 ≈ 0.03.
- **The result:** 71.0% of skills get at least one co-occurring skill, with a median of
  13 and a maximum of 87. That is enough coverage and a readable list size.
  - Lowering Jaccard to 0.1 adds only 2.1 percentage points of coverage but doubles the
    list size (median 28).
  - Raising it to 0.3 drops coverage to 64%.
- **Sanity check:** for "manage musical staff", the top results are "position
  musicians", "plan musical performances" and "study musical scores".

The thresholds are constants in the backend config (`COOCCURRENCE_MIN_SHARED = 2`,
`COOCCURRENCE_MIN_JACCARD = 0.2`), not API parameters, to keep the API simple.

## Consequences
- **Positive:**
  - Most skills now have related skills.
  - The data is still 100% ESCO: no invented edges.
  - The query `(s)<-[:REQUIRES_SKILL]-(o)-[:REQUIRES_SKILL]->(other)` is itself a
    multi-hop traversal, which is what Neo4j is good at.
- **Negative:**
  - Co-occurrence means "used in the same jobs", not "similar in content". For example,
    "Python" co-occurs with many other programming languages and with "SAP R3", because
    ESCO lists them together as optional skills for ICT occupations.
  - Query cost grows with the number of occupations of the start skill. A skill with
    340 occupations touches many paths.
- **Risks:** skills used by only one occupation (25% of skills have 1-2 occupations)
  rarely pass minShared = 2, so they depend on the ESCO relations or get no results.
  This is documented, not hidden.

## When I Would Choose Differently
- For a production recommender with user data, I would learn weights from behaviour,
  or use text embeddings (optional Phase X).
- If query latency became a problem, I would precompute and store the co-occurrence
  edges and refresh them on each ESCO import.
