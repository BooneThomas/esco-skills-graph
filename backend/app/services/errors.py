"""
Domain errors raised by services.

Services do not know about HTTP. They raise NotFoundError; the router translates it
into a 404 response. This keeps the services reusable (e.g. by the learning path
service) and testable without FastAPI.
"""


class NotFoundError(Exception):
    """A requested occupation or skill does not exist in the graph."""
