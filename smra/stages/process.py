"""Stage 6 — Process: dedupe, relevance scoring, sentiment tagging (SKILL.md §6–§7)."""

from __future__ import annotations

from datetime import datetime
from typing import List, Tuple

from smra.analysis import classify_sentiment
from smra.models import Mission, Record
from smra.quality import (
    cross_platform_duplicates,
    dedupe,
    period_bounds,
    relevance_score,
)


def process_records(
    mission: Mission, records: List[Record]
) -> Tuple[List[Record], int, int, List[str], int]:
    """Return (retained, duplicates_removed, off_topic_removed, notes, collected)."""
    collected = len(records)
    unique, dupes_removed, notes = dedupe(records)
    notes.extend(cross_platform_duplicates(unique))

    start, end = period_bounds(mission.brief.period_days)
    subject_terms = mission.brief.subject.lower().split()
    subject_terms += [k.lower() for k in mission.brief.extra_keywords]
    audience_terms = (mission.brief.audience or "").lower().split()

    retained: List[Record] = []
    off_topic = 0
    for rec in unique:
        score, _ = relevance_score(
            rec,
            subject_terms=subject_terms,
            period_start=start,
            period_end=end,
            audience_terms=audience_terms,
        )
        rec.relevance_score = score
        rec.sentiment = classify_sentiment(rec.excerpt or "", target=mission.brief.subject)
        rec.sentiment_target = mission.brief.subject
        rec.topic_tags = [h.lstrip("#") for h in rec.hashtags][:2] or ["(non classé)"]
        if score < mission.brief.relevance_threshold:
            off_topic += 1
            continue
        retained.append(rec)

    return retained, dupes_removed, off_topic, notes, collected
