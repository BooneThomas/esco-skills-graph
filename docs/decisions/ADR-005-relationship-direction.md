# ADR-005: RELATED_TO Keeps ESCO's Direction

## Status
Accepted

## Context
The original plan assumed that ESCO's skill-skill relation was the symmetric
`skos:related`. Phase 1 showed that this is wrong:
- `relationType` maps to `esco:relatedEssentialSkill` and `esco:relatedOptionalSkill`
  (source: `dictionary_en.csv`). The meaning is: "skill A needs (essential) or benefits
  from (optional) skill B".
- Only 1 of 5,818 edges also exists in the reverse direction.
- 95% of the edges go from a skill/competence to a knowledge concept.

Neo4j stores every relationship with a direction. We need to decide which direction to
store, and how queries use it.

## Options Considered
1. **Store one direction as ESCO gives it, with `relationType` as a property**
   (chosen). The stored data stays faithful to ESCO, and queries choose whether
   direction matters.
2. **Store both directions** (A->B and B->A). This doubles the edges, invents reverse
   statements that ESCO does not make, and breaks the essential/optional meaning.
3. **Two relationship types** (`NEEDS_ESSENTIAL`, `NEEDS_OPTIONAL`). This is possible,
   but it is inconsistent with `REQUIRES_SKILL`, which already uses a `relationType`
   property (section 4).

## Decision
- Import as `(original:Skill)-[:RELATED_TO {relationType: 'essential'|'optional'}]->(related:Skill)`,
  exactly in ESCO's direction (`originalSkillUri` -> `relatedSkillUri`). No symmetry is
  assumed and no reverse edges are created.
- **Related-skills and learning-path queries traverse RELATED_TO without direction**
  (`-[:RELATED_TO]-`). Reason: these features ask "are these skills connected?". If A
  needs B, then B is relevant to someone who knows A, and A is relevant to someone who
  knows B. This is a choice at query time; the stored data is not changed.
- The direction stays available for queries where it matters, e.g. "what does skill X
  need?": `(x)-[:RELATED_TO]->(needed)`.

## Consequences
- **Positive:**
  - The database is a faithful copy of ESCO.
  - Direction is still available for later features (e.g. prerequisites).
  - The number of edges is exactly the number of CSV rows (5,818).
- **Negative:** the API does not show the direction in "related skills" results. A user
  sees "connected", not "needs" or "needed by".
- **Risks:** someone writing a directed query by mistake gets fewer results. The
  convention is documented in section 4 of the plan.

## When I Would Choose Differently
If the learning path had to respect prerequisites ("learn B before A because A needs
B"), I would use the direction explicitly and order skills with a topological sort over
the RELATED_TO edges.
