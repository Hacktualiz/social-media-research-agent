"""FastAPI service — requester portal (public) + operator console (key-gated).

Two audiences, two auth paths:
- Requester: creates a mission, receives an opaque access token to view its own result.
- Operator: X-Operator-Key (constant-time compared) for the full console.

All writes go through the repository so the audit trail lives in one place.
"""

from __future__ import annotations

import hmac
import secrets
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from smra.config import settings
from smra.models import MissionBrief, MissionResult, Platform
from smra.orchestrator import ResearchOrchestrator
from smra.store import SQLiteRepository, get_repository

app = FastAPI(title="Social Media Research Agent API", version="1.0.0")

WEB_DIR = Path(__file__).parent.parent / "web"
REPO = get_repository("sqlite", str(settings.workspace_dir.parent / "smra_missions.db"))
# Requester access tokens -> mission id (in production, persisted in Supabase).
TOKENS: Dict[str, str] = {}
EVENTS: Dict[str, List[str]] = {}
CONNECTIONS: Dict[str, List[WebSocket]] = {}


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def _operator_key_ok(key: Optional[str]) -> bool:
    if not key:
        return False
    return any(hmac.compare_digest(key, k) for k in settings.operator_key_list)


def require_operator(x_operator_key: Optional[str] = Header(default=None)) -> str:
    if not settings.is_production and not settings.operator_key_list:
        return "dev-operator"  # dev convenience; production raises at boot instead
    if not _operator_key_ok(x_operator_key):
        raise HTTPException(status_code=401, detail="Clé opérateur invalide")
    return x_operator_key or "operator"


def _resolve_requester(mission_id: str, token: Optional[str]) -> None:
    """Allow access if the token matches, or if the caller is an operator."""
    expected = next((t for t, m in TOKENS.items() if m == mission_id), None)
    if expected and token and hmac.compare_digest(token, expected):
        return
    raise HTTPException(status_code=403, detail="Jeton d'accès invalide pour cette mission")


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class MissionRequest(BaseModel):
    subject: str
    objective: str = "Comprendre ce qui se dit autour du sujet."
    platforms: List[Platform] = Field(default_factory=lambda: [Platform.LINKEDIN])
    period_days: int = 30
    language: str = "fr"
    geography: Optional[str] = None
    audience: Optional[str] = None
    sample_target: int = 30


class MissionResponse(BaseModel):
    mission_id: str
    access_token: str
    final_status: str
    status_summary: str
    retained: int
    coverage: List[dict]
    deliverables: List[str]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/config")
def public_config():
    return {"research_provider": settings.research_provider, "app_env": settings.app_env}


@app.post("/api/missions", response_model=MissionResponse)
async def create_mission(req: MissionRequest):
    brief = MissionBrief(
        subject=req.subject,
        objective=req.objective,
        platforms=req.platforms,
        period_days=req.period_days,
        language=req.language,
        geography=req.geography,
        audience=req.audience,
        sample_target=req.sample_target,
        max_queries=settings.max_queries_per_mission,
    )
    orch = ResearchOrchestrator()
    mission = orch.new_mission(brief)
    token = secrets.token_urlsafe(24)
    TOKENS[token] = mission.id
    EVENTS[mission.id] = []

    def on_event(stage: str, msg: str) -> None:
        EVENTS[mission.id].append(f"[{stage}] {msg}")

    result = await orch.execute(mission, workspace=settings.workspace_dir, event_callback=on_event)
    REPO.save_mission(result)
    REPO.audit("mission.created", "mission", mission.id, {"subject": brief.subject, "status": result.final_status.value})

    return MissionResponse(
        mission_id=mission.id,
        access_token=token,
        final_status=result.final_status.value,
        status_summary=result.status_summary,
        retained=len(result.records),
        coverage=[c.model_dump(mode="json") for c in result.coverage.platforms],
        deliverables=result.deliverables,
    )


@app.get("/api/missions")
def list_missions(_: str = Depends(require_operator)):
    return [m.mission.model_dump(mode="json") for m in REPO.list_missions()]


@app.get("/api/missions/{mission_id}")
def get_mission(mission_id: str, token: Optional[str] = None, x_operator_key: Optional[str] = Header(default=None)):
    if not (_operator_key_ok(x_operator_key) or _operator_key_ok(token)):
        _resolve_requester(mission_id, token)
    result = REPO.get_mission(mission_id)
    if not result:
        raise HTTPException(status_code=404, detail="Mission introuvable")
    return result.model_dump(mode="json")


@app.get("/api/missions/{mission_id}/report", response_class=PlainTextResponse)
def get_report(mission_id: str, token: Optional[str] = None, x_operator_key: Optional[str] = Header(default=None)):
    if not (_operator_key_ok(x_operator_key) or _operator_key_ok(token)):
        _resolve_requester(mission_id, token)
    result = REPO.get_mission(mission_id)
    if not result or not result.report_markdown:
        raise HTTPException(status_code=404, detail="Rapport introuvable")
    return result.report_markdown


@app.get("/api/missions/{mission_id}/dataset.csv")
def get_dataset(mission_id: str, token: Optional[str] = None, x_operator_key: Optional[str] = Header(default=None)):
    if not (_operator_key_ok(x_operator_key) or _operator_key_ok(token)):
        _resolve_requester(mission_id, token)
    path = Path(settings.workspace_dir) / mission_id / "dataset.csv"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Dataset introuvable")
    return FileResponse(path, media_type="text/csv", filename=f"{mission_id}_dataset.csv")


@app.get("/api/audit")
def get_audit(_: str = Depends(require_operator)):
    return REPO.audit_entries(limit=200)


@app.websocket("/ws/missions/{mission_id}")
async def ws_events(ws: WebSocket, mission_id: str):
    await ws.accept()
    CONNECTIONS.setdefault(mission_id, []).append(ws)
    try:
        for line in EVENTS.get(mission_id, []):
            await ws.send_text(line)
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        if ws in CONNECTIONS.get(mission_id, []):
            CONNECTIONS[mission_id].remove(ws)


# ---------------------------------------------------------------------------
# Static portals
# ---------------------------------------------------------------------------

if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR / "static")), name="static")

    @app.get("/", response_class=FileResponse)
    def portal():
        return FileResponse(WEB_DIR / "portal" / "index.html")

    @app.get("/admin", response_class=FileResponse)
    def admin():
        return FileResponse(WEB_DIR / "admin" / "index.html")
