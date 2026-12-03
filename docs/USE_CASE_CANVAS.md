# Use-case specification / GenAI Product Canvas

Project: UC10 · Support email review and routing (Kajo Energia Oy, synthetic)

## Users

- **Support coordinators** (primary): review each incoming email, confirm the summary, category and team.
- **Support teams** (Laskutus-tiimi, Sopimus-tiimi, Mittaus-tiimi, Digi-tuki, Lataus-tiimi, Aurinko-tiimi, Tietosuoja, Asiakasreklamaatiot): receive cases with a clean summary.
- **Security contact**: receives a note for suspected phishing.
- **Customers**: faster, correct handling; outage reports get the right answer at once.

## Current problem

A coordinator reads every support email, writes a summary, picks a category and decides
which team handles it. At volume this is slow; routing depends on the person, so similar
emails end up with different teams and cases bounce between teams. Multi-topic and unclear
emails are easy to route wrongly, outage reports reach the wrong company, and emails can
carry phishing or text that tries to manipulate an automated system.

## Expected benefit

- Less coordinator time per email (target to validate: from several minutes of reading and writing to under one minute of review).
- More consistent routing: lower re-routing rate between teams (first-time-right).
- Unclear, multi-topic and suspicious emails caught early instead of mis-routed.
- Protection against manipulative email content (embedded instructions have no effect).
- Indicators: handling time per email, re-routing rate, share of proposals accepted without edits (logged automatically), triage share, time to first response.

## Inputs

- Customer support email (.eml; Finnish, Swedish or English).
- Customer list (account, name, email, product) – `context-data/reference-data/customer_list.csv`.
- Routing list (categories, responsible teams, what each covers) – `routing_list.csv`.
- Routing rules R1–R7 – `routing_rules.md` (implemented in `solution/uc10/rules.py`).
- Outage reply template FI/EN/SV – `context-data/templates/outage_redirect_template.md`.
- The coordinator's corrections and confirmation.

## Process

1. Coordinator uploads the email (UI) or a folder is processed in batch.
2. Local checks, no AI: decode the email, match the customer, check for phishing and embedded instructions, defang links, mask email/phone/account numbers.
3. GAIK `extract_fields`: English summary, language, main topic, second separate topic, complaint / GDPR / phishing / embedded-instruction / missing-attachment flags, each with an evidence quote checked by GAIK source tracing.
4. GAIK `classify_text`: probability per category (confidence).
5. **Decision point – routing rules R1–R7** (plain code): assign to a team, *Needs triage* (multi-topic, unclear, low confidence, unknown sender, phishing, AI unavailable) or outage redirect with template.
6. **Human check:** coordinator selects the customer account, sees evidence, warnings and earlier cases of the customer, corrects summary or team, confirms.
7. One case is saved in the CRM (assigned or *Needs triage*), with the AI proposal stored next to the final decision.

## Outputs

- Reviewed English summary, category, assigned team or *Needs triage* status, CRM case reference (CASE-YYYY-NNNN) – used by the support teams.
- Outage reply draft in the customer's language – sent by the coordinator.
- Security note for suspected phishing – for the security contact.
- Batch: `routing_results.csv`, `proposals.json`, one Markdown case card per email; `evaluation/results.md`.

## Adoption

Operated by the support coordinators; the routing list and thresholds are owned by the support
lead and edited as CSV/TOML without code changes. Production needs mailbox integration (e.g.
Microsoft Graph), the real CRM API, single sign-on and an approved model provider in the EU.
Rollout in shadow mode first. Details in [ADOPTION.md](ADOPTION.md).

## Risks and mitigations

| Risk | Mitigation | Status |
|---|---|---|
| Wrong routing by the model | Rules decide from typed signals; confidence threshold → triage; coordinator confirms every case | Implemented |
| Prompt injection in emails | GAIK SourceMaterial wrapping; fixed output schema without priority/status; rules never read text; instructions shown to coordinator | Implemented, tested |
| Phishing reaches staff | Lookalike-domain, link and urgency heuristics independent of the model; links defanged and never opened; security note | Implemented, tested |
| Personal data sent to a model | Emails, phone and account numbers masked; sender matching done locally; Aitta (Finland) option | Implemented (names are not masked: limitation) |
| Hallucinated summary | Evidence quotes with GAIK source-tracing verdicts shown to the coordinator | Implemented |
| Model or API outage, rate limits | Retries; on failure the email goes to *Needs triage*, never assigned silently | Implemented, tested |
| Duplicate cases | One case per Message-ID | Implemented, tested |
| Over-reliance on AI | Confirm step mandatory; edit rate monitored; staff training | Implemented / proposed |
