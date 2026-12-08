"""Stage 2 — Preflight: verify the *real* means per platform (SKILL.md §2)."""

from __future__ import annotations

from typing import List

from smra.collectors.base import Collector
from smra.models import (
    CoverageStatus,
    HumanGate,
    HumanGateReason,
    Mission,
    PlatformCoverage,
)


def run_preflight(mission: Mission, collector: Collector) -> List[PlatformCoverage]:
    """Build the coverage matrix and raise Human Gates for blocked platforms."""
    coverage: List[PlatformCoverage] = []
    for platform in mission.brief.platforms:
        cov = collector.preflight(platform)
        coverage.append(cov)
        if cov.status == CoverageStatus.WAITING_FOR_HUMAN:
            mission.human_gates.append(
                HumanGate(
                    reason=HumanGateReason.NEW_PLATFORM,
                    detail=f"{platform.value} : {cov.note}",
                    action_needed=(
                        f"Connecter {platform.value} dans un flux sécurisé "
                        "(aucun mot de passe/OTP/token saisi dans le chat)."
                    ),
                )
            )
    return coverage
