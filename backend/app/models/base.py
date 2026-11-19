"""
Base class for all API models, and the URI types used for input validation.

Python code uses snake_case; the JSON API uses camelCase (as in PROJECT_PLAN section 5).
`alias_generator=to_camel` converts e.g. `preferred_label` to `preferredLabel` in the
JSON, and FastAPI serialises responses by alias. `populate_by_name=True` lets our own
code (and request bodies) also use the snake_case names.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints
from pydantic.alias_generators import to_camel

# Every ESCO URI starts with one of these prefixes (checked on the real data, Phase 1).
# Validating the format rejects obvious garbage with a 422 before any database query;
# a well-formed URI that does not exist still gives a 404 from the service.
ESCO_SKILL_PREFIX = "http://data.europa.eu/esco/skill/"
ESCO_OCCUPATION_PREFIX = "http://data.europa.eu/esco/occupation/"
SKILL_URI_PATTERN = r"^http://data\.europa\.eu/esco/skill/\S+$"
OCCUPATION_URI_PATTERN = r"^http://data\.europa\.eu/esco/occupation/\S+$"
MAX_URI_LENGTH = 200  # real ESCO URIs are about 70 characters

SkillUri = Annotated[str, StringConstraints(pattern=SKILL_URI_PATTERN, max_length=MAX_URI_LENGTH)]
OccupationUri = Annotated[
    str, StringConstraints(pattern=OCCUPATION_URI_PATTERN, max_length=MAX_URI_LENGTH)
]


class ApiModel(BaseModel):
    """Base class: camelCase in JSON, snake_case in Python."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
