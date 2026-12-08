"""Persistence — one Repository protocol, two backends (SQLite dev/test, Supabase prod).

All mission results are serialised as JSON documents keyed by mission id, plus an
append-only audit log. SQLite cannot bind dict/list, so JSON columns are dumped on
write and parsed on read.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Protocol

from smra.models import MissionResult, utcnow


class Repository(Protocol):
    def save_mission(self, result: MissionResult) -> None: ...
    def get_mission(self, mission_id: str) -> Optional[MissionResult]: ...
    def list_missions(self) -> List[MissionResult]: ...
    def audit(self, action: str, entity: str, entity_id: str, meta: dict) -> None: ...
    def audit_entries(self, limit: int = 100) -> List[dict]: ...


class InMemoryRepository:
    def __init__(self) -> None:
        self._missions: Dict[str, MissionResult] = {}
        self._audit: List[dict] = []

    def save_mission(self, result: MissionResult) -> None:
        self._missions[result.mission.id] = result

    def get_mission(self, mission_id: str) -> Optional[MissionResult]:
        return self._missions.get(mission_id)

    def list_missions(self) -> List[MissionResult]:
        return sorted(
            self._missions.values(),
            key=lambda m: m.mission.created_at,
            reverse=True,
        )

    def audit(self, action: str, entity: str, entity_id: str, meta: dict) -> None:
        self._audit.append(
            {
                "action": action,
                "entity": entity,
                "entity_id": entity_id,
                "meta": meta,
                "created_at": utcnow().isoformat(),
            }
        )

    def audit_entries(self, limit: int = 100) -> List[dict]:
        return self._audit[-limit:][::-1]


class SQLiteRepository:
    def __init__(self, path: Path | str = ":memory:") -> None:
        self.path = str(path)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS missions (
                id TEXT PRIMARY KEY,
                subject TEXT,
                state TEXT,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                entity TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                meta TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def save_mission(self, result: MissionResult) -> None:
        now = utcnow().isoformat()
        self._conn.execute(
            """INSERT INTO missions (id, subject, state, payload, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                 state=excluded.state, payload=excluded.payload, updated_at=excluded.updated_at""",
            (
                result.mission.id,
                result.mission.brief.subject,
                result.final_status.value,
                result.model_dump_json(),
                result.mission.created_at.isoformat(),
                now,
            ),
        )
        self._conn.commit()

    def get_mission(self, mission_id: str) -> Optional[MissionResult]:
        row = self._conn.execute(
            "SELECT payload FROM missions WHERE id = ?", (mission_id,)
        ).fetchone()
        if not row:
            return None
        return MissionResult.model_validate_json(row[0])

    def list_missions(self) -> List[MissionResult]:
        rows = self._conn.execute(
            "SELECT payload FROM missions ORDER BY created_at DESC"
        ).fetchall()
        return [MissionResult.model_validate_json(r[0]) for r in rows]

    def audit(self, action: str, entity: str, entity_id: str, meta: dict) -> None:
        self._conn.execute(
            "INSERT INTO audit_log (action, entity, entity_id, meta, created_at) VALUES (?,?,?,?,?)",
            (action, entity, entity_id, json.dumps(meta), utcnow().isoformat()),
        )
        self._conn.commit()

    def audit_entries(self, limit: int = 100) -> List[dict]:
        rows = self._conn.execute(
            "SELECT action, entity, entity_id, meta, created_at FROM audit_log ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            {
                "action": r[0],
                "entity": r[1],
                "entity_id": r[2],
                "meta": json.loads(r[3]),
                "created_at": r[4],
            }
            for r in rows
        ]


def get_repository(kind: str = "sqlite", path: str = ":memory:") -> Repository:
    if kind == "memory":
        return InMemoryRepository()
    return SQLiteRepository(path)
