"""Quality layer: relevance scoring, deduplication, confidence (SKILL.md §7–§8).

Deterministic and reproducible — the LLM never computes these numbers.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from smra.models import Confidence, Record

_STOPWORDS = {
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "en", "à", "au",
    "aux", "pour", "sur", "avec", "the", "a", "an", "of", "and", "to", "in",
    "on", "for", "with", "is", "are", "was",
}


def tokenize(text: str) -> List[str]:
    if not text:
        return []
    cleaned = "".join(c.lower() if c.isalnum() else " " for c in text)
    return [t for t in cleaned.split() if t and t not in _STOPWORDS]


def relevance_score(
    record: Record,
    *,
    subject_terms: List[str],
    period_start: Optional[datetime],
    period_end: Optional[datetime],
    audience_terms: Optional[List[str]] = None,
) -> Tuple[float, Dict[str, float]]:
    """0–100 heuristic: subject 0–40, period 0–20, audience 0–20, usefulness 0–20."""
    haystack = " ".join(
        filter(None, [record.title, record.excerpt, " ".join(record.hashtags), " ".join(record.keywords)])
    ).lower()
    hay_tokens = set(tokenize(haystack))

    # Subject (0-40): fraction of subject terms present, scaled.
    subject_terms = [t.lower() for t in subject_terms if t]
    if subject_terms:
        hits = sum(1 for t in subject_terms if t in hay_tokens or t in haystack)
        subject = 40.0 * min(1.0, hits / max(1, len(subject_terms)))
    else:
        subject = 0.0

    # Period (0-20): full credit inside window, decaying outside.
    period = 0.0
    if record.published_at and period_start and period_end:
        if period_start <= record.published_at <= period_end:
            period = 20.0
        else:
            period = 5.0  # dated but out of window
    elif record.published_at:
        period = 10.0  # dated, window unknown

    # Audience / context (0-20).
    audience = 0.0
    audience_terms = [t.lower() for t in (audience_terms or []) if t]
    if audience_terms:
        if any(t in haystack for t in audience_terms):
            audience = 20.0
    else:
        audience = 10.0  # neutral: no audience constraint specified

    # Usefulness (0-20): has substantive text + at least one metric + a URL.
    usefulness = 0.0
    if record.excerpt and len(record.excerpt) >= 40:
        usefulness += 8.0
    if any(m is not None for m in (record.views, record.likes, record.comments, record.shares)):
        usefulness += 6.0
    if record.source_url:
        usefulness += 6.0

    breakdown = {
        "subject": round(subject, 2),
        "period": round(period, 2),
        "audience": round(audience, 2),
        "usefulness": round(usefulness, 2),
    }
    return round(subject + period + audience + usefulness, 2), breakdown


def dedupe_key(record: Record) -> str:
    """Stable identity: platform content id, else canonical url, else url."""
    if record.platform_content_id:
        return f"{record.platform.value}:{record.platform_content_id}"
    if record.canonical_url:
        return f"url:{record.canonical_url.rstrip('/')}"
    return f"url:{record.source_url.rstrip('/')}"


def dedupe(records: List[Record]) -> Tuple[List[Record], int, List[str]]:
    """Return (unique_records, duplicates_removed, notes)."""
    seen: Dict[str, Record] = {}
    notes: List[str] = []
    removed = 0
    for rec in records:
        key = dedupe_key(rec)
        if key in seen:
            removed += 1
            existing = seen[key]
            # Track reposts without deleting the origin.
            if rec.original_or_repost == "repost" and existing.original_or_repost == "unknown":
                notes.append(f"repost lié à l'original {existing.record_id}")
            continue
        seen[key] = rec
    return list(seen.values()), removed, notes


def cross_platform_duplicates(records: List[Record]) -> List[str]:
    """Detect the same content republished across platforms (same excerpt+author)."""
    groups: Dict[str, List[Record]] = {}
    for r in records:
        if not r.excerpt:
            continue
        sig = (r.excerpt.strip().lower()[:120], (r.author_public_name or "").lower())
        groups.setdefault(str(sig), []).append(r)
    notes: List[str] = []
    for sig, group in groups.items():
        platforms = {g.platform for g in group}
        if len(platforms) > 1:
            notes.append(
                f"contenu republié sur {len(platforms)} plateformes "
                f"({', '.join(sorted(p.value for p in platforms))}) — compté une fois"
            )
    return notes


def qualify_confidence(
    record: Record, independent_origins: int = 1
) -> Tuple[Confidence, str]:
    """Qualitative confidence with a stated reason (SKILL.md §8)."""
    from smra.models import VerificationStatus as VS

    if record.verification_status == VS.VERIFIED_ORIGINAL and independent_origins >= 2:
        return Confidence.HIGH, "preuve directe, corroborée par ≥2 origines indépendantes"
    if record.verification_status == VS.VERIFIED_ORIGINAL:
        return Confidence.HIGH, "preuve directe (original consulté)"
    if record.verification_status == VS.SECONDARY_ONLY:
        return Confidence.MEDIUM, "source directe mais corroboration partielle"
    if record.verification_status == VS.CONTRADICTED:
        return Confidence.LOW, "sources contradictoires"
    if record.verification_status in (VS.DISCOVERY_ONLY, VS.UNVERIFIED):
        return Confidence.LOW, "preuve indirecte ou non vérifiée"
    return Confidence.UNKNOWN, "source inaccessible"


def is_within_period(
    record: Record, period_start: Optional[datetime], period_end: Optional[datetime]
) -> Optional[bool]:
    """None when the date is unknown (never treated as in-window)."""
    if record.published_at is None:
        return None
    if period_start and record.published_at < period_start:
        return False
    if period_end and record.published_at > period_end:
        return False
    return True


def period_bounds(period_days: int, now: Optional[datetime] = None) -> Tuple[datetime, datetime]:
    now = now or datetime.now(timezone.utc)
    from datetime import timedelta

    return now - timedelta(days=period_days), now
