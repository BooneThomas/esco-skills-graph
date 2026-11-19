"""
Pydantic models (request/response schemas) for the skill and skill-gap endpoints.

All models inherit ApiModel (models/base.py): snake_case in Python, camelCase in JSON.
"""

from enum import Enum

from pydantic import Field

from app.models.base import ApiModel, OccupationUri, SkillUri
from app.models.occupation import OccupationBase


class RelatedSource(str, Enum):
    """Where "related" comes from (ADR-004, PROJECT_PLAN section 6.1)."""

    ESCO = "esco"  # ESCO's own RELATED_TO edges, multi-hop
    COOCCURRENCE = "cooccurrence"  # shared occupations, Jaccard score
    BOTH = "both"  # ESCO first, then co-occurrence


class SkillBase(ApiModel):
    uri: str
    preferred_label: str


class SkillSummary(SkillBase):
    """A skill as shown in search results."""

    skill_type: str | None = None  # "skill/competence" or "knowledge" (5 skills: none)
    reuse_level: str | None = None


class SkillSearchResponse(ApiModel):
    query: str
    results: list[SkillSummary]
    count: int


class RelatedSkill(SkillBase):
    """One related skill. Fields of the source that did not find it are null."""

    source: RelatedSource  # esco, cooccurrence, or both (found by both methods)
    distance: int | None = None  # RELATED_TO hops (esco)
    jaccard: float | None = None  # co-occurrence score 0..1
    shared_occupations: int | None = None  # co-occurrence: occupations requiring both


class RelatedSkillsResponse(ApiModel):
    start_skill: SkillBase
    source: RelatedSource
    depth: int
    related_skills: list[RelatedSkill]
    count: int


# --- Skill gap (PROJECT_PLAN section 5.4 and 6.2) -------------------------------------
# Max list size: an occupation requires up to 178 skills, so 500 leaves room for a full
# profile while protecting the API from huge bodies (ADR-007; the plan's "50" was too low).
MAX_CURRENT_SKILLS = 500


class SkillGapRequest(ApiModel):
    # Format checked here (422); existence checked in the service (404).
    occupation_uri: OccupationUri
    current_skill_uris: list[SkillUri] = Field(default_factory=list, max_length=MAX_CURRENT_SKILLS)


class SkillsByRelation(ApiModel):
    """Skills split by how the occupation requires them."""

    essential: list[SkillBase]
    optional: list[SkillBase]


class CoverageStats(ApiModel):
    essential_total: int
    essential_covered: int
    essential_percentage: float | None  # null when the total is 0 (ADR-007)
    optional_total: int
    optional_covered: int
    optional_percentage: float | None  # 182 occupations have no optional skills


class SkillGapResponse(ApiModel):
    occupation: OccupationBase
    covered_skills: SkillsByRelation
    missing_skills: SkillsByRelation
    coverage: CoverageStats


# --- Learning path (PROJECT_PLAN section 5.5 and 6.3, ADR-008) --------------------------
# Same input as the skill gap: target occupation + the person's current skills.
LearningPathRequest = SkillGapRequest


class ProximitySource(str, Enum):
    """How a missing skill is connected to the person's current skills (tiers)."""

    ESCO = "esco"  # tier 1: RELATED_TO path of at most 2 hops
    COOCCURRENCE = "cooccurrence"  # tier 2: shared occupations (Jaccard)
    NONE = "none"  # tier 3: no connection found


class Proximity(ApiModel):
    source: ProximitySource
    hops: int | None = None  # esco only
    jaccard: float | None = None  # cooccurrence only
    shared_occupations: int | None = None  # cooccurrence only


class LearningPathItem(ApiModel):
    rank: int
    skill: SkillBase
    relation_type: str  # essential / optional
    proximity: Proximity
    closest_current_skill: SkillBase | None  # null when proximity.source is "none"
    reason: str


class LearningPathResponse(ApiModel):
    occupation: OccupationBase
    learning_path: list[LearningPathItem]
    count: int


# --- Graph neighbourhood (PROJECT_PLAN section 5.6) -------------------------------------
class GraphNode(ApiModel):
    id: str  # the ESCO URI
    label: str
    type: str  # "Skill" or "Occupation"
    is_center: bool = False


class GraphEdge(ApiModel):
    source: str  # URI of the start node, in the direction stored in Neo4j
    target: str
    type: str  # "RELATED_TO" or "REQUIRES_SKILL"
    relation_type: str | None = None  # essential / optional


class NeighbourhoodResponse(ApiModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
