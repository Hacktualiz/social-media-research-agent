"""Stage 5 — Collect: normalise raw results into canonical Records.

External text is passed through the guardrail sanitiser: injection attempts are
neutralised and flagged, never obeyed.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from smra.collectors.base import RawResult
from smra.guardrails import sanitize_external_text
from smra.models import (
    AccessMethod,
    Author,
    Platform,
    Record,
    VerificationStatus,
)

_BASE_NOW = datetime(2026, 12, 8, 19, 0, tzinfo=timezone.utc)


def _published(days: Optional[int]) -> Optional[datetime]:
    if days is None:
        return None
    return _BASE_NOW - timedelta(days=days)


def normalise(results: List[RawResult], mission_id: str) -> List[Record]:
    records: List[Record] = []
    for i, res in enumerate(results):
        p = res.payload
        excerpt, flags = sanitize_external_text(p.get("excerpt") or "")
        title, tflags = sanitize_external_text(p.get("title") or "")
        limitations: List[str] = []
        if flags or tflags:
            limitations.append(
                "instruction externe détectée et neutralisée (contenu traité comme donnée)"
            )

        verified = bool(p.get("verified"))
        discovery_only = bool(p.get("discovery_only"))
        if discovery_only:
            vstatus = VerificationStatus.DISCOVERY_ONLY
        elif verified:
            vstatus = VerificationStatus.VERIFIED_ORIGINAL
        else:
            vstatus = VerificationStatus.UNVERIFIED

        # A record that claims verified_original needs an evidence link; the mock
        # corpus represents directly-consulted originals, so we mint one later.
        author = Author(
            author_public_name=p.get("author") or "inconnu",
            author_public_url=p.get("author_url"),
            platform=res.platform,
            followers=p.get("followers"),
            followers_display=p.get("followers_display"),
        )

        metrics = p.get("metrics") or {}
        rec_id = f"rec_{mission_id}_{i:04d}"
        records.append(
            Record(
                mission_id=mission_id,
                record_id=rec_id,
                platform=res.platform,
                content_type=p.get("content_type", "post"),
                platform_content_id=p.get("platform_content_id"),
                source_url=p.get("url", ""),
                canonical_url=p.get("url", ""),
                author=author,
                author_public_name=author.author_public_name,
                author_public_url=author.author_public_url,
                published_at=_published(p.get("days")),
                published_at_raw=f"il y a {p.get('days')} jours" if p.get("days") is not None else None,
                language="fr" if res.platform in (Platform.LINKEDIN, Platform.TIKTOK) else "en",
                title=title or None,
                excerpt=excerpt or None,
                hashtags=p.get("hashtags", []),
                query_id=res.query_id,
                access_method=AccessMethod(res.access_method),
                verification_status=vstatus,
                views=metrics.get("views"),
                likes=metrics.get("likes"),
                comments=metrics.get("comments"),
                shares=metrics.get("shares"),
                metrics_display={k: str(v) for k, v in metrics.items()} or None,
                metrics_at_utc=_BASE_NOW if metrics else None,
                metrics_scope="content",
                sponsored_status=p.get("sponsored"),
                original_or_repost=p.get("repost", "unknown"),
                limitation_notes=limitations,
            )
        )
    return records
