"""
Pydantic models (request/response schemas) for the skill and skill-gap endpoints.

All models inherit ApiModel (models/base.py): snake_case in Python, camelCase in JSON.
"""

from enum import Enum

from pydantic import Field

from app.models.base import ApiModel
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
MAX_CURRENT_SKILLS = 500  # a person never has more; protects the API from huge bodies


class SkillGapRequest(ApiModel):
    occupation_uri: str = Field(min_length=1)
    current_skill_uris: list[str] = Field(default_factory=list, max_length=MAX_CURRENT_SKILLS)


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
