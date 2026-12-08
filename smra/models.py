"""Canonical data models for the Social Media Research Agent.

The field set mirrors the canonical schema of SKILL.md §5 (Collecter et
normaliser les données). Missing values are ``None`` — never zero, never guessed.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class MissionState(str, Enum):
    DRAFT = "draft"
    QUEUED = "queued"
    FRAMING = "framing"
    PREFLIGHT = "preflight"
    PLANNING = "planning"
    EXPLORING = "exploring"
    COLLECTING = "collecting"
    PROCESSING = "processing"
    VERIFYING = "verifying"
    ANALYZING = "analyzing"
    REPORTING = "reporting"
    SUCCESS = "success"
    PARTIAL = "partial"
    WAITING_FOR_HUMAN = "waiting_for_human"
    BLOCKED = "blocked"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL_STATES = {
    MissionState.SUCCESS,
    MissionState.PARTIAL,
    MissionState.WAITING_FOR_HUMAN,
    MissionState.BLOCKED,
    MissionState.FAILED,
    MissionState.CANCELLED,
}


class Platform(str, Enum):
    LINKEDIN = "linkedin"
    TIKTOK = "tiktok"
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    X = "x"
    REDDIT = "reddit"
    WEB = "web"


class CoverageStatus(str, Enum):
    """Real availability of a platform for a mission (SKILL.md §2)."""

    AVAILABLE = "AVAILABLE"
    LIMITED = "LIMITED"
    UNAVAILABLE = "UNAVAILABLE"
    WAITING_FOR_HUMAN = "WAITING_FOR_HUMAN"


class AccessMethod(str, Enum):
    API_CONNECTOR = "api_connector"
    BROWSER = "browser"
    WEB_SEARCH = "web_search"
    NATIVE_SEARCH = "native_search"
    NONE = "none"


class VerificationStatus(str, Enum):
    """Qualifies what was observed, not the truth of the author's claim (§8)."""

    VERIFIED_ORIGINAL = "verified_original"
    SECONDARY_ONLY = "secondary_only"
    DISCOVERY_ONLY = "discovery_only"
    UNVERIFIED = "unverified"
    CONTRADICTED = "contradicted"
    INACCESSIBLE = "inaccessible"


class Confidence(str, Enum):
    HIGH = "élevé"
    MEDIUM = "moyen"
    LOW = "faible"
    UNKNOWN = "indéterminé"


class Sentiment(str, Enum):
    POSITIVE = "positif"
    NEGATIVE = "négatif"
    NEUTRAL = "neutre"
    MIXED = "mixte"
    UNDETERMINED = "indéterminé"


class EvidenceKind(str, Enum):
    SCREENSHOT = "screenshot"
    DOCUMENTARY = "documentary"
    TECHNICAL = "technical"
    ANALYTICAL = "analytical"


class RedactionStatus(str, Enum):
    CLEAN = "clean"
    ANONYMISED = "anonymised"
    REDACTED = "redacted"


class HumanGateReason(str, Enum):
    AUTHENTICATION = "authentication"
    MFA_OTP = "mfa_otp"
    CAPTCHA = "captcha"
    NEW_PLATFORM = "new_platform"
    NEW_PERMISSION = "new_permission"
    PAID_ACTION = "paid_action"
    BUDGET_RISK = "budget_risk"
    PRIVATE_DATA = "private_data"
    IRREVERSIBLE_ACTION = "irreversible_action"
    SCOPE_CHANGE = "scope_change"
    AMBIGUITY = "ambiguity"
    LEGAL_RISK = "legal_risk"


class Permission(str, Enum):
    READ = "read"
    WRITE_WORKSPACE = "write_workspace"
    NAVIGATE = "navigate"
    SCREENSHOT = "screenshot"
    ANALYZE = "analyze"
    REPORT = "report"
    NOTIFY = "notify"
    SCHEDULE = "schedule"
    # Explicitly withheld (least privilege):
    DELETE = "delete"
    DEPLOY = "deploy"
    SEND_EXTERNAL = "send_external"


# ---------------------------------------------------------------------------
# Mission framing
# ---------------------------------------------------------------------------


class MissionBrief(BaseModel):
    subject: str
    objective: str = "Comprendre ce qui se dit autour du sujet."
    platforms: List[Platform] = Field(default_factory=lambda: [Platform.LINKEDIN])
    period_days: int = 30
    language: str = "fr"
    geography: Optional[str] = None
    audience: Optional[str] = None
    content_types: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(
        default_factory=lambda: ["report.md", "dataset.csv", "dataset.json"]
    )
    sample_target: int = 30
    relevance_threshold: float = 70.0
    max_queries: int = 40
    time_budget_minutes: int = 20
    cost_budget: float = 0.0
    allow_screenshot: bool = True
    allow_retention: bool = True
    extra_keywords: List[str] = Field(default_factory=list)


class Mission(BaseModel):
    id: str
    brief: MissionBrief
    state: MissionState = MissionState.DRAFT
    created_at: datetime = Field(default_factory=utcnow)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    assumptions: List[str] = Field(default_factory=list)
    limits: List[str] = Field(default_factory=list)
    stop_reasons: List[str] = Field(default_factory=list)
    human_gates: List["HumanGate"] = Field(default_factory=list)


class HumanGate(BaseModel):
    reason: HumanGateReason
    detail: str
    action_needed: str
    saved_state: str = "checkpoint préservé"


# ---------------------------------------------------------------------------
# Coverage (preflight)
# ---------------------------------------------------------------------------


class PlatformCoverage(BaseModel):
    platform: Platform
    access_method: AccessMethod = AccessMethod.NONE
    status: CoverageStatus = CoverageStatus.UNAVAILABLE
    data_types: List[str] = Field(default_factory=list)
    limits: List[str] = Field(default_factory=list)
    note: str = ""


