"""Stage 4 — Explore: execute the query plan through the collector."""

from __future__ import annotations

from typing import List

from smra.collectors.base import Collector, RawResult
from smra.models import CoverageStatus, SearchQuery


def run_queries(
    queries: List[SearchQuery], collector: Collector
) -> List[RawResult]:
    results: List[RawResult] = []
    for q in queries:
        cov = collector.preflight(q.platform)
        if cov.status in (CoverageStatus.UNAVAILABLE, CoverageStatus.WAITING_FOR_HUMAN):
            q.executed = False
            q.result_count = None
            continue
        batch = collector.search(q)
        q.executed = True
        q.result_count = len(batch)
        results.extend(batch)
    return results
