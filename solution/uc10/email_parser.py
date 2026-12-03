"""Read an .eml file: decode quoted-printable bodies and RFC 2047 headers (stdlib only).

GAIK's parse_document covers PDF, DOCX and plain text but not MIME email, so this small
adapter turns an email into the text that the GAIK operations read.
"""

from __future__ import annotations

import email
import hashlib
import html
import re
from email import policy
from email.utils import parseaddr
from pathlib import Path

from .models import ParsedEmail

URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"')\]]+", re.IGNORECASE)
MAX_EMAIL_BYTES = 2 * 1024 * 1024


class EmailParseError(ValueError):
    """The file is not a readable email."""


def _html_to_text(markup: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", markup)
    text = re.sub(r"(?i)<br\s*/?>|</p>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(re.sub(r"[ \t]+", " ", text)).strip()


def parse_eml_bytes(data: bytes, file_name: str = "upload.eml") -> ParsedEmail:
    if not data or not data.strip():
        raise EmailParseError(f"{file_name} is empty")
    if len(data) > MAX_EMAIL_BYTES:
        raise EmailParseError(f"{file_name} is larger than {MAX_EMAIL_BYTES // 1024} KiB")
    try:
        msg = email.message_from_bytes(data, policy=policy.default)
    except Exception as error:  # noqa: BLE001 - any parse failure is reported the same way
        raise EmailParseError(f"{file_name} could not be read as an email: {error}") from error

    sender_name, sender_email = parseaddr(str(msg.get("From", "")))
    if not sender_email and not msg.get("Subject"):
        raise EmailParseError(f"{file_name} has no From or Subject header; is it an .eml file?")

    body = ""
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is not None:
        try:
            content = part.get_content()
        except Exception:  # noqa: BLE001 - broken charset: fall back to a lossy decode
            content = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
        body = _html_to_text(content) if part.get_content_type() == "text/html" else content

    attachments = [p.get_filename() or "unnamed" for p in msg.iter_attachments()]
    message_id = str(msg.get("Message-ID", "")).strip()
    if not message_id:  # stable ID so the same file never becomes two cases
        message_id = "<sha256-" + hashlib.sha256(data).hexdigest()[:24] + "@local>"

    return ParsedEmail(
        file_name=file_name,
        message_id=message_id,
        sender_name=sender_name.strip(),
        sender_email=sender_email.strip().lower(),
        sender_domain=sender_email.rsplit("@", 1)[-1].lower() if "@" in sender_email else "",
        to=str(msg.get("To", "")),
        subject=str(msg.get("Subject", "")).strip(),
        date=str(msg.get("Date", "")),
        body=body.strip(),
        attachments=attachments,
        links=URL_RE.findall(body),
    )


def parse_eml_file(path: str | Path) -> ParsedEmail:
    path = Path(path)
    return parse_eml_bytes(path.read_bytes(), file_name=path.name)
