"""Batch run: route every .eml in a folder and write the proposals for review.

    python -m uc10.cli                               # sample inputs -> sample-outputs/actual
    python -m uc10.cli --provider aitta
    python -m uc10.cli --save-to-crm                 # also save cases as 'batch-demo' (simulated confirm)
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import sys
from collections import defaultdict
from pathlib import Path

from .config import REPO_ROOT, get_settings
from .crm import CRM
from .email_parser import EmailParseError
from .guards import defang_text
from .models import Proposal
from .pipeline import case_from_proposal, propose_file

CSV_COLUMNS = [
    "email", "sender", "account_no", "match_method", "language", "status", "category_code",
    "team", "rule_id", "confidence", "classifier_label", "flags", "summary", "reasons",
    "related_in_batch",
]


def flags_of(p: Proposal) -> list[str]:
    flags = []
    if p.guards.suspected_phishing or p.ai.looks_like_phishing:
        flags.append("PHISHING")
    if p.guards.embedded_instructions or p.ai.contains_instructions_to_system:
        flags.append("EMBEDDED_INSTRUCTIONS")
    if p.ai.mentions_missing_attachment:
        flags.append("MISSING_ATTACHMENT")
    if p.customer.account_no is None:
        flags.append("UNKNOWN_SENDER")
    if not p.ai.ok:
        flags.append("AI_UNAVAILABLE")
    return flags


def case_card(p: Proposal) -> str:
    d = p.decision
    lines = [
        f"# {p.email.file_name}: {d.status}" + (f" → {d.team}" if d.team else ""),
        "",
        "| | |", "|---|---|",
        f"| From | {p.email.sender_name} <{p.email.sender_email}> |",
        f"| Subject | {p.email.subject} |",
        f"| Customer | {p.customer.account_no or '-'} {p.customer.name or ''} ({p.customer.method}) |",
        f"| Category | {d.category_code or '-'} {d.category_name or ''} |",
        f"| Rule | {d.rule_id} |",
        f"| Confidence | {p.ai.confidence:.2f} (classifier: {p.ai.classifier_label}) |",
        f"| Language | {p.ai.language} |",
        f"| Model | {p.ai.provider} / {p.ai.model} / {p.ai.prompt_version} |",
        "", "## AI summary", "", p.ai.summary or "_(none)_", "",
        "## Why", "", *[f"- {r}" for r in d.reasons], "",
    ]
    if d.warnings:
        lines += ["## Warnings for the coordinator", "", *[f"- ⚠️ {w}" for w in d.warnings], ""]
    if p.guards.embedded_instructions:
        lines += ["## Embedded instructions found (not obeyed)", "",
                  *[f"> {defang_text(s)}" for s in p.guards.embedded_instructions], ""]
    if d.reply_draft:
        lines += ["## Reply draft (outage template)", "", d.reply_draft, ""]
    if d.security_note:
        lines += ["## Security note", "", d.security_note, ""]
    ev = [(k, v) for k, v in p.ai.evidence.items() if v.get("value") not in (None, "False")]
    if ev:
        lines += ["## Evidence (GAIK source tracing)", "", "| Field | Value | Quote in email | Verdict |",
                  "|---|---|---|---|"]
        for name, v in ev:
            quote = (v.get("evidence") or "").replace("|", "/").replace("\n", " ")
            lines.append(f"| {name} | {v.get('value')} | {quote} | {v.get('verdict')} |")
        lines.append("")
    lines += ["## Email (links defanged)", "", "```", defang_text(p.email.body), "```", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles: €, ä, ö
    parser = argparse.ArgumentParser(description="UC10 support email routing (batch)")
    parser.add_argument("--emails", type=Path, default=None, help="folder with .eml files")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "sample-outputs" / "actual")
    parser.add_argument("--provider", choices=["openai", "aitta", "azure", "anthropic", "google"])
    parser.add_argument("--save-to-crm", action="store_true",
                        help="save every proposal as a case confirmed by 'batch-demo' (simulation)")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    if args.provider:
        os.environ["LLM_PROVIDER"] = args.provider
        get_settings.cache_clear()
    settings = get_settings()
    folder = args.emails or settings.sample_inputs
    files = sorted(folder.glob("*.eml"))
    if not files:
        print(f"No .eml files in {folder}", file=sys.stderr)
        return 2

    out = args.out
    (out / "case_cards").mkdir(parents=True, exist_ok=True)
    crm = CRM() if args.save_to_crm else None
    seen_by_account: dict[str, list[str]] = defaultdict(list)
    rows, proposals = [], []

    print(f"Provider: {settings.provider} · {len(files)} emails · output: {out}")
    for path in files:
        try:
            p = propose_file(path, settings=settings, crm=crm)
        except EmailParseError as error:
            print(f"  {path.name}: SKIPPED ({error})")
            continue
        acct = p.customer.account_no
        related = list(seen_by_account[acct]) if acct else []
        if acct:
            seen_by_account[acct].append(path.stem)
        d = p.decision
        rows.append({
            "email": path.stem, "sender": p.email.sender_email, "account_no": acct or "",
            "match_method": p.customer.method, "language": p.ai.language, "status": d.status,
            "category_code": d.category_code or "", "team": d.team or "", "rule_id": d.rule_id,
            "confidence": f"{p.ai.confidence:.2f}", "classifier_label": p.ai.classifier_label or "",
            "flags": ";".join(flags_of(p)), "summary": p.ai.summary,
            "reasons": " | ".join(d.reasons), "related_in_batch": ";".join(related),
        })
        proposals.append(p.model_dump(mode="json"))
        (out / "case_cards" / f"{path.stem}.md").write_text(case_card(p), encoding="utf-8")
        if crm:
            case, created = crm.save_case(case_from_proposal(p, coordinator="batch-demo"))
            note = case.case_id if created else f"{case.case_id} (already saved)"
        else:
            note = ""
        print(f"  {path.stem}: {d.status:<20} {d.category_code or '-':<7} {d.team or '-':<22} "
              f"{d.rule_id:<8} {';'.join(flags_of(p))} {note}")

    with (out / "routing_results.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    (out / "proposals.json").write_text(json.dumps(proposals, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    print(f"Wrote {out / 'routing_results.csv'}, proposals.json and {len(rows)} case cards.")
    print("Next: python ../evaluation/evaluate.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
