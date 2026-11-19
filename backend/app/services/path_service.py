"""
Learning path: in which order should a person learn the skills they are missing?
(PROJECT_PLAN section 6.3, ADR-008)

Idea: learn first what is closest to what you already know. Closeness has three
tiers, checked in this priority:
  1. esco         - an ESCO RELATED_TO path of at most 2 hops to a current skill
                    (curated expert statement; fewer hops = closer)
  2. cooccurrence - no such path, but the missing skill is often required together
                    with a current skill (shared >= 2, Jaccard >= 0.2; higher = closer)
  3. none         - neither

Final order: essential before optional, then tier, then the score within the tier,
then the label (so the result is deterministic).

Queries: two batched queries for ALL missing skills (not one per skill):
  - tier 1 for every missing skill,
  - tier 2 only for the missing skills without a tier-1 result.
Choosing the best current skill per missing skill is done in Python.
"""

from typing import Any

from neo4j import Driver

from app.config import settings
from app.database import read
from app.models.skill import (
    LearningPathItem,
    LearningPathResponse,
    Proximity,
    ProximitySource,
    SkillBase,
)
from app.services import gap_service

ESCO_MAX_HOPS = 2  # beyond 2 hops an ESCO link is too indirect (ADR-008)

# Tier 1. Same pattern as related skills (no arrow = both directions, ADR-005).
# Expanding 1..2 hops from each missing skill is cheap on the sparse ESCO graph;
# the WHERE keeps only paths that end in one of the person's current skills.
ESCO_PROXIMITY_QUERY = f"""
UNWIND $missingUris AS missingUri
MATCH path = (missing:Skill {{uri: missingUri}})-[:RELATED_TO*1..{ESCO_MAX_HOPS}]-(current:Skill)
WHERE current.uri IN $currentUris
RETURN missing.uri AS missingUri, current.uri AS currentUri,
       current.preferredLabel AS currentLabel, min(length(path)) AS hops
"""

# Tier 2. The Jaccard co-occurrence of ADR-004, restricted to current skills.
COOCCURRENCE_PROXIMITY_QUERY = """
UNWIND $missingUris AS missingUri
MATCH (missing:Skill {uri: missingUri})<-[:REQUIRES_SKILL]-(:Occupation)
      -[:REQUIRES_SKILL]->(current:Skill)
WHERE current.uri IN $currentUris
WITH missing, current, count(*) AS shared
WHERE shared >= $minShared
WITH missing, current, shared,
     toFloat(shared) / (COUNT { (missing)<-[:REQUIRES_SKILL]-() }
                        + COUNT { (current)<-[:REQUIRES_SKILL]-() } - shared) AS jaccard
WHERE jaccard >= $minJaccard
RETURN missing.uri AS missingUri, current.uri AS currentUri,
       current.preferredLabel AS currentLabel, shared, jaccard
"""

TIER = {ProximitySource.ESCO: 0, ProximitySource.COOCCURRENCE: 1, ProximitySource.NONE: 2}
RELATION_ORDER = {"essential": 0, "optional": 1}


def best_per_missing(rows: list[dict[str, Any]], key: Any) -> dict[str, dict[str, Any]]:
    """Keep, per missing skill, the row with the smallest `key` (= the closest current skill)."""
    best: dict[str, dict[str, Any]] = {}
    for row in rows:
        current = best.get(row["missingUri"])
        if current is None or key(row) < key(current):
            best[row["missingUri"]] = row
    return best


def esco_proximity(driver: Driver, missing: list[str], current: list[str]) -> dict[str, Any]:
    rows = read(driver, ESCO_PROXIMITY_QUERY, missingUris=missing, currentUris=current)
    # fewest hops first; label as tie-breaker for a deterministic choice
    return best_per_missing(rows, key=lambda r: (r["hops"], r["currentLabel"]))


