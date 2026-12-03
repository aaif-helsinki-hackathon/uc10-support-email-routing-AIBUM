"""Orchestration: email -> guards + customer match -> GAIK AI -> rules -> proposal -> CRM case."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from . import ai as ai_module
from .config import Settings, get_settings
from .crm import CRM
from .customers import match_customer
from .email_parser import parse_eml_bytes
from .guards import run_guards
from .models import AIResult, ParsedEmail, Proposal
from .reference import load_customers, load_outage_templates, load_routing_list
from .rules import route

Analyzer = Callable[[str], AIResult]


def propose(email: ParsedEmail, settings: Settings | None = None,
            analyzer: Analyzer | None = None, crm: CRM | None = None) -> Proposal:
    """Build the routing proposal for one email. `analyzer` can be swapped in tests."""
    settings = settings or get_settings()
    categories = load_routing_list(settings.routing_list)
    guards = run_guards(email, settings)
    customer = match_customer(email, load_customers(settings.customer_list))
    analyze = analyzer or (lambda text: ai_module.analyze(text, settings))
    ai = analyze(guards.masked_text)
    decision = route(
        ai, guards, customer, categories,
        confidence_threshold=settings.confidence_threshold,
        security_contact=settings.security_contact,
        outage_templates=load_outage_templates(settings.outage_template),
    )
    related: list[str] = []
    if crm and customer.account_no:
        related = [f"{c.case_id} · {c.status} · {c.category_code or '-'} · {c.subject}"
                   for c in crm.cases_for_account(customer.account_no)
                   if c.message_id != email.message_id]
    return Proposal(email=email, customer=customer, guards=guards, ai=ai,
                    decision=decision, related=related)


def propose_file(path: str | Path, **kwargs) -> Proposal:
    path = Path(path)
    return propose(parse_eml_bytes(path.read_bytes(), path.name), **kwargs)


def case_from_proposal(proposal: Proposal, *, coordinator: str, summary: str | None = None,
                       status: str | None = None, category_code: str | None = None,
                       team: str | None = None, account_no: str | None = None,
                       customer_name: str | None = None) -> dict:
    """The case as the coordinator confirmed it; the AI proposal is kept next to it for audit."""
    d = proposal.decision
    final = {
        "summary": summary if summary is not None else proposal.ai.summary,
        "status": status or d.status,
        "category_code": category_code if category_code is not None else d.category_code,
        "team": team if team is not None else d.team,
        "account_no": account_no if account_no is not None else proposal.customer.account_no,
        "customer_name": customer_name if customer_name is not None else proposal.customer.name,
    }
    proposed = {"summary": proposal.ai.summary, "status": d.status, "category_code": d.category_code,
                "team": d.team, "account_no": proposal.customer.account_no,
                "customer_name": proposal.customer.name}
    return {
        "message_id": proposal.email.message_id,
        "subject": proposal.email.subject,
        "rule_id": d.rule_id,
        "coordinator": coordinator,
        "edited_by_coordinator": final != proposed,
        "ai_proposal": {
            "decision": d.model_dump(),
            "ai": proposal.ai.model_dump(exclude={"evidence"}),
            "customer_match": proposal.customer.model_dump(),
        },
        "reply_draft": d.reply_draft,
        "security_note": d.security_note,
        **final,
    }
