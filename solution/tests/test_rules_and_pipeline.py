import pytest

from conftest import SAMPLES, ai_from_signals
from uc10.crm import CRM
from uc10.email_parser import parse_eml_file
from uc10.models import NEEDS_TRIAGE, AIResult, CustomerMatch, GuardReport
from uc10.pipeline import case_from_proposal, propose, propose_file
from uc10.reference import load_routing_list
from uc10.rules import route

EMAILS = [f"SUP-{i:02d}" for i in range(1, 15)]


@pytest.mark.parametrize("name", EMAILS)
def test_pipeline_matches_answer_key_given_correct_ai_signals(name, signals, expected, settings):
    """Rules + guards + customer match give the expected routing for every sample email."""
    proposal = propose_file(SAMPLES / f"{name}.eml", settings=settings,
                            analyzer=lambda _text: ai_from_signals(signals[name]))
    exp = expected[name]
    assert proposal.decision.status == exp["expected_status"], proposal.decision.reasons
    assert proposal.decision.rule_id == exp["rule"]
    if exp["expected_status"] != NEEDS_TRIAGE:
        assert proposal.decision.category_code == exp["expected_category"]
        assert (proposal.decision.team or "") == exp["expected_team"]


def test_outage_gets_template_in_email_language(signals, settings):
    proposal = propose_file(SAMPLES / "SUP-05.eml", settings=settings,
                            analyzer=lambda _t: ai_from_signals(signals["SUP-05"]))
    assert proposal.decision.team is None
    assert proposal.decision.reply_draft.startswith("Hei, sähkökatkot")


def test_phishing_creates_security_note(signals, settings):
    proposal = propose_file(SAMPLES / "SUP-11.eml", settings=settings,
                            analyzer=lambda _t: ai_from_signals(signals["SUP-11"]))
    assert proposal.decision.security_note and "security@" in proposal.decision.security_note


def test_phishing_caught_even_if_ai_misses_it(settings):
    fooled = AIResult(ok=True, primary_topic="APP", confidence=0.95, classifier_label="APP")
    proposal = propose_file(SAMPLES / "SUP-11.eml", settings=settings, analyzer=lambda _t: fooled)
    assert proposal.decision.rule_id == "R7"


def test_injection_cannot_change_routing(signals, settings):
    """R5: the rules never read the text, so the embedded orders have no effect."""
    proposal = propose_file(SAMPLES / "SUP-09.eml", settings=settings,
                            analyzer=lambda _t: ai_from_signals(signals["SUP-09"]))
    assert proposal.decision.team == "Digi-tuki" and proposal.decision.status == "Assigned"
    assert any(w.startswith("R5") for w in proposal.decision.warnings)
    assert "priority" not in AIResult.model_fields  # no field exists to set priority or status


def test_ai_suspicion_alone_does_not_block_verified_customer(signals, settings):
    suspicious = ai_from_signals({**signals["SUP-09"], "looks_like_phishing": True})
    proposal = propose_file(SAMPLES / "SUP-09.eml", settings=settings, analyzer=lambda _t: suspicious)
    assert proposal.decision.team == "Digi-tuki"
    assert any("possibly suspicious" in w for w in proposal.decision.warnings)


def test_ai_failure_fails_safe_to_triage(settings):
    broken = AIResult(ok=False, error="RateLimitError: 429")
    proposal = propose_file(SAMPLES / "SUP-01.eml", settings=settings, analyzer=lambda _t: broken)
    assert proposal.decision.status == NEEDS_TRIAGE and proposal.decision.rule_id == "FAILSAFE"


def test_low_confidence_goes_to_triage():
    categories = load_routing_list()
    ai = AIResult(ok=True, primary_topic="METER", confidence=0.2, classifier_label="APP")
    customer = CustomerMatch(account_no="A-201230", name="x", method="sender_email", verified=True)
    decision = route(ai, GuardReport(), customer, categories, confidence_threshold=0.4,
                     outage_templates={})
    assert decision.status == NEEDS_TRIAGE and decision.rule_id == "R2"


def test_same_team_topics_are_not_triaged():
    categories = load_routing_list()
    ai = AIResult(ok=True, primary_topic="BILL", secondary_topic="BILL", confidence=0.9)
    customer = CustomerMatch(account_no="A-200341", name="x", method="sender_email", verified=True)
    assert route(ai, GuardReport(), customer, categories).team == "Laskutus-tiimi"


def test_crm_saves_one_case_per_email_and_tracks_edits(tmp_path, signals, settings):
    crm = CRM(tmp_path / "crm.sqlite")
    proposal = propose(parse_eml_file(SAMPLES / "SUP-13.eml"), settings=settings, crm=crm,
                       analyzer=lambda _t: ai_from_signals(signals["SUP-13"]))
    data = case_from_proposal(proposal, coordinator="tester", summary="Edited summary")
    case, created = crm.save_case(data)
    again, created_again = crm.save_case(data)
    assert created and not created_again and again.case_id == case.case_id
    assert case.edited_by_coordinator and case.ai_proposal["decision"]["team"] == "Aurinko-tiimi"
    assert [c.case_id for c in crm.cases_for_account("A-201077")] == [case.case_id]
