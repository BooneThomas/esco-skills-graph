# ADR-008: Learning Path Proximity — Tiers (ESCO ≤ 2 Hops, Then Co-occurrence), Batched

## Status
Accepted. The priority was proposed after Phase 2; the student confirmed option D
("the learning path uses both, with a documented priority") and started Phase 5 with it.

## Context
The learning path ranks the skills a person is missing for a target occupation:
learn first what is closest to what you already know. "Closest" needs a definition.
There are two sources of closeness (ADR-004):
- **ESCO RELATED_TO paths:** curated, but sparse (40.5% of skills).
- **Co-occurrence over occupations:** dense (71.0%), but it means "used together", not
  "similar".

They use different units: hops (fewer = closer) and Jaccard (higher = closer).

## Options Considered
1. **ESCO shortest path only** (the original plan, with "999" for no path). Too sparse:
   for the test profile below, no essential skill is within 2 ESCO hops.
2. **One combined numeric score**, e.g. `w1 / hops + w2 * jaccard`. It needs an
   arbitrary weight between two incomparable units, and it is hard to explain in one
   sentence.
3. **Tiers with a fixed priority** (chosen):
   1. ESCO path of at most 2 hops;
   2. otherwise co-occurrence (shared ≥ 2, Jaccard ≥ 0.2);
   3. otherwise "none".

   Within a tier, sort by that tier's own score. Hops and Jaccard are never compared
   with each other.
4. **Topological sort on prerequisites**, using RELATED_TO's direction. It needs a
   dense prerequisite graph; ESCO's is far too sparse to order most skills.

Query strategy:
- **(a) One query per missing skill**, as first sketched in the plan: up to 2 × 178
  round trips for the largest occupation.
- **(b) Two batched queries for all missing skills** (chosen): `UNWIND $missingUris`.
  Tier 1 is computed for all of them; tier 2 only for those without a tier-1 result.
  Python picks the best current skill per missing skill.

## Decision
- **Ranking:**
  1. Essential before optional.
  2. Then tier (esco → cooccurrence → none).
  3. Then hops ascending (esco) or Jaccard descending (cooccurrence).
  4. Then label (deterministic).
- **ESCO limit:** paths of at most 2 hops count. A curated link through two
  intermediate skills is already indirect; beyond that, a strong co-occurrence is more
  informative.
- **Tier 1 query:** `(missing)-[:RELATED_TO*1..2]-(current) WHERE current.uri IN
  $currentUris`, returning `min(length(path))`. It uses the same undirected pattern as
  "related skills" (ADR-005). It does not need `shortestPath` or a subquery, and it
  works on every Neo4j 5.x version.
- **Tier 2 query:** the ADR-004 Jaccard query restricted to `current.uri IN
  $currentUris`, with the same thresholds from config.
- **Response:** each item has `proximity {source, hops, jaccard, sharedOccupations}`, the
  closest current skill (null for "none") and a human-readable `reason`. The "999"
  sentinel is gone: `source: "none"` says the same thing explicitly.

## Consequences
- **Positive:**
  - Every rule fits in one sentence.
  - Both sources are used without mixing their units.
  - At most 2 queries plus the 3 skill-gap queries, whatever the number of missing skills.
- **Measured** (local Docker, ESCO v1.2.1, warm):
  - "software developer" with a profile of Python, JavaScript, SQL and computer
    programming: 104 missing skills in 229 ms.
  - The largest occupation ("specialised doctor", 178 skills): 228 ms.
- **Negative:**
  - The ranking is a heuristic, not pedagogy.
  - An essential skill in tier "none" still ranks before an optional ESCO-tier skill.
    This is intended, because essential matters most, but it surprises at first sight.
- **Observed limitation:** for a profile that has only very generic skills (e.g. "manage
  staff"), every missing skill ends in "none". Generic skills have a low Jaccard with
  everything (ADR-004) and few ESCO relations.

## When I Would Choose Differently
- With learner data (what people actually learned next), I would learn the ranking from
  that data instead of hand-made tiers.
- With a dense prerequisite graph, I would use a topological sort, so that "learn B
  before A" is respected.
