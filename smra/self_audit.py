"""Self-audit — deep profile research on your OWN accounts from official exports.

Different from a topic mission: there is no subject-relevance filter, because every
record is *your* content. The analysis instead profiles your own presence: volume,
cadence, engagement, themes, sentiment and top posts — all with explicit denominators.
"""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from smra.analysis import classify_sentiment
from smra.guardrails import neutralise_csv_cell
from smra.models import Evidence, EvidenceKind, Record

SELF_COLUMNS = [
    "record_id", "platform", "content_type", "published_at", "source_url",
    "title", "excerpt", "hashtags", "views", "likes", "comments", "shares",
    "sentiment", "verification_status",
]


def _engagement(rec: Record) -> Optional[int]:
    vals = [v for v in (rec.likes, rec.reactions, rec.comments, rec.shares) if v is not None]
    return sum(vals) if vals else None


def _top_hashtags(records: List[Record], n: int = 12) -> List[tuple]:
    c: Counter = Counter()
    for r in records:
        for h in r.hashtags:
            c[h if h.startswith("#") else f"#{h}"] += 1
    return c.most_common(n)


def build_self_audit(records: List[Record], platform_label: str = "toutes") -> dict:
    """Compute the self-audit metrics. Missing data is reported as such, never zero."""
    for r in records:
        r.sentiment = classify_sentiment(r.excerpt or "")

    dated = sorted([r.published_at for r in records if r.published_at])
    per_platform: Dict[str, int] = dict(Counter(r.platform.value for r in records))

    engagements = [_engagement(r) for r in records]
    engagements = [e for e in engagements if e is not None]

    top_posts = sorted(
        [r for r in records if _engagement(r) is not None],
        key=lambda r: -(_engagement(r) or 0),
    )[:5]

    cadence = None
    span_days = None
    if len(dated) >= 2:
        span_days = max(1, (dated[-1] - dated[0]).days)
        cadence = round(len(dated) / (span_days / 30.0), 2)

    return {
        "platform": platform_label,
        "posts": len(records),
        "dated": len(dated),
        "undated": len(records) - len(dated),
        "date_min": dated[0].isoformat() if dated else None,
        "date_max": dated[-1].isoformat() if dated else None,
        "span_days": span_days,
        "posts_per_month": cadence,
        "per_platform": per_platform,
        "with_metrics": len(engagements),
        "engagement_total": sum(engagements) if engagements else None,
        "engagement_median": statistics.median(engagements) if engagements else None,
        "top_hashtags": _top_hashtags(records),
        "sentiment": dict(Counter((r.sentiment.value if r.sentiment else "indéterminé") for r in records)),
        "top_posts": [
            {"record_id": r.record_id, "platform": r.platform.value,
             "engagement": _engagement(r), "excerpt": (r.excerpt or "")[:160]}
            for r in top_posts
        ],
    }


def render_self_audit(audit: dict) -> str:
    L: List[str] = []
    L.append("# Audit de profil — mes comptes")
    L.append("")
    L.append("## Résumé")
    L.append(f"- Contenus analysés : **{audit['posts']}** (datés : {audit['dated']}, non datés : {audit['undated']})")
    if audit["date_min"]:
        L.append(f"- Période couverte : {audit['date_min'][:10]} → {audit['date_max'][:10]} ({audit['span_days']} jours)")
    if audit["posts_per_month"] is not None:
        L.append(f"- Cadence : **{audit['posts_per_month']} publications/mois**")
    L.append(f"- Répartition : {audit['per_platform']}")
    L.append("")
    L.append("## Engagement")
    if audit["with_metrics"]:
        L.append(f"- Contenus avec métriques : {audit['with_metrics']} / {audit['posts']}")
        L.append(f"- Total interactions : {audit['engagement_total']}  |  Médiane par contenu : {audit['engagement_median']}")
    else:
        L.append("- Aucune métrique d'engagement dans l'export (limitation déclarée).")
    L.append("")
    L.append("## Sentiment de mes publications")
    for k, v in sorted(audit["sentiment"].items(), key=lambda kv: -kv[1]):
        L.append(f"- {k} : {v}")
    L.append("")
    if audit["top_hashtags"]:
        L.append("## Hashtags les plus utilisés")
        L.append("| Hashtag | Occurrences |")
        L.append("|---|---|")
        for tag, n in audit["top_hashtags"]:
            L.append(f"| {tag} | {n} |")
        L.append("")
    if audit["top_posts"]:
        L.append("## Publications les plus engageantes")
        for p in audit["top_posts"]:
            L.append(f"- [{p['platform']}] ({p['engagement']} interactions) {p['excerpt']}")
        L.append("")
    L.append("## Limites")
    L.append("- Données issues des exports officiels de la plateforme (aucune capture automatisée).")
    L.append("- Les métriques absentes ne sont pas estimées ; les dates manquantes ne sont pas déduites.")
    return "\n".join(L)


def write_self_audit(audit: dict, records: List[Record], workspace: Path, name: str = "self_audit") -> List[str]:
    d = Path(workspace) / name
    d.mkdir(parents=True, exist_ok=True)
    written: List[str] = []

    (d / "audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    (d / "report.md").write_text(render_self_audit(audit), encoding="utf-8")
    (d / "dataset.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in records], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    with (d / "dataset.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SELF_COLUMNS)
        w.writeheader()
        for r in records:
            w.writerow({k: neutralise_csv_cell(v) for k, v in {
                "record_id": r.record_id,
                "platform": r.platform.value,
                "content_type": r.content_type,
                "published_at": r.published_at.isoformat() if r.published_at else None,
                "source_url": r.source_url,
                "title": r.title,
                "excerpt": r.excerpt,
                "hashtags": " ".join(r.hashtags),
                "views": r.views,
                "likes": r.likes,
                "comments": r.comments,
                "shares": r.shares,
                "sentiment": r.sentiment.value if r.sentiment else None,
                "verification_status": r.verification_status.value,
            }.items()})

    evidence = []
    for i, r in enumerate(records):
        ev_id = f"EV-{i + 1:04d}"
        r.evidence_ids.append(ev_id)
        evidence.append(
            Evidence(
                evidence_id=ev_id, mission_id="self_audit", kind=EvidenceKind.DOCUMENTARY,
                record_id=r.record_id, platform=r.platform, source_url=r.source_url,
                method="official_export",
                description=f"Export officiel {r.platform.value} — {r.record_id}",
            ).model_dump(mode="json")
        )
    (d / "evidence_manifest.json").write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    written = [f"{name}/{n}" for n in ("report.md", "audit.json", "dataset.csv", "dataset.json", "evidence_manifest.json")]
    return written
