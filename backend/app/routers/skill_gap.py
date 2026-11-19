"""
POST /api/v1/skill-gap: compare a person's skills with a target occupation.

POST instead of GET: the input is a list of up to 500 URIs, which does not fit well
in a URL (length limits, encoding). The request does not change anything on the
server; POST is used for the request body, not for side effects.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from neo4j import Driver

from app.database import get_driver
from app.models.skill import SkillGapRequest, SkillGapResponse
from app.services import gap_service
from app.services.errors import NotFoundError

router = APIRouter(prefix="/api/v1", tags=["skill gap"])

DriverDep = Annotated[Driver, Depends(get_driver)]


@router.post("/skill-gap", response_model=SkillGapResponse)
def skill_gap(request: SkillGapRequest, driver: DriverDep) -> SkillGapResponse:
    """Covered and missing skills (essential/optional) plus coverage percentages."""
    try:
        return gap_service.compute_skill_gap(
            driver, request.occupation_uri, request.current_skill_uris
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
