"""
/api/v1/skills endpoints: search and related skills.

A router only handles HTTP concerns: it validates input (via Query constraints and
Pydantic), calls the service, and turns "not found" into a 404. All Cypher lives in
app/services/skill_service.py.

Endpoints are plain `def` (not `async def`): the Neo4j driver we use is synchronous,
and FastAPI runs sync endpoints in a thread pool so they do not block the event loop.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from neo4j import Driver

from app.database import get_driver
from app.models.skill import RelatedSkillsResponse, RelatedSource, SkillSearchResponse
from app.services import skill_service

router = APIRouter(prefix="/api/v1/skills", tags=["skills"])

DriverDep = Annotated[Driver, Depends(get_driver)]


@router.get("/search", response_model=SkillSearchResponse)
def search_skills(
    driver: DriverDep,
    q: Annotated[str, Query(min_length=2, max_length=100, description="Search text")],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> SkillSearchResponse:
    """Search skills by label (full-text index, exact word or prefix)."""
    results = skill_service.search_skills(driver, q, limit)
    return SkillSearchResponse(query=q, results=results, count=len(results))


# `{skill_uri:path}` lets the parameter contain slashes: an ESCO URI such as
# http://data.europa.eu/esco/skill/<id> arrives URL-encoded and is decoded before
# routing, so without `:path` the route would not match.
@router.get("/{skill_uri:path}/related", response_model=RelatedSkillsResponse)
def related_skills(
    driver: DriverDep,
    skill_uri: str,
    source: RelatedSource = RelatedSource.BOTH,
    depth: Annotated[int, Query(ge=1, le=4, description="Max RELATED_TO hops (esco)")] = 2,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> RelatedSkillsResponse:
    """Related skills from ESCO relations, co-occurrence, or both (section 6.1)."""
    result = skill_service.get_related_skills(driver, skill_uri, source, depth, limit)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Skill with URI '{skill_uri}' not found")
    start, related = result
    return RelatedSkillsResponse(
        start_skill=start,
        source=source,
        depth=depth,
        related_skills=related,
        count=len(related),
    )
