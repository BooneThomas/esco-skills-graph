"""
Pydantic models (request/response schemas) for the skill endpoints.

Python code uses snake_case; the JSON API uses camelCase (as in PROJECT_PLAN section 5).
`alias_generator=to_camel` converts e.g. `preferred_label` to `preferredLabel` in the
JSON, and FastAPI serialises responses by alias. `populate_by_name=True` lets our own
code create models with the snake_case names.
"""

from enum import Enum

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Base class: camelCase in JSON, snake_case in Python."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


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
