"""Pydantic models for the occupation endpoints (camelCase JSON, see models/skill.py)."""

from app.models.base import ApiModel


class OccupationBase(ApiModel):
    uri: str
    preferred_label: str


class OccupationSummary(OccupationBase):
    """An occupation as shown in search results."""

    isco_group: str | None = None  # 4-digit ISCO-08 code, e.g. "2512"


class OccupationSearchResponse(ApiModel):
    query: str
    results: list[OccupationSummary]
    count: int
