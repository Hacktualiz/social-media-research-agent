"""Stage 3 — Construire la stratégie de recherche (SKILL.md §3)."""

from __future__ import annotations

from typing import List

from smra.models import Mission, Platform, SearchQuery

# Angles explored for each subject (SKILL.md §3.2).
ANGLES = {
    "information": "{subject}",
    "tutoriels": "{subject} tutorial",
    "experiences": "{subject} retour expérience",
    "frustrations": "{subject} problème",
    "comparaisons": "{subject} vs alternative",
    "questions": "comment {subject}",
}

# Related expressions that are NOT automatically equivalent to the subject (§3).
RELATED = {
    "vibe coding": ["AI coding", "AI app builder", "création de logiciels avec l'IA"],
}


def build_plan(mission: Mission) -> List[SearchQuery]:
    """Build a platform-balanced query matrix.

    Priority 1: every requested platform gets the full angle set for the primary
    subject, so no platform is starved by the query cap. Priority 2: related
    expressions + user keywords are added round-robin until ``max_queries``.
    """
    brief = mission.brief
    subject = brief.subject.strip()
    platforms: List[Platform] = list(brief.platforms)
    queries: List[SearchQuery] = []
    idx = 0

    def add(platform: Platform, term: str, angle: str) -> bool:
        nonlocal idx
        if idx >= brief.max_queries:
            return False
        idx += 1
        queries.append(
            SearchQuery(
                id=f"q{idx:03d}",
                platform=platform,
                query=ANGLES[angle].format(subject=term),
                angle=angle,
                language=brief.language,
            )
        )
        return True

    # Priority 1 — primary subject, all angles, all platforms.
    for platform in platforms:
        for angle in ANGLES:
            if not add(platform, subject, angle):
                return queries

    # Priority 2 — related expressions + user keywords, round-robin per platform.
    extra_terms = list(brief.extra_keywords) + RELATED.get(subject.lower(), [])
    for term in extra_terms:
        for platform in platforms:
            for angle in ANGLES:
                if not add(platform, term, angle):
                    return queries
    return queries
