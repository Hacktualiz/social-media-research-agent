"""Tests for official-export importers and the self-audit pipeline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from smra.importers import (
    UnsupportedExport,
    detect_platform,
    import_directory,
    import_export,
)
from smra.models import Platform, VerificationStatus
from smra.self_audit import build_self_audit, render_self_audit, write_self_audit

SAMPLES = Path(__file__).resolve().parent.parent / "examples" / "sample_exports"


# --------------------------------------------------------------------------- #
# Detection
# --------------------------------------------------------------------------- #

def test_detect_platform_from_filename():
    assert detect_platform(SAMPLES / "Shares.csv") == Platform.LINKEDIN
    assert detect_platform(SAMPLES / "your_posts_1.json") == Platform.FACEBOOK
    assert detect_platform(SAMPLES / "posts_1.json") == Platform.INSTAGRAM
    assert detect_platform(SAMPLES / "tweets.js") == Platform.X
    assert detect_platform(SAMPLES / "user_data.json") == Platform.TIKTOK


def test_detect_platform_explicit_override():
    assert detect_platform(SAMPLES / "unknown_export.json", Platform.REDDIT) == Platform.REDDIT


def test_detect_platform_unsupported(tmp_path):
    p = tmp_path / "mystery.dat"
    p.write_text("x", encoding="utf-8")
    with pytest.raises(UnsupportedExport):
        detect_platform(p)


# --------------------------------------------------------------------------- #
# Per-platform parsing
# --------------------------------------------------------------------------- #

def test_import_linkedin_csv():
    recs = import_export(SAMPLES / "Shares.csv")
    assert len(recs) == 3
    assert all(r.platform == Platform.LINKEDIN for r in recs)
    assert recs[0].published_at is not None
    assert "vibe coding" in (recs[0].excerpt or "")
    assert recs[0].verification_status == VerificationStatus.VERIFIED_ORIGINAL


def test_import_facebook_json():
    recs = import_export(SAMPLES / "your_posts_1.json")
    assert len(recs) == 2
    assert all(r.platform == Platform.FACEBOOK for r in recs)
    assert "atelier vibe coding" in (recs[0].excerpt or "")


def test_import_instagram_json():
    recs = import_export(SAMPLES / "posts_1.json")
    assert len(recs) == 2
    assert all(r.platform == Platform.INSTAGRAM for r in recs)
    assert recs[0].published_at is not None


def test_import_x_js():
    recs = import_export(SAMPLES / "tweets.js")
    assert len(recs) == 2
    assert all(r.platform == Platform.X for r in recs)
    assert recs[0].likes == 89 and recs[0].shares == 12
    assert "vibe coding" in (recs[0].excerpt or "")


def test_import_tiktok_json():
    recs = import_export(SAMPLES / "user_data.json")
    assert len(recs) == 1
    assert recs[0].platform == Platform.TIKTOK
    assert recs[0].views == 890000 and recs[0].likes == 45000


def test_import_provenance_is_honest():
    # LinkedIn exports carry a real permalink; generic exports fall back to export://
    recs = import_export(SAMPLES / "Shares.csv")
    assert recs[0].source_url.startswith("https://www.linkedin.com")

    import tempfile

    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "mystery.csv"
        p.write_text("date,text\n2026-01-02,no link here\n", encoding="utf-8")
        generic = import_export(p, Platform.REDDIT)
        assert generic[0].source_url.startswith("export://reddit/mystery.csv#")


def test_import_missing_file():
    with pytest.raises(UnsupportedExport):
        import_export(SAMPLES / "does_not_exist.csv")


def test_import_directory_aggregates():
    recs = import_directory(SAMPLES)
    platforms = {r.platform for r in recs}
    assert {Platform.LINKEDIN, Platform.FACEBOOK, Platform.INSTAGRAM, Platform.X, Platform.TIKTOK} <= platforms
    assert len(recs) == 3 + 2 + 2 + 2 + 1


def test_import_generic_csv(tmp_path):
    p = tmp_path / "mystery.csv"
    p.write_text("date,text\n2026-01-02,hello world\n", encoding="utf-8")
    recs = import_export(p, Platform.REDDIT)
    assert len(recs) == 1 and recs[0].excerpt == "hello world"


def test_import_malformed_json_is_skipped(tmp_path):
    p = tmp_path / "your_posts_1.json"
    p.write_text("{ not valid json", encoding="utf-8")
    # import_directory swallows bad files
    assert import_directory(tmp_path) == []


# --------------------------------------------------------------------------- #
# Self-audit
# --------------------------------------------------------------------------- #

def test_self_audit_metrics():
    recs = import_directory(SAMPLES)
    audit = build_self_audit(recs)
    assert audit["posts"] == 10
    assert audit["dated"] == 10
    assert audit["per_platform"]["linkedin"] == 3
    assert audit["engagement_median"] is not None
    assert audit["top_hashtags"]


def test_self_audit_sentiment_and_cadence():
    recs = import_export(SAMPLES / "Shares.csv")
    audit = build_self_audit(recs)
    assert sum(audit["sentiment"].values()) == 3
    assert audit["posts_per_month"] is not None


def test_self_audit_handles_undated():
    recs = import_export(SAMPLES / "Shares.csv")
    for r in recs:
        r.published_at = None
    audit = build_self_audit(recs)
    assert audit["dated"] == 0 and audit["undated"] == 3
    assert audit["posts_per_month"] is None


def test_self_audit_report_renders():
    recs = import_directory(SAMPLES)
    md = render_self_audit(build_self_audit(recs))
    assert "# Audit de profil" in md
    assert "Cadence" in md
    assert "Limites" in md


def test_write_self_audit_files(tmp_path):
    recs = import_directory(SAMPLES)
    audit = build_self_audit(recs)
    written = write_self_audit(audit, recs, tmp_path)
    for name in ("report.md", "audit.json", "dataset.csv", "dataset.json", "evidence_manifest.json"):
        assert (tmp_path / "self_audit" / name).exists()
    # evidence minted per record
    ev = json.loads((tmp_path / "self_audit" / "evidence_manifest.json").read_text(encoding="utf-8"))
    assert len(ev) == len(recs)
    assert all(r.evidence_ids for r in recs)


def test_self_audit_csv_neutralised(tmp_path):
    recs = import_export(SAMPLES / "Shares.csv")
    recs[0].excerpt = "=SUM(A1:A9)"
    write_self_audit(build_self_audit(recs), recs, tmp_path)
    csv_text = (tmp_path / "self_audit" / "dataset.csv").read_text(encoding="utf-8")
    assert "'=SUM(A1:A9)" in csv_text
