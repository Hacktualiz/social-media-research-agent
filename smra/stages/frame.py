"""Stage 1 — Cadrer la mission (frame): explicit assumptions and limits."""

from __future__ import annotations

from typing import List, Tuple

from smra.models import Mission, Platform

DEFAULT_ASSUMPTIONS = {
    "period": "Période par défaut de {days} jours (aucune période précisée).",
    "language": "Langue par défaut : {lang} + synonymes pertinents.",
    "platform": "Plateforme par défaut : LinkedIn (aucune plateforme précisée).",
    "geography": "Aucune restriction géographique implicite n'est appliquée.",
    "budget": "Budget payant supposé nul (aucune dépense engagée sans autorisation).",
}


def frame_mission(mission: Mission) -> Tuple[List[str], List[str]]:
    """Populate mission.assumptions / mission.limits and return them."""
    brief = mission.brief
    assumptions: List[str] = []
    limits: List[str] = []

    if not brief.platforms:
        brief.platforms = [Platform.LINKEDIN]
    if brief.period_days <= 0:
        brief.period_days = 30
        assumptions.append(DEFAULT_ASSUMPTIONS["period"].format(days=30))

    assumptions.append(
        f"Périmètre : {', '.join(p.value for p in brief.platforms)} sur "
        f"{brief.period_days} jours, langue {brief.language}."
    )
    if not brief.geography:
        assumptions.append(DEFAULT_ASSUMPTIONS["geography"])
    if brief.cost_budget <= 0:
        assumptions.append(DEFAULT_ASSUMPTIONS["budget"])

    limits.append(
        "Un échantillon de publications n'est pas représentatif de l'ensemble "
        "d'une population."
    )
    limits.append(
        "Les métriques observées sont datées et peuvent évoluer ; elles sont "
        "nullables et jamais estimées comme des faits."
    )
    if not brief.allow_screenshot:
        limits.append("Capture d'écran désactivée : preuves visuelles non produites.")

    mission.assumptions = assumptions
    mission.limits = limits
    return assumptions, limits
