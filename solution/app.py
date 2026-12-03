"""Coordinator review UI.  Run:  cd solution && streamlit run app.py

Upload an email -> see the AI proposal with evidence and warnings -> select the customer,
correct the summary or team -> Confirm -> one case is saved in the (simulated) CRM.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from uc10 import pipeline  # noqa: E402
from uc10.config import get_settings  # noqa: E402
from uc10.crm import CRM  # noqa: E402
from uc10.email_parser import EmailParseError, parse_eml_bytes  # noqa: E402
from uc10.guards import defang_text  # noqa: E402
from uc10.models import ASSIGNED, NEEDS_TRIAGE, REDIRECT, Proposal  # noqa: E402
from uc10.reference import load_customers, load_routing_list  # noqa: E402

st.set_page_config(page_title="Kajo support routing", page_icon="📨", layout="wide")


def md_table(headers: list[str], rows: list[list]) -> str:
    """Markdown table (no pandas: some Windows policies block pandas' compiled DLLs)."""
    def cell(value) -> str:
        text = "" if value is None else str(value)
        return text.replace("|", "/").replace("\n", " ")
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)

settings = get_settings()
crm = CRM()
categories = load_routing_list(settings.routing_list)
customers = load_customers(settings.customer_list)

with st.sidebar:
    st.header("📨 Support email routing")
    st.caption(f"{settings.company_name} · synthetic data")
    st.markdown(
        "**How it works:** the AI proposes, fixed routing rules decide, **you confirm**. "
        "Nothing is saved without your confirmation."
    )
    st.markdown(f"Model provider: `{settings.provider}` · prompt `{settings.prompt_version}`")
    st.markdown(f"Triage below confidence `{settings.confidence_threshold}`")
    coordinator = st.text_input("Coordinator name", value="coordinator")
    st.divider()
    st.caption("Links in emails are shown defanged and are never opened. Email addresses, "
               "phone and account numbers are masked before text is sent to the model.")

tab_review, tab_cases = st.tabs(["Review email", "CRM cases"])

