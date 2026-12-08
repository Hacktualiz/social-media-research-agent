"""Master orchestrator — the 10-step SMRA workflow (AGENT SPEC §9).

Understand → Plan → Explore → Collect → Process → Verify → Analyze → Evaluate →
Report → Store & Deliver. Deterministic end to end; the final status is derived
from what was actually achieved, never asserted.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Callable, List, Optional

from smra.collectors import get_collector
from smra.config import settings
from smra.guardrails import assert_record_has_provenance
from smra.models import (
    CoverageReport,
    CoverageStatus,
    Mission,
    MissionBrief,
    MissionResult,
    MissionState,
    utcnow,
)
from smra.stages import analyze, collect, explore, frame, plan, preflight, process, report, verify


class ResearchOrchestrator:
    def __init__(self, provider: Optional[str] = None) -> None:
        self.provider = provider or settings.research_provider
        self.collector = get_collector(self.provider)

    def new_mission(self, brief: MissionBrief) -> Mission:
        return Mission(id=f"msn_{uuid.uuid4().hex[:10]}", brief=brief)

    async def execute(
        self,
        mission: Mission,
        workspace: Optional[Path] = None,
        event_callback: Optional[Callable[[str, str], None]] = None,
    ) -> MissionResult:
        def emit(stage: str, msg: str) -> None:
            if event_callback:
                event_callback(stage, msg)

        mission.state = MissionState.FRAMING
        mission.started_at = utcnow()
        emit("frame", "Cadrage de la mission et hypothèses explicites")
        frame.frame_mission(mission)

        # 2. PREFLIGHT
        mission.state = MissionState.PREFLIGHT
        emit("preflight", "Vérification des moyens réels par plateforme")
        coverage = preflight.run_preflight(mission, self.collector)

        reachable = [
            c for c in coverage
            if c.status in (CoverageStatus.AVAILABLE, CoverageStatus.LIMITED)
        ]

        # 3. PLAN
        mission.state = MissionState.PLANNING
        emit("plan", "Construction de la stratégie de recherche")
        queries = plan.build_plan(mission)
        # Only plan for reachable platforms.
        queries = [q for q in queries if q.platform in {c.platform for c in reachable}]

        # 4. EXPLORE
        mission.state = MissionState.EXPLORING
        emit("explore", f"Exécution de {len(queries)} requêtes")
        raw = explore.run_queries(queries, self.collector)

        # 5. COLLECT
        mission.state = MissionState.COLLECTING
        emit("collect", f"Normalisation de {len(raw)} résultats")
        records = collect.normalise(raw, mission.id)

        # 6. PROCESS
        mission.state = MissionState.PROCESSING
        emit("process", "Déduplication, pertinence, sentiment")
        retained, dupes, off_topic, notes, collected = process.process_records(mission, records)

        # 7. VERIFY
        mission.state = MissionState.VERIFYING
        emit("verify", "Preuves, affirmations et niveau de confiance")
        evidence = verify.mint_evidence(mission, retained)
        for rec in retained:
            assert_record_has_provenance(rec)
        claims = verify.build_claims(mission, retained)

        # 8. ANALYZE
        mission.state = MissionState.ANALYZING
        emit("analyze", "Analyse sociale (thèmes, VOC, créateurs, engagement)")
        analysis = analyze.run_analysis(retained, notes)

        coverage_report = CoverageReport(
            mission_id=mission.id,
            platforms=coverage,
            queries=queries,
            collected=collected,
            retained=len(retained),
            duplicates_removed=dupes,
            off_topic_removed=off_topic,
        )

        result = MissionResult(
            mission=mission,
            coverage=coverage_report,
            records=retained,
            claims=claims,
            evidence=evidence,
            analysis=analysis,
        )

        # 9. REPORT + 10. STORE & DELIVER
        mission.state = MissionState.REPORTING
        emit("report", "Génération des livrables")
        final_status, summary = self._evaluate(mission, coverage, retained)
        result.final_status = final_status
        result.status_summary = summary

        if workspace is None:
            workspace = settings.workspace_dir
        if mission.brief.allow_retention:
            report.write_deliverables(result, Path(workspace))

        mission.state = final_status
        mission.finished_at = utcnow()
        emit("completed", f"Statut final : {final_status.value}")
        return result

    # ------------------------------------------------------------------
    @staticmethod
    def _evaluate(mission, coverage, retained) -> tuple[MissionState, str]:
        usable = [c for c in coverage if c.status in (CoverageStatus.AVAILABLE, CoverageStatus.LIMITED)]
        blocked = [c for c in coverage if c.status in (CoverageStatus.UNAVAILABLE, CoverageStatus.WAITING_FOR_HUMAN)]

        if not retained:
            if any(c.status == CoverageStatus.WAITING_FOR_HUMAN for c in coverage):
                return (
                    MissionState.WAITING_FOR_HUMAN,
                    "Aucune voie autorisée n'a produit de résultat ; une connexion "
                    "humaine est nécessaire (voir Human Gates).",
                )
            if not usable:
                return (
                    MissionState.BLOCKED,
                    "Aucune plateforme autorisée accessible — mission impossible en l'état.",
                )
            return (
                MissionState.FAILED,
                "Aucun contenu pertinent retenu malgré des plateformes accessibles.",
            )

        if blocked:
            return (
                MissionState.PARTIAL,
                f"Résultats utiles obtenus sur {len(usable)} plateforme(s), mais "
                f"{len(blocked)} plateforme(s) indisponible(s) ou en attente d'un humain.",
            )

        return (
            MissionState.SUCCESS,
            f"Mission accomplie : {len(retained)} contenus retenus, preuves et sources "
            "associées, limites documentées.",
        )
