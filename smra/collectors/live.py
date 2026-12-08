"""Live collectors — provided, not executed (credential-less in this environment).

Each adapter documents the authorised access method and, when credentials are
absent, reports the platform as WAITING_FOR_HUMAN rather than pretending to have
data. No CAPTCHA/paywall/quota bypass is ever attempted (SKILL.md §2).
"""

from __future__ import annotations

from typing import List

from smra.collectors.base import RawResult
from smra.models import AccessMethod, CoverageStatus, Platform, PlatformCoverage, SearchQuery

_DOCUMENTED = {
    Platform.LINKEDIN: ("api_connector", "LinkedIn API / connecteur autorisé, lecture seule"),
    Platform.YOUTUBE: ("api_connector", "YouTube Data API v3 (clé requise)"),
    Platform.X: ("api_connector", "X API v2 (bearer token requis)"),
    Platform.REDDIT: ("api_connector", "Reddit API OAuth (client id/secret requis)"),
    Platform.TIKTOK: ("web_search", "recherche web indexée uniquement"),
    Platform.INSTAGRAM: ("web_search", "recherche web indexée uniquement"),
    Platform.FACEBOOK: ("none", "aucun accès autorisé sans base légitime"),
}


class LiveCollector:
    """Reports honest availability; performs no collection without credentials."""

    name = "live"

    def __init__(self, credentials_present: bool = False) -> None:
        self.credentials_present = credentials_present

    def preflight(self, platform: Platform) -> PlatformCoverage:
        method, note = _DOCUMENTED.get(platform, ("none", "plateforme non prise en charge"))
        if platform == Platform.FACEBOOK:
            return PlatformCoverage(
                platform=platform,
                access_method=AccessMethod.NONE,
                status=CoverageStatus.UNAVAILABLE,
                note=note,
            )
        if not self.credentials_present:
            return PlatformCoverage(
                platform=platform,
                access_method=AccessMethod(method),
                status=CoverageStatus.WAITING_FOR_HUMAN,
                note=f"{note} — identifiants requis (Human Gate)",
            )
        return PlatformCoverage(
            platform=platform,
            access_method=AccessMethod(method),
            status=CoverageStatus.AVAILABLE,
            note=note,
        )

    def search(self, query: SearchQuery) -> List[RawResult]:
        # Never fabricates results. Without credentials, returns nothing.
        return []
