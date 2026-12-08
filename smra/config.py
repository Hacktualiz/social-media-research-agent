"""Settings for the SMRA service (pydantic-settings, fail fast in production)."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env",), env_file_encoding="utf-8", extra="ignore"
    )

    app_env: str = "development"  # development | production
    host: str = "127.0.0.1"
    port: int = 8000

    # Research collector: "mock" (offline, fixtures) or "live" (needs credentials).
    research_provider: str = "mock"

    # Operator console key(s), comma-separated.
    operator_keys: str = ""
    # Requester portal is public but issues opaque access tokens.

    # Supabase (production store) — optional.
    supabase_url: Optional[str] = None
    supabase_service_role_key: Optional[str] = None
    supabase_anon_key: Optional[str] = None

    # Workspace where mission artefacts are written.
    workspace_dir: Path = Field(
        default_factory=lambda: Path.cwd() / "research_missions"
    )

    # Hard safety ceilings (least privilege, no runaway).
    max_records_per_mission: int = 2000
    max_queries_per_mission: int = 60
    max_attempts_per_call: int = 2

    @property
    def operator_key_list(self) -> List[str]:
        return [k.strip() for k in self.operator_keys.split(",") if k.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    def require_production_ready(self) -> None:
        """Raise at boot when production config is incomplete."""
        if not self.is_production:
            return
        problems: List[str] = []
        if not self.operator_key_list:
            problems.append("OPERATOR_KEYS must be set in production")
        if len("".join(self.operator_key_list)) < 16:
            problems.append("OPERATOR_KEYS must be at least 16 characters total")
        if self.research_provider == "live" and not self.supabase_url:
            problems.append("live provider requires SUPABASE_URL for persistence")
        if problems:
            raise RuntimeError("Production config invalid: " + "; ".join(problems))


settings = Settings()