class SearchQuery(BaseModel):
    id: str
    platform: Platform
    query: str
    angle: str
    language: str
    operators: List[str] = Field(default_factory=list)
    executed: bool = False
    result_count: Optional[int] = None


# ---------------------------------------------------------------------------
# Canonical record (one row = one unique content)
# ---------------------------------------------------------------------------


class Author(BaseModel):
    author_public_name: str
    author_public_url: Optional[str] = None
    platform: Platform
    followers: Optional[int] = None
    followers_display: Optional[str] = None  # keep abbreviated form e.g. "1.2K"


class Record(BaseModel):
    mission_id: str
    record_id: str
    platform: Platform
    content_type: str = "post"
    platform_content_id: Optional[str] = None

    source_url: str
    canonical_url: Optional[str] = None
    parent_url: Optional[str] = None

    author: Optional[Author] = None
    author_public_name: Optional[str] = None
    author_public_url: Optional[str] = None

    published_at: Optional[datetime] = None
    published_at_raw: Optional[str] = None  # keep relative/abbreviated form
    collected_at_utc: datetime = Field(default_factory=utcnow)

    language: Optional[str] = None
    geography_if_explicit: Optional[str] = None

    title: Optional[str] = None
    excerpt: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    hashtags: List[str] = Field(default_factory=list)

    query_id: Optional[str] = None
    access_method: AccessMethod = AccessMethod.WEB_SEARCH
    verification_status: VerificationStatus = VerificationStatus.DISCOVERY_ONLY

    # Observed metrics — each nullable, never defaulted to zero
    views: Optional[int] = None
    likes: Optional[int] = None
    reactions: Optional[int] = None
    comments: Optional[int] = None
    shares: Optional[int] = None
    metrics_display: Optional[Dict[str, str]] = None
    metrics_at_utc: Optional[datetime] = None
    metrics_scope: Optional[str] = None  # content | account | channel

    sponsored_status: Optional[str] = None
    original_or_repost: str = "unknown"

    # Analyses — kept separate from raw facts
    relevance_score: Optional[float] = None
    topic_tags: List[str] = Field(default_factory=list)
    sentiment: Optional[Sentiment] = None
    sentiment_target: Optional[str] = None
    confidence: Optional[Confidence] = None

    evidence_ids: List[str] = Field(default_factory=list)
    limitation_notes: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Claims & evidence
# ---------------------------------------------------------------------------


class Claim(BaseModel):
    claim_id: str
    mission_id: str
    text: str
    source_record_ids: List[str] = Field(default_factory=list)
    independent_origin_count: int = 0
    confidence: Confidence = Confidence.UNKNOWN
    confidence_reason: str = ""
    contradictions: List[str] = Field(default_factory=list)


class Evidence(BaseModel):
    evidence_id: str
    mission_id: str
    kind: EvidenceKind
    record_id: Optional[str] = None
    claim_id: Optional[str] = None
    platform: Optional[Platform] = None
    source_url: Optional[str] = None
    captured_at_utc: datetime = Field(default_factory=utcnow)
    method: str = "browser_capture"
    path: Optional[str] = None
    sha256: Optional[str] = None
    description: str = ""
    redaction_status: RedactionStatus = RedactionStatus.CLEAN
    verified_readable: bool = False
    fabrication: bool = False  # always False — guardrail marker


# ---------------------------------------------------------------------------
# Analysis outputs
# ---------------------------------------------------------------------------


class Theme(BaseModel):
    label: str
    unique_contents: int
    unique_authors: int
    representative_quotes: List[str] = Field(default_factory=list)
    strategic_importance: str = ""


class CreatorProfile(BaseModel):
    platform: Platform
    public_name: str
    public_url: Optional[str]
    thematic_relevance: float  # 0-40
    thematic_regularity: float  # 0-25
    recency: float  # 0-15
    engagement: float  # 0-20
    partial: bool = False
    coverage_note: str = ""

    @property
    def total(self) -> float:
        return round(
            self.thematic_relevance
            + self.thematic_regularity
            + self.recency
            + self.engagement,
            2,
        )


class EngagementMetric(BaseModel):
    record_id: str
    formula: str
    numerator: Optional[float] = None
    denominator: Optional[float] = None
    rate: Optional[float] = None
    scope: str = "content"
    note: str = ""


class CoverageReport(BaseModel):
    mission_id: str
    platforms: List[PlatformCoverage] = Field(default_factory=list)
    queries: List[SearchQuery] = Field(default_factory=list)
    collected: int = 0
    retained: int = 0
    duplicates_removed: int = 0
    off_topic_removed: int = 0


class AnalysisResult(BaseModel):
    themes: List[Theme] = Field(default_factory=list)
    sentiment_counts: Dict[str, int] = Field(default_factory=dict)
    voice_of_customer: List[str] = Field(default_factory=list)
    creators: List[CreatorProfile] = Field(default_factory=list)
    engagement: List[EngagementMetric] = Field(default_factory=list)
    cross_platform_notes: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Mission result
# ---------------------------------------------------------------------------


class MissionResult(BaseModel):
    mission: Mission
    coverage: CoverageReport
    records: List[Record] = Field(default_factory=list)
    claims: List[Claim] = Field(default_factory=list)
    evidence: List[Evidence] = Field(default_factory=list)
    analysis: AnalysisResult = Field(default_factory=AnalysisResult)
    report_markdown: str = ""
    deliverables: List[str] = Field(default_factory=list)
    final_status: MissionState = MissionState.DRAFT
    status_summary: str = ""


Mission.model_rebuild()
