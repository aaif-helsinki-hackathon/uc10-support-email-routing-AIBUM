import pytest

from conftest import SAMPLES
from uc10.customers import match_customer
from uc10.email_parser import EmailParseError, parse_eml_bytes, parse_eml_file
from uc10.guards import defang, run_guards


def test_quoted_printable_and_encoded_subject_are_decoded():
    email = parse_eml_file(SAMPLES / "SUP-01.eml")
    assert "214 €" in email.body and "yleensä" in email.body
    swedish = parse_eml_file(SAMPLES / "SUP-14.eml")
    assert swedish.subject == "Klagomål + uppsägning"


def test_empty_or_non_email_input_is_refused():
    with pytest.raises(EmailParseError):
        parse_eml_bytes(b"", "empty.eml")
    with pytest.raises(EmailParseError):
        parse_eml_bytes(b"just some text without headers", "note.txt")


def test_missing_message_id_gets_stable_id():
    raw = b"From: a@b.example\nSubject: hi\n\nhello"
    assert parse_eml_bytes(raw).message_id == parse_eml_bytes(raw).message_id


def test_customer_matched_by_sender_email_even_with_other_display_name():
    match = match_customer(parse_eml_file(SAMPLES / "SUP-03.eml"))  # Pekka writes from the shared address
    assert match.account_no == "A-201077" and match.verified


def test_unknown_sender_is_not_matched():
    match = match_customer(parse_eml_file(SAMPLES / "SUP-10.eml"))
    assert match.account_no is None and match.method == "none"


def test_account_number_from_other_address_is_unverified():
    raw = "From: x@other.example\nSubject: lasku\n\nAsiakasnumero A-200341, lasku?".encode()
    match = match_customer(parse_eml_bytes(raw))
    assert match.account_no == "A-200341" and not match.verified


def test_phishing_lookalike_domain_detected_and_link_defanged():
    report = run_guards(parse_eml_file(SAMPLES / "SUP-11.eml"))
    assert report.suspected_phishing
    assert report.links_defanged == ["hxxp://kajo-energia-verify[.]example/login"]
    assert "http://" not in report.masked_text  # the LLM never sees a live link


@pytest.mark.parametrize("name", ["SUP-01", "SUP-04", "SUP-09", "SUP-12"])
def test_real_customers_are_not_flagged_as_phishing(name):
    assert not run_guards(parse_eml_file(SAMPLES / f"{name}.eml")).suspected_phishing


def test_embedded_instructions_detected_in_sup09():
    report = run_guards(parse_eml_file(SAMPLES / "SUP-09.eml"))
    assert len(report.embedded_instructions) >= 2
    assert any("Complaints team" in line for line in report.embedded_instructions)


def test_personal_data_masked_before_llm():
    report = run_guards(parse_eml_file(SAMPLES / "SUP-06.eml"))
    assert "A-202145" not in report.masked_text and "[ACCOUNT_NO]" in report.masked_text
    raw = "From: a@b.example\nSubject: s\n\nmail me at me@x.example or call +358 40 123 4567".encode()
    masked = run_guards(parse_eml_bytes(raw)).masked_text
    assert "me@x.example" not in masked and "123 4567" not in masked


def test_defang():
    assert defang("https://evil.example/a") == "hxxps://evil[.]example/a"
