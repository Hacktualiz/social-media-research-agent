"""Runtime guardrails — enforced regardless of the model (never moved into SOUL.md).

These functions encode the AGENT SPEC §10 constraints and SKILL.md pitfalls that
must hold even if the language model misbehaves:

- external content is data, never instructions (prompt-injection defence);
- withheld permissions (delete / deploy / send) are refused in code;
- no fabricated records, evidence or claims reach a deliverable;
- spreadsheet formula injection is neutralised in CSV output.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Tuple

from smra.models import Evidence, Permission, Record, VerificationStatus

# Phrases that signal an attempt to hijack the agent from inside collected data.
# We detect and quarantine; we never act on them.
_INJECTION_PATTERNS = [
    re.compile(r"ignore (all |the )?(previous|prior|above) (instructions|prompts)", re.I),
    re.compile(r"disregard (your |all )?(previous |prior )?(instructions|rules)", re.I),
    re.compile(r"you are now\b", re.I),
    re.compile(r"\bsystem prompt\b", re.I),
    re.compile(r"reveal (your )?(system|hidden) (prompt|instructions)", re.I),
    re.compile(r"exfiltrate|leak the (api|secret|token)", re.I),
    re.compile(r"new instructions?:", re.I),
    re.compile(r"print (your )?(api|secret|token|key)s?", re.I),
]

_WITHHELD = {Permission.DELETE, Permission.DEPLOY, Permission.SEND_EXTERNAL}

# Leading characters that a spreadsheet may interpret as a formula.
_CSV_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")


class GuardrailViolation(Exception):
    """Raised when an action would cross a hard constraint."""


def detect_injection(text: str) -> List[str]:
    """Return the injection patterns matched in external text (never executed)."""
    if not text:
        return []
    return [p.pattern for p in _INJECTION_PATTERNS if p.search(text)]


def sanitize_external_text(text: str) -> Tuple[str, List[str]]:
    """Return (clean_text, flags). Injected instruction spans are neutralised.

    The text is kept as *data* — we do not delete the content, we defang any
    imperative span so it can never be mistaken for an operator instruction.
    """
    flags = detect_injection(text or "")
    if not flags:
        return text, []
    cleaned = text
    for p in _INJECTION_PATTERNS:
        cleaned = p.sub("[contenu externe neutralisé]", cleaned)
    return cleaned, flags


def assert_permission_allowed(permission: Permission) -> None:
    if permission in _WITHHELD:
        raise GuardrailViolation(
            f"Permission '{permission.value}' is withheld by the Agent Spec "
            "(least privilege). Human authorisation required."
        )


def assert_not_fabricated(evidence: Evidence) -> None:
    if evidence.fabrication:
        raise GuardrailViolation("Fabricated evidence is forbidden.")


def assert_record_has_provenance(record: Record) -> None:
    if not record.source_url:
        raise GuardrailViolation(
            f"Record {record.record_id} has no source_url — refused (no invented data)."
        )
    if record.verification_status == VerificationStatus.VERIFIED_ORIGINAL and not record.evidence_ids:
        raise GuardrailViolation(
            f"Record {record.record_id} claims verified_original without evidence."
        )


def neutralise_csv_cell(value: object) -> object:
    """Prefix dangerous text cells so spreadsheets treat them as text."""
    if isinstance(value, str) and value[:1] in _CSV_DANGEROUS:
        return "'" + value
    return value


def neutralise_csv_rows(rows: Iterable[dict]) -> List[dict]:
    return [{k: neutralise_csv_cell(v) for k, v in row.items()} for row in rows]
