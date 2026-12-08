"""Stage 7 — Verify: build claims, mint evidence, assign confidence (SKILL.md §8–§9)."""

from __future__ import annotations

import hashlib
from typing import List

from smra.models import (
    Claim,
    Confidence,
    Evidence,
    EvidenceKind,
    Mission,
    Record,
    VerificationStatus,
)
from smra.quality import qualify_confidence


def mint_evidence(mission: Mission, records: List[Record]) -> List[Evidence]:
    """Mint evidence artefacts for directly-consulted originals.

    In the offline run no real screenshot exists, so we mint *documentary*
    evidence (URL + excerpt + observation + date) and mark screenshots as a
    declared limitation. Never a fabricated image.
    """
    evidence: List[Evidence] = []
    counter = 0
    for rec in records:
        if rec.verification_status != VerificationStatus.VERIFIED_ORIGINAL:
            continue
        counter += 1
        ev_id = f"EV-{counter:04d}"
        digest = hashlib.sha256(
            f"{rec.source_url}|{rec.excerpt or ''}|{rec.collected_at_utc.isoformat()}".encode()
        ).hexdigest()
        ev = Evidence(
            evidence_id=ev_id,
            mission_id=mission.id,
            kind=EvidenceKind.DOCUMENTARY,
            record_id=rec.record_id,
            platform=rec.platform,
            source_url=rec.source_url,
            method="documentary_record",
            description=(
                f"Observation documentaire : {rec.platform.value} — "
                f"{(rec.excerpt or '')[:120]}"
            ),
            sha256=digest,
            redaction_status="clean",
            verified_readable=True,
            fabrication=False,
        )
        evidence.append(ev)
        rec.evidence_ids.append(ev_id)
        conf, reason = qualify_confidence(rec, independent_origins=1)
        rec.confidence = conf
    if mission.brief.allow_screenshot:
        mission.limits.append(
            "Preuves visuelles : non produites dans ce run (capture navigateur non "
            "exécutée) — preuves documentaires fournies à la place."
        )
    return evidence


def build_claims(mission: Mission, records: List[Record]) -> List[Claim]:
    """Turn the strongest signals into auditable claims with confidence + reason."""
    claims: List[Claim] = []
    by_author: dict[str, List[Record]] = {}
    for r in records:
        by_author.setdefault(r.author_public_name or "inconnu", []).append(r)

    # Claim per notable author (thematic activity).
    idx = 0
    for name, items in sorted(by_author.items(), key=lambda kv: -len(kv[1]))[:5]:
        if name == "inconnu":
            continue
        idx += 1
        origin_count = len({i.platform for i in items})
        conf, reason = qualify_confidence(items[0], independent_origins=origin_count)
        claims.append(
            Claim(
                claim_id=f"claim_{idx:03d}",
                mission_id=mission.id,
                text=f"« {name} » publie de manière récurrente sur le sujet "
                f"({len(items)} contenus retenus).",
                source_record_ids=[i.record_id for i in items],
                independent_origin_count=origin_count,
                confidence=conf,
                confidence_reason=reason,
            )
        )

    # A cross-platform repost claim when detected.
    reposts = [r for r in records if r.original_or_repost == "repost"]
    if reposts:
        claims.append(
            Claim(
                claim_id=f"claim_{idx + 1:03d}",
                mission_id=mission.id,
                text=f"{len(reposts)} republication(s) détectée(s) — comptées une seule fois.",
                source_record_ids=[r.record_id for r in reposts],
                independent_origin_count=1,
                confidence=Confidence.MEDIUM,
                confidence_reason="une même annonce recopiée reste une seule origine",
            )
        )
    return claims
