"""Mock collector — deterministic, credential-free. Default for dev/test/demo."""

from __future__ import annotations

from typing import Dict, List

from smra.collectors.base import RawResult
from smra.collectors.fixtures import FIXTURE_POSTS, MOCK_COVERAGE
from smra.models import AccessMethod, CoverageStatus, Platform, PlatformCoverage, SearchQuery


class MockCollector:
    name = "mock"

    def __init__(self, coverage: Dict | None = None) -> None:
        self._coverage = coverage or MOCK_COVERAGE

    def preflight(self, platform: Platform) -> PlatformCoverage:
        entry = self._coverage.get(platform)
        if not entry:
            return PlatformCoverage(
                platform=platform,
                access_method=AccessMethod.NONE,
                status=CoverageStatus.UNAVAILABLE,
                note="plateforme non configurée",
            )
        status, method, data_types = entry
        return PlatformCoverage(
            platform=platform,
            access_method=AccessMethod(method),
            status=CoverageStatus(status),
            data_types=list(data_types),
            limits=(
                ["pas de couverture native complète"]
                if status in (CoverageStatus.LIMITED.value,)
                else []
            ),
            note="accès en lecture seule" if status != CoverageStatus.UNAVAILABLE.value else "aucun accès autorisé",
        )

    def search(self, query: SearchQuery) -> List[RawResult]:
        coverage = self.preflight(query.platform)
        if coverage.status in (CoverageStatus.UNAVAILABLE, CoverageStatus.WAITING_FOR_HUMAN):
            return []
        method = coverage.access_method.value
        out: List[RawResult] = []
        q_tokens = set(query.query.lower().split())
        for post in FIXTURE_POSTS:
            if post["platform"] != query.platform:
                continue
            hay = " ".join(
                filter(None, [post.get("title"), post.get("excerpt"), " ".join(post.get("hashtags", []))])
            ).lower()
            # Return a hit when any significant query token appears.
            if any(tok in hay for tok in q_tokens if len(tok) > 2) or not q_tokens:
                out.append(RawResult(payload=post, platform=query.platform, access_method=method, query_id=query.id))
        return out
