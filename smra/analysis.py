"""Social analysis modules (SKILL.md §10) — deterministic, corpus-size aware.

Each module is applied only when the mission and corpus justify it. Counts always
carry a denominator; missing metrics stay ``None`` and yield ``rate=None``.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List, Optional

from smra.models import (
    AnalysisResult,
    CreatorProfile,
    EngagementMetric,
    Record,
    Sentiment,
    Theme,
)

# --- Lexicons (FR + EN). Deterministic, auditable. -------------------------

_POSITIVE = {
    "excellent", "great", "amazing", "love", "awesome", "génial", "super",
    "parfait", "j'adore", "recommande", "utile", "efficace", "top", "brillant",
    "impressionnant", "gagne", "améliore",
}
_NEGATIVE = {
    "bad", "terrible", "hate", "bug", "broken", "worst", "nul", "mauvais",
    "problème", "lent", "cher", "déçu", "buggé", "échec", "frustrant",
    "compliqué", "déteste", "inutile",
}
_NEGATORS = {"ne", "pas", "jamais", "plus", "no", "not", "never", "aucun"}


def classify_sentiment(text: str, target: Optional[str] = None) -> Sentiment:
    """Sentiment toward an explicit target. Neutral/mixed are first-class."""
    if not text:
        return Sentiment.UNDETERMINED
    tokens = [t.strip(".,!?;:\"'()[]").lower() for t in text.split()]
    pos = neg = 0
    for i, tok in enumerate(tokens):
        negated = i > 0 and tokens[i - 1] in _NEGATORS
        if tok in _POSITIVE:
            (neg if negated else pos)  # noqa: B018 - negation flips polarity
            if negated:
                neg += 1
            else:
                pos += 1
        elif tok in _NEGATIVE:
            if negated:
                pos += 1
            else:
                neg += 1
    if pos and neg:
        return Sentiment.MIXED
    if pos:
        return Sentiment.POSITIVE
    if neg:
        return Sentiment.NEGATIVE
    return Sentiment.NEUTRAL


def build_themes(records: List[Record], taxonomy: Optional[Dict[str, List[str]]] = None) -> List[Theme]:
    """Themes from explicit topic tags; falls back to top keywords."""
    taxonomy = taxonomy or {}
    buckets: Dict[str, List[Record]] = {}
    for r in records:
        tags = r.topic_tags or ([t for t in r.keywords[:1]])
        for tag in tags or ["(non classé)"]:
            buckets.setdefault(tag, []).append(r)

    themes: List[Theme] = []
    for label, items in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
        authors = {(i.platform, i.author_public_name) for i in items if i.author_public_name}
        quotes = [i.excerpt for i in items if i.excerpt][:3]
        themes.append(
            Theme(
                label=label,
                unique_contents=len(items),
                unique_authors=len(authors),
                representative_quotes=quotes,
                strategic_importance="élevée" if len(items) >= max(3, len(records) // 3) else "moyenne",
            )
        )
    return themes


def sentiment_breakdown(records: List[Record]) -> Dict[str, int]:
    counts = Counter((r.sentiment or Sentiment.UNDETERMINED).value for r in records)
    return dict(counts)


def voice_of_customer(records: List[Record], max_items: int = 8) -> List[str]:
    """Needs / objections / questions actually expressed (separated from interpretation)."""
    voc: List[str] = []
    markers = ("?", "besoin", "je veux", "j'aimerais", "impossible", "problème",
               "comment", "need", "how", "wish", "can't", "cannot", "bug")
    for r in records:
        text = (r.excerpt or "")
        low = text.lower()
        if any(m in low for m in markers) and text:
            voc.append(text.strip()[:280])
        if len(voc) >= max_items:
            break
    return voc


def score_creator(
    records: List[Record],
    platform_records: List[Record],
    now: Optional[datetime] = None,
) -> CreatorProfile:
    """Creator score /100: relevance 40, regularity 25, recency 15, engagement 20.

    A criterion that cannot be computed marks the profile ``partial``.
    """
    now = now or datetime.now(timezone.utc)
    first = records[0]
    name = first.author_public_name or "inconnu"

    # Thematic relevance (0-40): share of the author's content that is on-topic.
    on_topic = sum(1 for r in records if (r.relevance_score or 0) >= 50)
    thematic_relevance = 40.0 * (on_topic / len(records)) if records else 0.0

    # Regularity (0-25): number of distinct publications, capped.
    thematic_regularity = 25.0 * min(1.0, len(records) / 5)

    # Recency (0-15): based on most recent dated publication.
    dated = [r.published_at for r in records if r.published_at]
    if dated:
        days = (now - max(dated)).days
        recency = 15.0 if days <= 30 else 10.0 if days <= 90 else 5.0
    else:
        recency = 0.0

    # Engagement (0-20): comparable interaction totals, median-based, nullable.
    engagements = [
        sum(v for v in (r.likes, r.reactions, r.comments, r.shares) if v is not None)
        for r in records
        if any(v is not None for v in (r.likes, r.reactions, r.comments, r.shares))
    ]
    if engagements:
        engagements.sort()
        median = engagements[len(engagements) // 2]
        engagement = 20.0 * min(1.0, median / 500)
    else:
        engagement = 0.0

    partial = not dated or not engagements
    note = "" if not partial else "couverture partielle : " + ", ".join(
        filter(None, ["dates indisponibles" if not dated else "", "métriques absentes" if not engagements else ""])
    )
    return CreatorProfile(
        platform=first.platform,
        public_name=name,
        public_url=first.author_public_url,
        thematic_relevance=round(thematic_relevance, 2),
        thematic_regularity=round(thematic_regularity, 2),
        recency=round(recency, 2),
        engagement=round(engagement, 2),
        partial=partial,
        coverage_note=note,
    )


def engagement_metric(record: Record) -> EngagementMetric:
    """Interactions / views or / followers. Null denominator -> rate None."""
    interactions = sum(
        v for v in (record.likes, record.reactions, record.comments, record.shares)
        if v is not None
    )
    if record.views:
        return EngagementMetric(
            record_id=record.record_id,
            formula="interactions / vues × 100",
            numerator=interactions,
            denominator=record.views,
            rate=round(100.0 * interactions / record.views, 3),
            scope="content",
        )
    if record.author and record.author.followers:
        return EngagementMetric(
            record_id=record.record_id,
            formula="interactions / abonnés × 100",
            numerator=interactions,
            denominator=record.author.followers,
            rate=round(100.0 * interactions / record.author.followers, 3),
            scope="account",
            note="dénominateur au niveau du compte, pas du contenu",
        )
    return EngagementMetric(
        record_id=record.record_id,
        formula="indisponible",
        numerator=interactions,
        denominator=None,
        rate=None,
        note="aucun dénominateur non nul disponible",
    )


def analyse(
    records: List[Record],
    cross_platform_notes: Optional[List[str]] = None,
    now: Optional[datetime] = None,
) -> AnalysisResult:
    by_author: Dict[str, List[Record]] = {}
    for r in records:
        by_author.setdefault(r.author_public_name or "inconnu", []).append(r)

    creators = [
        score_creator(rs, records, now)
        for name, rs in by_author.items()
        if name != "inconnu"
    ]
    creators.sort(key=lambda c: -c.total)

    return AnalysisResult(
        themes=build_themes(records),
        sentiment_counts=sentiment_breakdown(records),
        voice_of_customer=voice_of_customer(records),
        creators=creators[:10],
        engagement=[engagement_metric(r) for r in records[:50]],
        cross_platform_notes=cross_platform_notes or [],
    )
