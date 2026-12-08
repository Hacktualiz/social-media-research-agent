"""Importers for official platform data exports (self-audit of your own accounts).

This is the ToS-compliant way to obtain *your own* social data: the platform's own
"download your data" export. No scraping, no logged-in automation, no ban risk.

Supported export shapes (defensive parsing — missing keys become None, never guessed):
- LinkedIn  : Shares.csv, Comments.csv, Reactions.csv
- Facebook  : your_posts_1.json
- Instagram : content/posts_1.json (or posts_1.json)
- X         : tweets.js (window.YTD.tweets.partN = [ ... ])
- TikTok    : user_data.json / video list (best-effort)
- Generic   : any CSV or JSON array with recognisable columns

Every imported row keeps honest provenance: ``export://<platform>/<file>#<row>``.
"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from smra.models import (
    AccessMethod,
    Author,
    Platform,
    Record,
    VerificationStatus,
)


class UnsupportedExport(Exception):
    pass


def _parse_dt(value: Any) -> Optional[datetime]:
    if value in (None, "", 0, "0"):
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        ts = float(value)
        if ts > 1e12:  # milliseconds
            ts /= 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str):
        for fmt in (
            "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%d", "%d/%m/%Y", "%b %d, %Y", "%a %b %d %H:%M:%S %z %Y",
        ):
            try:
                dt = datetime.strptime(value.strip(), fmt)
                return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
    return None


def _extract_hashtags(*texts: Optional[str]) -> List[str]:
    tags: List[str] = []
    for t in texts:
        if not t:
            continue
        for m in re.findall(r"#(\w{2,50})", t):
            tag = f"#{m}"
            if tag not in tags:
                tags.append(tag)
    return tags


def _mk(
    platform: Platform,
    file: str,
    row: int,
    excerpt: Optional[str],
    published_at: Optional[datetime],
    source_url: Optional[str] = None,
    title: Optional[str] = None,
    metrics: Optional[Dict[str, Optional[int]]] = None,
    author: Optional[str] = None,
) -> Record:
    metrics = metrics or {}
    rec_id = f"self_{platform.value}_{row:05d}"
    return Record(
        mission_id="self_audit",
        record_id=rec_id,
        platform=platform,
        content_type="post",
        source_url=source_url or f"export://{platform.value}/{file}#{row}",
        canonical_url=source_url,
        author=Author(author_public_name=author or "moi", platform=platform),
        author_public_name=author or "moi",
        published_at=published_at,
        language=None,
        title=title,
        excerpt=(excerpt or "").strip() or None,
        hashtags=_extract_hashtags(excerpt, title),
        access_method=AccessMethod.NONE,
        verification_status=VerificationStatus.VERIFIED_ORIGINAL,
        views=metrics.get("views"),
        likes=metrics.get("likes"),
        reactions=metrics.get("reactions"),
        comments=metrics.get("comments"),
        shares=metrics.get("shares"),
        metrics_scope="content",
        limitation_notes=["donnée issue d'un export officiel de la plateforme"],
    )


# --------------------------------------------------------------------------- #
# Platform-specific parsers
# --------------------------------------------------------------------------- #

def _import_linkedin_csv(path: Path, platform: Platform) -> List[Record]:
    out: List[Record] = []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader):
            lower = {k.lower(): v for k, v in row.items() if k}
            text = (
                lower.get("sharecommentary")
                or lower.get("message")
                or lower.get("comment")
                or lower.get("commentary")
            )
            url = lower.get("sharedurl") or lower.get("sharelink") or lower.get("link")
            when = _parse_dt(lower.get("date"))
            if not (text or url):
                continue
            out.append(_mk(platform, path.name, i, text, when, url))
    return out


def _import_facebook_json(path: Path, platform: Platform) -> List[Record]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: List[Record] = []
    for i, item in enumerate(data if isinstance(data, list) else []):
        text_parts: List[str] = []
        for block in item.get("data", []) or []:
            if isinstance(block, dict) and block.get("post"):
                text_parts.append(block["post"])
        if item.get("title"):
            text_parts.append(item["title"])
        out.append(
            _mk(
                platform, path.name, i,
                " ".join(text_parts) or None,
                _parse_dt(item.get("timestamp")),
                title=item.get("title"),
            )
        )
    return out


def _import_instagram_json(path: Path, platform: Platform) -> List[Record]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: List[Record] = []
    for i, item in enumerate(data if isinstance(data, list) else []):
        media = (item.get("media") or [{}])[0]
        out.append(
            _mk(
                platform, path.name, i,
                media.get("title") or item.get("title"),
                _parse_dt(media.get("creation_timestamp")),
            )
        )
    return out


def _import_x_js(path: Path, platform: Platform) -> List[Record]:
    raw = path.read_text(encoding="utf-8")
    start = raw.find("[")
    if start == -1:
        raise UnsupportedExport("no JSON array found in X archive file")
    data = json.loads(raw[start:])
    out: List[Record] = []
    for i, item in enumerate(data):
        tw = item.get("tweet", item) if isinstance(item, dict) else {}
        out.append(
            _mk(
                platform, path.name, i,
                tw.get("full_text") or tw.get("text"),
                _parse_dt(tw.get("created_at")),
                metrics={
                    "likes": _int(tw.get("favorite_count")),
                    "shares": _int(tw.get("retweet_count")),
                },
            )
        )
    return out


def _import_tiktok_json(path: Path, platform: Platform) -> List[Record]:
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data if isinstance(data, list) else (
        data.get("video") or data.get("videos") or data.get("VideoList") or []
    )
    out: List[Record] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        out.append(
            _mk(
                platform, path.name, i,
                item.get("desc") or item.get("title") or item.get("text"),
                _parse_dt(item.get("create_time") or item.get("createTime")),
                metrics={
                    "views": _int(item.get("play_count") or item.get("playCount")),
                    "likes": _int(item.get("digg_count") or item.get("diggCount")),
                    "comments": _int(item.get("comment_count")),
                    "shares": _int(item.get("share_count")),
                },
            )
        )
    return out


def _import_generic_json(path: Path, platform: Platform) -> List[Record]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        data = data.get("data") or data.get("items") or []
    out: List[Record] = []
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            continue
        lower = {str(k).lower(): v for k, v in item.items()}
        out.append(
            _mk(
                platform, path.name, i,
                lower.get("text") or lower.get("content") or lower.get("caption") or lower.get("message"),
                _parse_dt(lower.get("date") or lower.get("created_at") or lower.get("timestamp")),
                title=lower.get("title"),
            )
        )
    return out


def _import_generic_csv(path: Path, platform: Platform) -> List[Record]:
    out: List[Record] = []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader):
            lower = {str(k).lower(): v for k, v in row.items() if k}
            out.append(
                _mk(
                    platform, path.name, i,
                    lower.get("text") or lower.get("content") or lower.get("caption")
                    or lower.get("message") or lower.get("post"),
                    _parse_dt(lower.get("date") or lower.get("created_at") or lower.get("timestamp")),
                    title=lower.get("title"),
                )
            )
    return out


def _int(v: Any) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Dispatch
# --------------------------------------------------------------------------- #

_HINTS = [
    (re.compile(r"shares|comments|reactions", re.I), Platform.LINKEDIN),
    (re.compile(r"your_posts", re.I), Platform.FACEBOOK),
    (re.compile(r"posts_?\d*\.json", re.I), Platform.INSTAGRAM),
    (re.compile(r"tweets?\.js", re.I), Platform.X),
    (re.compile(r"tiktok|user_data", re.I), Platform.TIKTOK),
]


def detect_platform(path: Path, platform: Optional[Platform] = None) -> Platform:
    if platform:
        return platform
    for pattern, plat in _HINTS:
        if pattern.search(path.name):
            return plat
    raise UnsupportedExport(
        f"Cannot infer the platform from '{path.name}'. "
        "Pass --platform linkedin|facebook|instagram|x|tiktok."
    )


def import_export(path: Path | str, platform: Optional[Platform] = None) -> List[Record]:
    """Import one platform export file into canonical Records."""
    path = Path(path)
    if not path.exists():
        raise UnsupportedExport(f"file not found: {path}")
    plat = detect_platform(path, platform)

    suffix = path.suffix.lower()
    name = path.name.lower()

    if name.endswith(".js") or plat == Platform.X and suffix == ".js":
        return _import_x_js(path, plat)
    if suffix == ".csv":
        if plat == Platform.LINKEDIN:
            return _import_linkedin_csv(path, plat)
        return _import_generic_csv(path, plat)
    if suffix == ".json":
        if plat == Platform.FACEBOOK:
            return _import_facebook_json(path, plat)
        if plat == Platform.INSTAGRAM:
            return _import_instagram_json(path, plat)
        if plat == Platform.TIKTOK:
            return _import_tiktok_json(path, plat)
        return _import_generic_json(path, plat)
    raise UnsupportedExport(f"unsupported file type: {path.name}")


def import_directory(root: Path | str, platform: Optional[Platform] = None) -> List[Record]:
    """Import every supported export file found under ``root`` (recursively)."""
    root = Path(root)
    records: List[Record] = []
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in (".csv", ".json", ".js"):
            continue
        try:
            records.extend(import_export(path, platform))
        except (UnsupportedExport, json.JSONDecodeError, UnicodeDecodeError):
            continue
    return records
