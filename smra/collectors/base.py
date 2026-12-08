"""Collector abstraction — offline default (mock), live adapters provided not executed.

A collector answers two questions per platform: *is it reachable, and how?*
(preflight) and *what does a query return?* (search). It never invents data: a
platform it cannot reach is reported as UNAVAILABLE or WAITING_FOR_HUMAN.
"""

from __future__ import annotations

from typing import List, Protocol

from smra.models import Platform, PlatformCoverage, SearchQuery


class Collector(Protocol):
    name: str

    def preflight(self, platform: Platform) -> PlatformCoverage: ...
    def search(self, query: SearchQuery) -> List["RawResult"]: ...


class RawResult:
    """A platform-shaped result before normalisation into a canonical Record."""

    __slots__ = ("payload", "platform", "access_method", "query_id")

    def __init__(self, payload: dict, platform: Platform, access_method: str, query_id: str):
        self.payload = payload
        self.platform = platform
        self.access_method = access_method
        self.query_id = query_id
