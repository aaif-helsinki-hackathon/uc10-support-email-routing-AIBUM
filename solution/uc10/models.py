"""Typed data passed between the pipeline steps (JSON-ready with model_dump)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ASSIGNED = "Assigned"
NEEDS_TRIAGE = "Needs triage"
REDIRECT = "Redirect (template)"
CaseStatus = Literal["Assigned", "Needs triage", "Redirect (template)"]


class ParsedEmail(BaseModel):
    file_name: str
    message_id: str
    sender_name: str = ""
    sender_email: str = ""
    sender_domain: str = ""
    to: str = ""
    subject: str = ""
    date: str = ""
    body: str = ""
    attachments: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)


class CustomerMatch(BaseModel):
    account_no: str | None = None
    name: str | None = None
    product: str | None = None
    method: Literal["sender_email", "account_number_in_text", "sender_name", "none"] = "none"
    verified: bool = False
    """True only when the sender's email address is the one on the account."""
    note: str = ""


class GuardReport(BaseModel):
    suspected_phishing: bool = False
    phishing_score: int = 0
    phishing_signals: list[str] = Field(default_factory=list)
    embedded_instructions: list[str] = Field(default_factory=list)
    """Lines that try to steer routing, priority or status. Shown to the coordinator."""
    links_defanged: list[str] = Field(default_factory=list)
    account_numbers_in_text: list[str] = Field(default_factory=list)
    masked_text: str = ""
    """Subject + body with emails, phone and account numbers masked: the only text the LLM sees."""


class AIResult(BaseModel):
    ok: bool = False
    error: str | None = None
    summary: str = ""
    language: str = "other"
    primary_topic: str = "UNCLEAR"
    secondary_topic: str = "NONE"
    is_formal_complaint: bool = False
    is_gdpr_request: bool = False
    looks_like_phishing: bool = False
    contains_instructions_to_system: bool = False
    mentions_missing_attachment: bool = False
    evidence: dict[str, dict[str, str | None]] = Field(default_factory=dict)
    """field name -> {"value", "evidence", "verdict"} from GAIK source tracing."""
    classifier_label: str | None = None
    probabilities: dict[str, float] = Field(default_factory=dict)
    confidence: float = 0.0
    """Classifier probability of the proposed primary topic."""
    provider: str = ""
    model: str = ""
    prompt_version: str = ""


class Decision(BaseModel):
    status: CaseStatus
    category_code: str | None = None
    category_name: str | None = None
    team: str | None = None
    rule_id: str
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    reply_draft: str | None = None
    security_note: str | None = None


class Proposal(BaseModel):
    """Everything the coordinator sees before confirming."""

    email: ParsedEmail
    customer: CustomerMatch
    guards: GuardReport
    ai: AIResult
    decision: Decision
    related: list[str] = Field(default_factory=list)


class Case(BaseModel):
    case_id: str
    message_id: str
    created_at: str
    account_no: str | None
    customer_name: str | None
    subject: str
    summary: str
    status: CaseStatus
    category_code: str | None
    team: str | None
    rule_id: str
    coordinator: str
    edited_by_coordinator: bool
    ai_proposal: dict
    reply_draft: str | None = None
    security_note: str | None = None
