# ADR-007: Skill Gap — Set Logic in Python, Strict Input Validation

## Status
Accepted

## Context
The skill gap compares the skills a person has with the skills an occupation requires
(essential and optional), and reports what is covered and what is missing, plus coverage
percentages. We need to decide:
1. where the comparison happens: in Cypher or in Python;
2. what happens with skill URIs that do not exist, and with duplicates;
3. what the percentage is when there is nothing to cover. Real data: all 3,039
   occupations have essential skills, but **182 occupations have no optional skills**.

## Options Considered

**Where to compute the gap**
1. **One Cypher query** that receives the list of current URIs and returns covered and
   missing skills with counts (`CASE WHEN s.uri IN $current ...`, `collect`, `size`).
   - Pros: one round trip.
   - Cons: a long query that is hard to read and to test. Percentages and grouping
     would be done in Cypher, and every test would need a database.
2. **Cypher fetches, Python compares** (chosen). One query returns the required skills
   with `relationType`; a pure Python function splits them with set membership.
   - Pros: the logic is about 20 lines of plain Python and is unit-tested without
     Neo4j (edge cases: no skills, all skills, extra skills, 0 optional).
   - Cons: two or three small queries instead of one. Data size: max 178 skills per
     occupation, so the cost is negligible.

**Unknown skill URIs**
1. **Ignore them silently.**
   - Cons: a typo in a URI would make the person look less skilled, without any warning.
2. **404 listing the unknown URIs** (chosen, as in PROJECT_PLAN section 5.4).
   - Pros: the client knows exactly which input is wrong.
3. **422.**
   - Pros: arguably more precise in HTTP terms, because the body is syntactically fine
     but refers to things that do not exist.
   - Cons: the plan already fixed 404, and the frontend only sends URIs it got from
     search, so this situation means "not found" in practice.

**Percentage when the total is 0**
1. **0.0.**
   - Cons: suggests the person covers nothing, which is misleading.
2. **100.0** ("nothing is missing").
   - Cons: suggests full coverage of something that does not exist.
3. **`null`** (chosen): "not applicable". The client shows "–" or "no optional skills".

## Decision
- **Cypher fetches, Python compares.**
  - `occupation_service.get_occupation_skills` returns `(uri, preferredLabel, relationType)`.
  - `gap_service.partition_skills` computes covered = required ∩ current and
    missing = required − current, per relationType.
- **Validation order:**
  1. The occupation must exist (else 404).
  2. Duplicate current URIs are removed (order kept).
  3. All current URIs must be Skill nodes. They are checked in one `UNWIND` query, and
     a 404 lists the unknown URIs.
  4. Only then is the gap computed.
- **Current skills that the occupation does not require are ignored.** They are valid
  input but not part of this gap.
- **Request limits:** `currentSkillUris` is optional (default `[]`) with at most 500
  items. An empty `occupationUri` is rejected with 422.
- **Percentages** are rounded to 1 decimal, or `null` when the total is 0.
- **Services raise `NotFoundError`** (a domain error), and the router turns it into the
  HTTP 404. Services stay free of HTTP, so Phase 5 (learning path) can reuse
  `compute_skill_gap`.

## Consequences
- **Positive:**
  - The core logic is pure and fully unit-tested.
  - Clear errors for wrong input.
  - The honest `null` for the 182 occupations without optional skills.
- **Negative:**
  - Three queries per request (occupation, existence check, required skills) instead
    of one.
  - The client must handle `null` percentages.
- **Risks:** none at this data size. If occupations had thousands of skills, the
  comparison could move into Cypher.

## When I Would Choose Differently
- If the gap had to be computed for many occupations at once (e.g. "which occupation
  fits me best?" over all 3,039), I would do it in one Cypher aggregation. A round trip
  per occupation would be too slow, and the database is built for that kind of set
  operation.
