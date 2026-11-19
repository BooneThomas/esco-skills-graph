"""/api/v1/occupations endpoints: search (used to pick a target occupation)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from neo4j import Driver

from app.database import get_driver
from app.models.occupation import OccupationSearchResponse
from app.services import occupation_service

router = APIRouter(prefix="/api/v1/occupations", tags=["occupations"])

DriverDep = Annotated[Driver, Depends(get_driver)]


@router.get("/search", response_model=OccupationSearchResponse)
def search_occupations(
    driver: DriverDep,
    q: Annotated[str, Query(min_length=2, max_length=100, description="Search text")],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> OccupationSearchResponse:
    """Search occupations by label (full-text index, exact word or prefix)."""
    results = occupation_service.search_occupations(driver, q, limit)
    return OccupationSearchResponse(query=q, results=results, count=len(results))
