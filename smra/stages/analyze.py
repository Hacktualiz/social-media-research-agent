"""Stage 8 — Analyze: themes, sentiment, VOC, creators, engagement (SKILL.md §10)."""

from __future__ import annotations

from typing import List

from smra.analysis import analyse
from smra.models import AnalysisResult, Record


def run_analysis(records: List[Record], cross_platform_notes: List[str]) -> AnalysisResult:
    return analyse(records, cross_platform_notes=cross_platform_notes)
