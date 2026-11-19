"""
Test doubles shared by the unit tests.

FakeDriver imitates the one driver method the services use (execute_query, via
app.database.read). It records every query with its parameters and returns prepared
rows, chosen by a keyword that appears in the query text. Keywords are checked in
the order given, so use keywords that are unique to one query.
"""

from collections.abc import Callable
from typing import Any

Rows = list[dict[str, Any]]


class FakeRecord:
    def __init__(self, row: dict[str, Any]) -> None:
        self._row = row

    def data(self) -> dict[str, Any]:
        return self._row


class FakeDriver:
    """`responses` maps a query keyword to rows, or to a function(params) -> rows."""

    def __init__(self, responses: dict[str, Rows | Callable[[dict[str, Any]], Rows]]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def execute_query(self, query: str, params: dict[str, Any], **_: Any) -> tuple:
        self.calls.append((query, params))
        for keyword, rows in self.responses.items():
            if keyword in query:
                result = rows(params) if callable(rows) else rows
                return [FakeRecord(r) for r in result], None, None
        return [], None, None
