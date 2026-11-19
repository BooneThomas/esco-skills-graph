"""
Test doubles shared by the unit tests.

FakeDriver imitates the part of the Neo4j driver that app.database.read uses:
`driver.session(...)` as a context manager and `session.run(query, params)`, which
yields records with `.data()`. It records every query with its parameters and returns
prepared rows, chosen by a keyword that appears in the query text. Keywords are
checked in the order given, so use keywords that are unique to one query.
"""

from collections.abc import Callable, Iterator
from typing import Any

Rows = list[dict[str, Any]]
Responses = dict[str, Rows | Callable[[dict[str, Any]], Rows]]


class FakeRecord:
    def __init__(self, row: dict[str, Any]) -> None:
        self._row = row

    def data(self) -> dict[str, Any]:
        return self._row


class FakeSession:
    def __init__(self, driver: "FakeDriver") -> None:
        self.driver = driver

    def __enter__(self) -> "FakeSession":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def run(self, query: str, params: dict[str, Any]) -> Iterator[FakeRecord]:
        self.driver.calls.append((query, params))
        for keyword, rows in self.driver.responses.items():
            if keyword in query:
                result = rows(params) if callable(rows) else rows
                return iter([FakeRecord(r) for r in result])
        return iter([])


class FakeDriver:
    """`responses` maps a query keyword to rows, or to a function(params) -> rows."""

    def __init__(self, responses: Responses) -> None:
        self.responses = responses
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def session(self, **_: Any) -> FakeSession:
        return FakeSession(self)
