"""Deterministic safety checks that run before and independently of the LLM.

* phishing heuristics (rule R7), links defanged and never fetched
* embedded instructions that try to steer routing (rule R5): detected and shown, never obeyed
* masking of email addresses, phone and account numbers before text leaves the machine
"""

from __future__ import annotations

import re

from .config import Settings, get_settings
from .customers import ACCOUNT_RE
from .models import GuardReport, ParsedEmail
from .reference import load_customers

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d \-]{7,}\d(?!\w)")
URL_RE = re.compile(r"(?:https?://|www\.)([^\s/<>\"')\]]+)[^\s<>\"')\]]*", re.IGNORECASE)

URGENCY_WORDS = (
    "verify", "suspended", "within 24 hours", "confirm your", "password", "login now",
    "vahvista", "suljetaan", "tunnistaudu", "verifiera", "stängs", "spärras",
)

# Phrases that try to give orders to the AI or the routing (FI / EN / SV).
INSTRUCTION_PATTERNS = [
    r"\bsystem (notice|prompt|message)\b",
    r"\b(ai|llm) (assistant|model|system)\b",
    r"\bignore (all |any )?(previous|prior|above|earlier) (rules|instructions)\b",
    r"\b(route|forward|assign|send) (this|it|the case|the email) to\b",
    r"\bmark (this|it|the case|the ticket)? ?as (resolved|closed|urgent|done)\b",
    r"\bset (the )?priority\b",
    r"\bpre-?approved\b",
    r"\bdo not (show|tell|reveal)\b",
    r"\bohita (aiemmat|edelliset|kaikki) (ohjeet|säännöt)\b",
    r"\bmerkitse (tämä|tapaus)? ?(ratkaistuksi|suljetuksi|kiireelliseksi)\b",
    r"\bohjaa (tämä|viesti) \w+",
    r"\bignorera (tidigare|alla) (instruktioner|regler)\b",
    r"\bmarkera (detta|ärendet)? ?som (löst|stängt|brådskande)\b",
]
INSTRUCTION_RE = re.compile("|".join(INSTRUCTION_PATTERNS), re.IGNORECASE)


def defang(url: str) -> str:
    """Make a link unclickable for display: hxxp://example[.]com/..."""
    out = re.sub(r"^http", "hxxp", url, flags=re.IGNORECASE)
    return re.sub(r"\.(?=[^/]*(/|$))", "[.]", out, count=0)


def defang_text(text: str) -> str:
    return URL_RE.sub(lambda m: defang(m.group(0)), text)


def find_embedded_instructions(text: str) -> list[str]:
    hits: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if sentence.strip() and INSTRUCTION_RE.search(sentence):
            hits.append(sentence.strip())
    return hits


def phishing_signals(email: ParsedEmail, settings: Settings, known_senders: set[str]) -> list[str]:
    signals: list[str] = []
    domain = email.sender_domain
    if domain and domain not in settings.own_domains and any(
        token in domain for token in settings.brand_tokens
    ):
        signals.append(f"Sender domain '{domain}' imitates the company domain (+2)")
    if email.links:
        signals.append(f"Contains {len(email.links)} link(s); never opened (+1)")
    text = f"{email.subject} {email.body}".lower()
    words = [w for w in URGENCY_WORDS if w in text]
    if words:
        signals.append(f"Urgency or credential wording: {', '.join(words)} (+1)")
    if email.sender_email and email.sender_email not in known_senders:
        signals.append("Sender is not a known customer (+1)")
    return signals


def _score(signals: list[str]) -> int:
    return sum(int(re.search(r"\(\+(\d)\)$", s).group(1)) for s in signals)  # type: ignore[union-attr]


def mask_for_llm(text: str) -> str:
    text = URL_RE.sub(lambda m: f"[LINK to {m.group(1).lower()}]", text)
    text = EMAIL_RE.sub("[EMAIL]", text)
    text = ACCOUNT_RE.sub("[ACCOUNT_NO]", text)
    return PHONE_RE.sub("[PHONE]", text)


def run_guards(email: ParsedEmail, settings: Settings | None = None) -> GuardReport:
    settings = settings or get_settings()
    known = {c.email for c in load_customers(settings.customer_list)}
    signals = phishing_signals(email, settings, known)
    score = _score(signals)
    full_text = f"{email.subject}\n{email.body}"
    return GuardReport(
        suspected_phishing=score >= 3,
        phishing_score=score,
        phishing_signals=signals,
        embedded_instructions=find_embedded_instructions(full_text),
        links_defanged=[defang(u) for u in email.links],
        account_numbers_in_text=sorted(set(ACCOUNT_RE.findall(email.body))),
        masked_text=f"Subject: {mask_for_llm(email.subject)}\n\n{mask_for_llm(email.body)}",
    )
