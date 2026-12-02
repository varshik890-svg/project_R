"""Data contract: the single source of truth every module imports (ticket T1)."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# ---- allowed values (loader rejects anything else) ----
Kind = Literal["scheme", "regulation", "threshold", "procedure", "glossary", "size_tier"]
Level = Literal["central", "haryana"]
Tier = Literal["official", "mirror"]
Op = Literal["eq", "lte", "gte", "lt", "gt", "in", "not_in", "true", "false"]
Activity = Literal["manufacturing", "services", "trading"]
EntityType = Literal["proprietorship", "partnership", "llp", "private_limited", "public_limited", "cooperative", "shg", "other"]
FounderCategory = Literal["women", "sc", "st", "obc", "minority", "ex_servicemen", "pwd", "general"]
EnterpriseSize = Literal["micro", "small", "medium", "large"]
BlockCategory = Literal["A", "B", "C", "D"]
BenefitType = Literal["subsidy", "loan", "guarantee", "interest_subvention", "exemption", "reimbursement", "registration", "other"]
Badge = Literal["official", "mirror", "live", "validity_not_stated", "superseded", "expired"]
Bucket = Literal["eligible", "near_miss", "possibly", "not_eligible", "expired"]

PROFILE_FIELDS = (
    "district", "block", "activity", "sector", "investment_inr", "turnover_inr", "employees",
    "entity_type", "founder_category", "years_operating", "is_new_unit", "udyam_registered",
    "gst_registered", "dpiit_recognised", "needs_credit", "exports", "plans_expansion", "hiring_soon",
)
DERIVED_FIELDS = ("block_category", "enterprise_size")
INTENT_FIELDS = ("needs_credit", "exports", "plans_expansion", "hiring_soon")


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- corpus ----
class Source(_M):
    url: str
    file: str  # path under sources/
    sha256_text: str
    fetched_on: str
    tier: Tier = "official"


class Benefit(_M):
    type: BenefitType
    text: str
    max_inr: Optional[float] = None
    quote: str


class Condition(_M):
    field: str  # a PROFILE_FIELDS or DERIVED_FIELDS name
    op: Op
    value: Any = None
    quote: str
    actionable: bool = False  # the owner could change it (e.g. register on Udyam)


class Unmodelled(_M):
    text: str
    quote: str


class Threshold(_M):
    field: str
    op: Op
    limit: float
    applies_when: list[Condition] = []
    consequence_plain: str
    quote: str


class TextQuote(_M):
    text: str
    quote: str


class Record(_M):
    id: str
    title: str
    kind: Kind
    level: Level
    authority: str
    summary_plain: str = ""
    benefit: Optional[Benefit] = None
    conditions: list[Condition] = []
    unmodelled_conditions: list[Unmodelled] = []
    thresholds: list[Threshold] = []
    tags: list[str] = []
    documents: list[TextQuote] = []
    steps: list[TextQuote] = []
    apply_url: Optional[str] = None
    sources: list[Source]
    valid_from: Optional[str] = None
    valid_to: str = "unknown"
    superseded_by: Optional[str] = None  # id of the successor record
    superseded_quote: Optional[str] = None  # verbatim official sentence that supersedes this record
    checked_on: str
    # size_tier only: the tier name and its numeric bounds (inclusive upper limits)
    size: Optional[EnterpriseSize] = None
    max_investment_inr: Optional[float] = None
    max_turnover_inr: Optional[float] = None
    # glossary only
    term: Optional[str] = None
    quote: Optional[str] = None  # the defining quote that summary_plain restates (glossary, size_tier)


class Block(_M):
    district: str
    block: str
    category: BlockCategory
    quote: str
    source: str  # url


class Chunk(_M):
    chunk_id: str
    record_ids: list[str] = []
    text: str
    source_url: str
    tier: Tier | Literal["live"] = "official"
    page: Optional[int] = None
    tags: list[str] = []
    fetched_at: Optional[str] = None  # set for live chunks


# ---- profile ----
ProvSource = Literal["text", "chat", "user_edit"]


class Provenance(_M):
    source: ProvSource
    at: str
    evidence_span: Optional[str] = None
    confirmed: bool = False


class Profile(_M):
    """Categories, numbers and booleans only. None = unknown. Never identifiers or names."""
    district: Optional[str] = None
    block: Optional[str] = None
    activity: Optional[Activity] = None
    sector: Optional[str] = None  # e.g. "food_processing"
    investment_inr: Optional[float] = None
    turnover_inr: Optional[float] = None
    employees: Optional[int] = None
    entity_type: Optional[EntityType] = None
    founder_category: Optional[list[FounderCategory]] = None
    years_operating: Optional[float] = None
    is_new_unit: Optional[bool] = None
    udyam_registered: Optional[bool] = None
    gst_registered: Optional[bool] = None
    dpiit_recognised: Optional[bool] = None
    needs_credit: Optional[bool] = None
    exports: Optional[bool] = None
    plans_expansion: Optional[bool] = None
    hiring_soon: Optional[bool] = None
    provenance: dict[str, Provenance] = {}


# ---- results ----
class ConditionResult(_M):
    field: str
    op: Op
    value: Any = None
    actual: Any = None
    state: Literal["pass", "fail", "unknown"]
    quote: str
    actionable: bool = False


class RecordResult(_M):
    record_id: str
    title: str
    bucket: Bucket
    conditions: list[ConditionResult]
    badges: list[Badge] = []


class Unlock(_M):
    action: str  # the failing actionable condition, e.g. "udyam_registered = true"
    field: str
    record_ids: list[str]


class RadarItem(_M):
    record_id: str
    field: str
    limit: float
    actual: Optional[float]
    distance: Optional[float]
    status: Literal["applies", "near", "not_applicable", "unknown"]
    consequence_plain: str
    quote: str


class MatchResult(_M):
    eligible: list[RecordResult] = []
    near_miss: list[RecordResult] = []
    possibly: list[RecordResult] = []
    not_eligible: list[RecordResult] = []
    expired: list[RecordResult] = []
    also_check: list[TextQuote] = []
    unlocks: list[Unlock] = []
    radar: list[RadarItem] = []
    derived: dict[str, Any] = {}  # block_category, enterprise_size


class Claim(_M):
    text: str
    chunk_id: str
    quote: str
    badge: Optional[Badge] = None
    verified: bool = False
    drop_reason: Optional[str] = None
    source_url: Optional[str] = None
    fetched_at: Optional[str] = None


class ProfileUpdate(_M):
    field: str
    value: Any
    evidence_span: str
    source: ProvSource = "chat"
    action: Optional[Literal["applied", "needs_confirm", "rejected"]] = None
    previous: Any = None


class TraceEvent(_M):
    round: int
    kind: Literal["plan", "tool_call", "tool_result", "draft", "verify", "relevance", "final", "refusal", "error"]
    name: Optional[str] = None
    detail: dict[str, Any] = Field(default_factory=dict)


class AskResult(_M):
    claims: list[Claim] = []
    related: list[Claim] = []  # verified, but doesn't answer the question (or from expired/superseded records)
    answer_text: str = ""  # "Not in my sources" when no claim survives
    refused: bool = False
    reason: Optional[str] = None
    live: bool = False
    rounds: int = 0
    profile_updates: list[ProfileUpdate] = []
    pending_question: Optional[str] = None  # ask_user
    eligibility: Optional[MatchResult] = None
    trace: list[TraceEvent] = []


NOT_IN_SOURCES = "Not in my sources."
