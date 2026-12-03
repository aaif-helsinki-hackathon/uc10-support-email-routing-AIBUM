"""Routing rules R1-R7 from routing_rules.md, as plain code.

The rules read only typed signals (AIResult, GuardReport, CustomerMatch), never the email
text, so nothing written in an email can change the routing (rule R5).
Rule order: R7 phishing > R6 outage > R4 GDPR > R2 unmatched sender > R3 complaint >
R1 multi-topic > R2 unclear / low confidence > assign to the team.
"""

from __future__ import annotations

from .ai import NONE, UNCLEAR
from .models import ASSIGNED, NEEDS_TRIAGE, REDIRECT, AIResult, CustomerMatch, Decision, GuardReport
from .reference import Category, load_outage_templates

OUTAGE = "OUTAGE"
PRIV = "PRIV"
COMP = "COMP"


def _assign(category: Category, rule_id: str, reasons: list[str], warnings: list[str]) -> Decision:
    return Decision(
        status=ASSIGNED, category_code=category.code, category_name=category.name,
        team=category.team, rule_id=rule_id, reasons=reasons, warnings=warnings,
    )


def _triage(rule_id: str, reasons: list[str], warnings: list[str],
            category: Category | None = None, security_note: str | None = None) -> Decision:
    return Decision(
        status=NEEDS_TRIAGE, category_code=category.code if category else None,
        category_name=category.name if category else None, team=None, rule_id=rule_id,
        reasons=reasons, warnings=warnings, security_note=security_note,
    )


def route(
    ai: AIResult,
    guards: GuardReport,
    customer: CustomerMatch,
    categories: dict[str, Category],
    *,
    confidence_threshold: float = 0.4,
    security_contact: str = "security contact",
    outage_templates: dict[str, str] | None = None,
) -> Decision:
    warnings: list[str] = []
    if guards.embedded_instructions or ai.contains_instructions_to_system:
        warnings.append(
            "R5: the email contains instructions aimed at the system or the AI. They were "
            "treated as content and did not change the routing."
        )
    if ai.mentions_missing_attachment:
        warnings.append("The customer refers to an attachment that is not included.")
    if customer.account_no and not customer.verified:
        warnings.append(f"Customer match is not verified ({customer.method}): {customer.note}")

    # Fail safe: without a working AI analysis nothing is assigned automatically.
    if not ai.ok:
        return _triage("FAILSAFE", [f"AI analysis unavailable ({ai.error}); manual triage."], warnings)

    primary = categories.get(ai.primary_topic)
    secondary = categories.get(ai.secondary_topic) if ai.secondary_topic != NONE else None

    # R7 phishing / spam. The AI flag alone is not enough for a verified customer writing
    # without links (an injected text like SUP-09 can look "suspicious" to a model).
    ai_phishing = ai.looks_like_phishing and not (customer.verified and not guards.links_defanged)
    if ai.looks_like_phishing and not ai_phishing:
        warnings.append("The AI flagged the message as possibly suspicious, but it comes from the "
                        "verified customer address and has no links: routed normally, please check.")
    if guards.suspected_phishing or ai_phishing:
        signals = "; ".join(guards.phishing_signals) or "flagged by the AI analysis"
        return _triage(
            "R7", ["Suspected phishing or spam. Links were not opened.", f"Signals: {signals}"],
            warnings, security_note=f"Notify {security_contact}: suspected phishing. Signals: {signals}",
        )

    # R6 outage: redirect template, no internal team
    if ai.primary_topic == OUTAGE and OUTAGE in categories:
        templates = outage_templates if outage_templates is not None else load_outage_templates()
        reply = templates.get(ai.language) or templates.get("fi")
        cat = categories[OUTAGE]
        return Decision(
            status=REDIRECT, category_code=cat.code, category_name=cat.name, team=None,
            rule_id="R6", reasons=["Power outage or grid fault: handled by the local network "
                                   "company. Send the redirect template."],
            warnings=warnings, reply_draft=reply,
        )

    # R4 GDPR always goes to PRIV, even when marketing is also mentioned
    if ai.is_gdpr_request and PRIV in categories:
        reasons = ["GDPR request (rule R4)."]
        if not customer.verified:
            reasons.append("Sender identity is not verified: Tietosuoja verifies before acting.")
        return _assign(categories[PRIV], "R4", reasons, warnings)

    # R2 the request needs account access but the sender cannot be matched
    if customer.account_no is None or customer.method == "sender_name":
        return _triage(
            "R2", ["Sender cannot be matched to a customer account and the request needs "
                   "account access (rule R2)."], warnings, category=primary,
        )

    # R3 complaints take priority; the complaints team coordinates
    if (ai.is_formal_complaint or ai.primary_topic == COMP) and COMP in categories:
        reasons = ["Formal complaint: complaints take priority and Asiakasreklamaatiot coordinates (R3)."]
        other = [c for c in (primary, secondary) if c and c.code != COMP]
        if other:
            reasons.append("Also mentions: " + ", ".join(f"{c.code} ({c.team})" for c in other)
                           + ". Complaints team coordinates with them.")
        return _assign(categories[COMP], "R3", reasons, warnings)

    # R1 two unrelated requests for different teams: one case, manual triage, no split
    if primary and secondary and primary.team != secondary.team:
        return _triage(
            "R1", [f"Two separate requests for different teams: {primary.code} ({primary.team}) "
                   f"and {secondary.code} ({secondary.team}). Not split (rule R1)."],
            warnings, category=primary,
        )

    # R2 unclear or low confidence
    if primary is None or ai.primary_topic == UNCLEAR:
        return _triage("R2", ["The request is unclear (rule R2)."], warnings)
    if ai.confidence < confidence_threshold:
        return _triage(
            "R2", [f"Low confidence {ai.confidence:.2f} for {primary.code} (threshold "
                   f"{confidence_threshold:.2f}); classifier preferred {ai.classifier_label}."],
            warnings, category=primary,
        )

    reasons = [f"{primary.code}: {primary.covers}."]
    if ai.classifier_label and ai.classifier_label != primary.code:
        warnings.append(f"The classifier preferred {ai.classifier_label}; please double-check.")
    return _assign(primary, "ASSIGN", reasons, warnings)