def cooccurrence_proximity(
    driver: Driver, missing: list[str], current: list[str]
) -> dict[str, Any]:
    rows = read(
        driver,
        COOCCURRENCE_PROXIMITY_QUERY,
        missingUris=missing,
        currentUris=current,
        minShared=settings.cooccurrence_min_shared,
        minJaccard=settings.cooccurrence_min_jaccard,
    )
    # highest Jaccard first, then most shared occupations, then label
    return best_per_missing(rows, key=lambda r: (-r["jaccard"], -r["shared"], r["currentLabel"]))


NO_CONNECTION = "no ESCO relation (max 2 hops) or co-occurrence with your current skills"
NO_CURRENT_SKILLS = "no current skills given, so no proximity can be computed"


def make_item(
    skill: SkillBase, relation_type: str, esco: Any, cooc: Any, no_current: bool = False
) -> LearningPathItem:
    """Build one (still unranked) item from the tier-1 / tier-2 result for this skill."""
    if esco is not None:
        hops = esco["hops"]
        closest = SkillBase(uri=esco["currentUri"], preferred_label=esco["currentLabel"])
        proximity = Proximity(source=ProximitySource.ESCO, hops=hops)
        reason = (
            f"{hops} hop{'s' if hops > 1 else ''} from '{closest.preferred_label}' "
            f"via ESCO relation{'s' if hops > 1 else ''}"
        )
    elif cooc is not None:
        jaccard = round(cooc["jaccard"], 3)
        closest = SkillBase(uri=cooc["currentUri"], preferred_label=cooc["currentLabel"])
        proximity = Proximity(
            source=ProximitySource.COOCCURRENCE, jaccard=jaccard, shared_occupations=cooc["shared"]
        )
        reason = (
            f"often required together with '{closest.preferred_label}' "
            f"(Jaccard {jaccard}, {cooc['shared']} shared occupations)"
        )
    else:
        closest = None
        proximity = Proximity(source=ProximitySource.NONE)
        reason = NO_CURRENT_SKILLS if no_current else NO_CONNECTION
    return LearningPathItem(
        rank=0,  # set after sorting
        skill=skill,
        relation_type=relation_type,
        proximity=proximity,
        closest_current_skill=closest,
        reason=reason,
    )


def sort_key(item: LearningPathItem) -> tuple:
    """essential first, then tier, then score within the tier, then label."""
    p = item.proximity
    if p.source is ProximitySource.ESCO:
        score: float = p.hops or 0  # fewer hops = closer
    elif p.source is ProximitySource.COOCCURRENCE:
        score = -(p.jaccard or 0.0)  # higher Jaccard = closer
    else:
        score = 0.0
    return (
        RELATION_ORDER[item.relation_type],
        TIER[p.source],
        score,
        item.skill.preferred_label,
    )


def rank(items: list[LearningPathItem]) -> list[LearningPathItem]:
    ordered = sorted(items, key=sort_key)
    return [item.model_copy(update={"rank": i}) for i, item in enumerate(ordered, start=1)]


def compute_learning_path(
    driver: Driver, occupation_uri: str, current_skill_uris: list[str]
) -> LearningPathResponse:
    """Ranked missing skills. Raises NotFoundError like the skill gap (it reuses it)."""
    gap = gap_service.compute_skill_gap(driver, occupation_uri, current_skill_uris)
    missing = [(s, "essential") for s in gap.missing_skills.essential] + [
        (s, "optional") for s in gap.missing_skills.optional
    ]
    current = list(dict.fromkeys(current_skill_uris))
    missing_uris = [s.uri for s, _ in missing]

    esco: dict[str, Any] = {}
    cooc: dict[str, Any] = {}
    if missing_uris and current:  # without current skills nothing can be close
        esco = esco_proximity(driver, missing_uris, current)
        without_esco = [uri for uri in missing_uris if uri not in esco]
        if without_esco:
            cooc = cooccurrence_proximity(driver, without_esco, current)

    items = [
        make_item(s, rt, esco.get(s.uri), cooc.get(s.uri), no_current=not current)
        for s, rt in missing
    ]
    ranked = rank(items)
    return LearningPathResponse(occupation=gap.occupation, learning_path=ranked, count=len(ranked))
