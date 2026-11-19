"""
Base class for all API models.

Python code uses snake_case; the JSON API uses camelCase (as in PROJECT_PLAN section 5).
`alias_generator=to_camel` converts e.g. `preferred_label` to `preferredLabel` in the
JSON, and FastAPI serialises responses by alias. `populate_by_name=True` lets our own
code (and request bodies) also use the snake_case names.
"""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Base class: camelCase in JSON, snake_case in Python."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