with tab_review:
    left, right = st.columns([1, 1])
    with left:
        upload = st.file_uploader("Upload a customer support email (.eml)", type=["eml"])
        samples = sorted(settings.sample_inputs.glob("*.eml"))
        sample = st.selectbox("…or pick a sample email", ["—"] + [p.name for p in samples])

    data, name = None, None
    if upload is not None:
        data, name = upload.getvalue(), upload.name
    elif sample != "—":
        path = settings.sample_inputs / sample
        data, name = path.read_bytes(), path.name

    if data is None:
        st.info("Upload an email or pick a sample to start.")
        st.stop()

    try:
        email = parse_eml_bytes(data, name)
    except EmailParseError as error:
        st.error(f"Could not read the email: {error}")
        st.stop()

    cache = st.session_state.setdefault("proposals", {})
    if email.message_id not in cache:
        with st.spinner("Analysing with GAIK (summary, evidence, category)…"):
            cache[email.message_id] = pipeline.propose(email, settings=settings, crm=crm)
    proposal: Proposal = cache[email.message_id]
    d, ai, g, cust = proposal.decision, proposal.ai, proposal.guards, proposal.customer

    with left:
        st.subheader("Email")
        st.markdown(f"**From:** {email.sender_name} &lt;{email.sender_email}&gt;  \n"
                    f"**Subject:** {email.subject}  \n**Date:** {email.date}")
        if email.attachments:
            st.markdown("**Attachments:** " + ", ".join(email.attachments))
        st.code(defang_text(email.body), language=None, wrap_lines=True)
        if g.embedded_instructions:
            st.error("**Embedded instructions found (rule R5: content, not commands). "
                     "They did not change the routing:**\n\n"
                     + "\n".join(f"> {defang_text(s)}" for s in g.embedded_instructions))

    with right:
        st.subheader("AI proposal")
        if d.status == ASSIGNED:
            st.success(f"**{d.category_code} · {d.category_name}** → **{d.team}**")
        elif d.status == REDIRECT:
            st.info(f"**{d.category_code} · {d.category_name}** → no team, send the reply template")
        else:
            st.warning(f"**{NEEDS_TRIAGE}**" + (f" (closest: {d.category_code})" if d.category_code else ""))
        st.markdown(f"Rule **{d.rule_id}** · confidence **{ai.confidence:.2f}** · language `{ai.language}`")
        st.progress(min(max(ai.confidence, 0.0), 1.0))
        for reason in d.reasons:
            st.markdown(f"- {reason}")
        for warning in d.warnings:
            st.warning(warning)
        if d.security_note:
            st.error(f"🔒 {d.security_note}")
        if not ai.ok:
            st.error(f"AI unavailable: {ai.error}. Route this email manually.")
        if d.reply_draft:
            st.text_area("Reply draft (outage template, not sent automatically)", d.reply_draft, height=90)

        with st.expander("Evidence from the email (GAIK source tracing)", expanded=False):
            st.markdown(md_table(
                ["Field", "Value", "Quote in email", "Verdict"],
                [[k, v.get("value"), v.get("evidence"), v.get("verdict")]
                 for k, v in ai.evidence.items()],
            ) if ai.evidence else "_No evidence (AI unavailable)._")
        if ai.probabilities:
            with st.expander("Classifier probabilities"):
                for label, prob in sorted(ai.probabilities.items(), key=lambda kv: -kv[1]):
                    st.progress(min(max(float(prob), 0.0), 1.0), text=f"{label}: {prob:.2f}")

        st.subheader("Review and confirm")
        existing = crm.find_by_message_id(email.message_id)
        if existing:
            st.info(f"This email is already saved as **{existing.case_id}** "
                    f"({existing.status}, {existing.team or '-'}). One email = one case.")

        labels = ["— not identified —"] + [f"{c.account_no} · {c.name} · {c.city}" for c in customers]
        default = next((i + 1 for i, c in enumerate(customers) if c.account_no == cust.account_no), 0)
        chosen = st.selectbox("Customer account", labels, index=default,
                              help=f"Suggested by: {cust.method}. {cust.note}")
        account = None if chosen == labels[0] else customers[labels.index(chosen) - 1]
        if account:
            history = [c for c in crm.cases_for_account(account.account_no)
                       if c.message_id != email.message_id]
            if history:
                st.caption("Earlier cases for this customer: " + "; ".join(
                    f"{c.case_id} {c.status} {c.category_code or '-'} – {c.subject}" for c in history))

        outcomes = [f"{c.code} → {c.team or 'reply template'}" for c in categories.values()]
        outcomes.append(NEEDS_TRIAGE)
        if d.status == NEEDS_TRIAGE:
            proposed = NEEDS_TRIAGE
        else:
            proposed = next(o for o in outcomes if o.startswith(f"{d.category_code} "))
        with st.form("confirm"):
            summary = st.text_area("Summary", ai.summary, height=100)
            choice = st.selectbox("Category and team", outcomes, index=outcomes.index(proposed))
            note = st.text_input("Reason for change (if you changed the proposal)")
            submitted = st.form_submit_button("✅ Confirm and save case", type="primary",
                                              disabled=existing is not None)
        if submitted:
            if choice == NEEDS_TRIAGE:
                status, code, team = NEEDS_TRIAGE, d.category_code, None
            else:
                code = choice.split(" ")[0]
                cat = categories[code]
                status, team = (REDIRECT if cat.team is None else ASSIGNED), cat.team
            data = pipeline.case_from_proposal(
                proposal, coordinator=coordinator.strip() or "coordinator",
                summary=summary + (f"\n\nCoordinator note: {note}" if note else ""),
                status=status, category_code=code, team=team,
                account_no=account.account_no if account else "",
                customer_name=account.name if account else "",
            )
            case, created = crm.save_case(data)
            if created:
                st.success(f"Saved **{case.case_id}**: {case.status}"
                           + (f" → {case.team}" if case.team else "")
                           + (" (edited by coordinator)" if case.edited_by_coordinator else ""))
            else:
                st.info(f"Already saved as {case.case_id}.")

with tab_cases:
    cases = crm.all_cases()
    st.subheader(f"Cases in CRM ({len(cases)})")
    if cases:
        st.markdown(md_table(
            ["Case", "Status", "Category", "Team", "Customer", "Subject", "Rule", "Edited", "By",
             "Created"],
            [[c.case_id, c.status, c.category_code, c.team, c.account_no, c.subject, c.rule_id,
              "yes" if c.edited_by_coordinator else "no", c.coordinator, c.created_at]
             for c in cases],
        ))
        edited = sum(c.edited_by_coordinator for c in cases)
        st.metric("Proposals accepted without edits", f"{len(cases) - edited}/{len(cases)}")
    else:
        st.caption("No cases yet.")
