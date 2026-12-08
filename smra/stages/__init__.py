"""Stage package for the SMRA pipeline."""

from smra.stages import analyze, collect, explore, frame, plan, preflight, process, report, verify

__all__ = [
    "frame", "preflight", "plan", "explore", "collect", "process",
    "verify", "analyze", "report",
]
