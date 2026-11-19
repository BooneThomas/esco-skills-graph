"""
POST /api/v1/learning-path: the missing skills of a target occupation, ranked so that
the skills closest to what the person already knows come first (section 6.3).
Same request body as /skill-gap, and POST for the same reason (a list of URIs).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from neo4j import Driver

from app.database import get_driver
from app.models.skill import LearningPathRequest, LearningPathResponse
from app.services import path_service
from app.services.errors import NotFoundError

router = APIRouter(prefix="/api/v1", tags=["learning path"])

DriverDep = Annotated[Driver, Depends(get_driver)]


@router.post("/learning-path", response_model=LearningPathResponse)
def learning_path(request: LearningPathRequest, driver: DriverDep) -> LearningPathResponse:
    """Missing skills ranked: essential first, then ESCO tier, co-occurrence tier, none."""
    try:
        return path_service.compute_learning_path(
            driver, request.occupation_uri, request.current_skill_uris
        )
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
