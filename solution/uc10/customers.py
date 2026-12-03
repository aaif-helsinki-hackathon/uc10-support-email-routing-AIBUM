"""Match the sender to a customer account. Runs locally: no personal data goes to the LLM for this."""

from __future__ import annotations

import re
import unicodedata

from .models import CustomerMatch, ParsedEmail
from .reference import Customer, load_customers

ACCOUNT_RE = re.compile(r"\bA-\d{6}\b")


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(c for c in text if c.isalnum() or c.isspace()).split())


def _result(customer: Customer, method: str, verified: bool, note: str) -> CustomerMatch:
    return CustomerMatch(
        account_no=customer.account_no,
        name=customer.name,
        product=customer.product,
        method=method,  # type: ignore[arg-type]
        verified=verified,
        note=note,
    )


def match_customer(email: ParsedEmail, customers: list[Customer] | None = None) -> CustomerMatch:
    customers = customers if customers is not None else load_customers()
    by_account = {c.account_no: c for c in customers}

    # 1. Sender address is the one on the account: the only verified match.
    for customer in customers:
        if email.sender_email and customer.email == email.sender_email:
            stated = set(ACCOUNT_RE.findall(email.body))
            note = "Sender email matches the account."
            if stated and customer.account_no not in stated:
                note += f" Email also mentions {', '.join(sorted(stated))}: check."
            return _result(customer, "sender_email", True, note)

    # 2. A known account number in the text, but sent from another address.
    for number in ACCOUNT_RE.findall(email.body):
        if number in by_account:
            return _result(
                by_account[number], "account_number_in_text", False,
                "Account number found in the text, but the sender address differs: verify identity.",
            )

    # 3. Display name looks like an account holder: a suggestion only.
    sender = _norm(email.sender_name)
    if sender:
        for customer in customers:
            holder = _norm(customer.name)
            if sender == holder or (len(sender.split()) >= 2 and sender in holder):
                return _result(
                    customer, "sender_name", False,
                    "Only the sender name matches: verify identity before using the account.",
                )

    return CustomerMatch(note="Sender not found in the customer list.")
