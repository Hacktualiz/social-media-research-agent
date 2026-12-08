"""Stage 9-10 — Report & Deliver: write the mission workspace and the report.

Every deliverable is written to ``<workspace>/<mission_id>/``. CSV text cells are
neutralised against spreadsheet formula injection; JSON keeps native nulls.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import List

from smra.guardrails import neutralise_csv_cell
from smra.models import MissionResult

DATASET_COLUMNS = [
    "mission_id", "record_id", "platform", "content_type", "platform_content_id",
    "source_url", "canonical_url", "author_public_name", "author_public_url",
    "published_at", "collected_at_utc", "language", "title", "excerpt",
    "hashtags", "query_id", "access_method", "verification_status",
    "views", "likes", "comments", "shares", "metrics_scope",
    "sponsored_status", "original_or_repost",
    "relevance_score", "topic_tags", "sentiment", "confidence", "evidence_ids",
    "limitation_notes",
]


def _record_row(rec) -> dict:
    row = {
        "mission_id": rec.mission_id,
        "record_id": rec.record_id,
        "platform": rec.platform.value,
        "content_type": rec.content_type,
        "platform_content_id": rec.platform_content_id,
        "source_url": rec.source_url,
        "canonical_url": rec.canonical_url,
        "author_public_name": rec.author_public_name,
        "author_public_url": rec.author_public_url,
        "published_at": rec.published_at.isoformat() if rec.published_at else None,
        "collected_at_utc": rec.collected_at_utc.isoformat(),
        "language": rec.language,
        "title": rec.title,
        "excerpt": rec.excerpt,
        "hashtags": " ".join(rec.hashtags),
        "query_id": rec.query_id,
        "access_method": rec.access_method.value,
        "verification_status": rec.verification_status.value,
        "views": rec.views,
        "likes": rec.likes,
        "comments": rec.comments,
        "shares": rec.shares,
        "metrics_scope": rec.metrics_scope,
        "sponsored_status": rec.sponsored_status,
        "original_or_repost": rec.original_or_repost,
        "relevance_score": rec.relevance_score,
        "topic_tags": " ".join(rec.topic_tags),
        "sentiment": rec.sentiment.value if rec.sentiment else None,
        "confidence": rec.confidence.value if rec.confidence else None,
        "evidence_ids": " ".join(rec.evidence_ids),
        "limitation_notes": " | ".join(rec.limitation_notes),
    }
    return {k: neutralise_csv_cell(v) for k, v in row.items()}


def build_report_markdown(result: MissionResult) -> str:
    m = result.mission
    brief = m.brief
    cov = result.coverage
    lines: List[str] = []
    lines.append(f"# Rapport de recherche — {brief.subject}")
    lines.append("")
    lines.append(f"**Mission** : `{m.id}`  |  **Statut** : `{result.final_status.value}`")
    lines.append("")
    lines.append("## Résumé exécutif")
    lines.append(result.status_summary or "—")
    lines.append("")
    lines.append("## Demande, objectifs et périmètre")
    lines.append(f"- Sujet : {brief.subject}")
    lines.append(f"- Objectif : {brief.objective}")
    lines.append(f"- Plateformes : {', '.join(p.value for p in brief.platforms)}")
    lines.append(f"- Période : {brief.period_days} jours  |  Langue : {brief.language}")
    lines.append("")
    lines.append("## Méthodologie et couverture réelle")
    lines.append("| Plateforme | Méthode | Statut | Données |")
    lines.append("|---|---|---|---|")
    for c in cov.platforms:
        lines.append(
            f"| {c.platform.value} | {c.access_method.value} | {c.status.value} | "
            f"{', '.join(c.data_types) or '—'} |"
        )
    lines.append("")
    lines.append(
        f"Requêtes exécutées : {sum(1 for q in cov.queries if q.executed)} / "
        f"{len(cov.queries)}  |  Collectés : {cov.collected}  |  Retenus : {cov.retained}  |  "
        f"Doublons retirés : {cov.duplicates_removed}  |  Hors-sujet : {cov.off_topic_removed}"
    )
    lines.append("")
    lines.append("## Résultats chiffrés (avec dénominateurs)")
    lines.append(f"- Contenus retenus : {cov.retained}")
    lines.append(f"- Auteurs distincts : {len({r.author_public_name for r in result.records if r.author_public_name})}")
    lines.append(f"- Sentiments : {result.analysis.sentiment_counts}")
    lines.append("")
    if result.analysis.themes:
        lines.append("## Thèmes")
        lines.append("| Thème | Contenus | Auteurs | Importance |")
        lines.append("|---|---|---|---|")
        for t in result.analysis.themes:
            lines.append(
                f"| {t.label} | {t.unique_contents} | {t.unique_authors} | {t.strategic_importance} |"
            )
        lines.append("")
    if result.analysis.voice_of_customer:
        lines.append("## Voice of Customer (verbatims)")
        for v in result.analysis.voice_of_customer:
            lines.append(f"> {v}")
        lines.append("")
    if result.analysis.creators:
        lines.append("## Créateurs (score /100)")
        lines.append("| Créateur | Plateforme | Score | Partiel |")
        lines.append("|---|---|---|---|")
        for c in result.analysis.creators:
            lines.append(
                f"| {c.public_name} | {c.platform.value} | {c.total} | "
                f"{'oui' if c.partial else 'non'} |"
            )
        lines.append("")
    if result.claims:
        lines.append("## Affirmations et niveau de confiance")
        for c in result.claims:
            lines.append(
                f"- **{c.claim_id}** ({c.confidence.value}) — {c.text} "
                f"_{c.confidence_reason}_"
            )
        lines.append("")
    if result.evidence:
        lines.append("## Preuves")
        for e in result.evidence:
            lines.append(
                f"- `{e.evidence_id}` [{e.kind.value}] {e.source_url} "
                f"(sha256: {e.sha256[:12]}…)"
            )
        lines.append("")
    lines.append("## Contradictions et incertitudes")
    contradictions = [c for c in result.claims if c.contradictions]
    if contradictions:
        for c in contradictions:
            lines.append(f"- {c.claim_id} : {', '.join(c.contradictions)}")
    else:
        lines.append("- Aucune contradiction majeure détectée dans le corpus retenu.")
    lines.append("")
    lines.append("## Limites et biais")
    for lim in m.limits:
        lines.append(f"- {lim}")
    lines.append("")
    lines.append("## Recommandations et pistes à valider")
    lines.append("- Approfondir les thèmes à forte importance avec des sources primaires.")
    lines.append("- Valider les signaux émergents par une seconde fenêtre temporelle.")
    lines.append("")
    lines.append("## Statut et index des livrables")
    for d in result.deliverables:
        lines.append(f"- `{d}`")
    lines.append("")
    return "\n".join(lines)


def write_deliverables(result: MissionResult, workspace: Path) -> List[str]:
    mission_dir = Path(workspace) / result.mission.id
    mission_dir.mkdir(parents=True, exist_ok=True)
    written: List[str] = []

    def w(name: str, content: str) -> None:
        (mission_dir / name).write_text(content, encoding="utf-8")
        written.append(f"{result.mission.id}/{name}")

    w("mission.md", result.mission.model_dump_json(indent=2))
    w("coverage.json", result.coverage.model_dump_json(indent=2))
    w("claims.json", json.dumps([c.model_dump(mode="json") for c in result.claims], indent=2, ensure_ascii=False))
    w(
        "evidence_manifest.json",
        json.dumps([e.model_dump(mode="json") for e in result.evidence], indent=2, ensure_ascii=False),
    )
    w(
        "sources.json",
        json.dumps(
            [
                {
                    "record_id": r.record_id,
                    "platform": r.platform.value,
                    "url": r.source_url,
                    "author": r.author_public_name,
                    "verification_status": r.verification_status.value,
                }
                for r in result.records
            ],
            indent=2,
            ensure_ascii=False,
        ),
    )
    w(
        "dataset.json",
        json.dumps([r.model_dump(mode="json") for r in result.records], indent=2, ensure_ascii=False),
    )

    # CSV (neutralised against formula injection)
    csv_path = mission_dir / "dataset.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=DATASET_COLUMNS)
        writer.writeheader()
        for rec in result.records:
            writer.writerow(_record_row(rec))
    written.append(f"{result.mission.id}/dataset.csv")

    report_md = build_report_markdown(result)
    result.report_markdown = report_md
    w("report.md", report_md)
    w(
        "mission_status.json",
        json.dumps(
            {
                "mission_id": result.mission.id,
                "final_status": result.final_status.value,
                "summary": result.status_summary,
                "deliverables": written + [f"{result.mission.id}/report.md"],
            },
            indent=2,
            ensure_ascii=False,
        ),
    )
    result.deliverables = [f"{result.mission.id}/{n}" for n in [
        "mission.md", "coverage.json", "dataset.csv", "dataset.json", "sources.json",
        "claims.json", "evidence_manifest.json", "report.md", "mission_status.json",
    ]]
    return written
