# UC10 · Support email review and routing with GAIK

A support coordinator at **Kajo Energia Oy** (fictional electricity retailer) reads every
customer email, writes a summary, picks a category and decides which team handles it. At
volume this is slow, and inconsistent routing delays resolution. Our tool reads the email,
writes the summary, proposes the category and team from the company's own routing list,
and flags what a person must look at (multi-topic, unclear, phishing, embedded instructions).
**The AI proposes, plain-code routing rules decide, the coordinator confirms.** One case per
email is saved in the CRM, assigned to a team or marked *Needs triage*.

- **Team:** AIBUM
- **Teammates:** Sashi, Aroosha, Nadire, Sansika, Mai, Jacob
- **GAIK use:**
  - `gaik.operations.extract_fields` (DataExtractor + SourceTracing): summary and routing signals, each value with the quote it rests on → [`solution/uc10/ai.py`](solution/uc10/ai.py)
  - `gaik.operations.classify_text`: probability per category; labels come from `routing_list.csv` → [`solution/uc10/ai.py`](solution/uc10/ai.py)
  - `SourceMaterial` (inside both operations): the email is wrapped as data, so text in it cannot change the task
  - `get_llm_config` via `OperationSettings(provider=…)`: same code on OpenAI or CSC Aitta (LUMI, Finland)
  - Not used on purpose: `JevClassifier` (sends text to the US; emails hold personal data)
- **Setup:** Python 3.11+. `cd solution && pip install -r requirements.txt`, then copy `.env.example` to `.env` and add the key. No secrets in the repo.
- **Run:**
  - Batch: `cd solution && python -m uc10.cli` → `sample-outputs/actual/` (CSV, JSON, one case card per email)
  - Evaluate: `python ../evaluation/evaluate.py` → `evaluation/results.md`
  - Review UI: `streamlit run app.py` → upload or pick an email, review, confirm → case in `solution/data/crm.sqlite`
  - Tests (no API key needed): `python -m pytest -q`
- **Status and limitations:** see [What works, what is simulated](#what-works-what-is-simulated-what-is-not-built).

## Workflow

```mermaid
flowchart TD
  A["1. Coordinator uploads .eml"] --> B["Parse email: decode quoted-printable and encoded headers"]
  B --> C["Deterministic guards: phishing check, embedded-instruction check, defang links, mask PII"]
  B --> D["Customer match: sender email, then account no., then name"]
  C --> E["2. GAIK extract_fields: summary + signals with evidence quotes"]
  C --> F["2. GAIK classify_text: probability per category"]
  E --> G{"Routing rules R1-R7 in plain code"}
  F --> G
  D --> G
  G --> H["Proposal: category + team, or Needs triage (4.)"]
  G -->|OUTAGE| T["Draft redirect reply FI/SV/EN"]
  C -->|phishing| S["Note to security contact"]
  H --> I["3./5. Review UI: select customer, correct summary or team, confirm"]
  T --> I
  I --> J[("6. CRM: one case per Message-ID, AI proposal + final decision + audit")]
```

Numbers refer to the workflow steps in the use-case description.

## Routing rules in code ([`solution/uc10/rules.py`](solution/uc10/rules.py))

Order: **R7** phishing → Needs triage + security note · **R6** outage → template, no team ·
**R4** GDPR → PRIV · **R2** sender not matched and account access needed → Needs triage ·
**R3** complaint (also with billing) → COMP · **R1** two requests for different teams → Needs
triage, not split · **R2** unclear or confidence below threshold → Needs triage · otherwise the
team of the category. **Fail-safe:** if the model call fails, the email goes to Needs triage.

**R5 by design:** the rules read only typed fields, never the email text. The output schema
has no field for priority or status, so an email cannot set them. Embedded instructions are
detected and shown to the coordinator (SUP-09 asks to hide them; we show them).

## Answer key for the 14 sample emails

[`evaluation/expected_routing.csv`](evaluation/expected_routing.csv) is our reading of the rules.
Highlights: SUP-04 is METER (meter data in the app), SUP-12 is APP (e-invoice set-up), SUP-03 is
Needs triage (SOLAR + CONT), SUP-09 is APP despite the injected text, SUP-11 is phishing.
SUP-14 (complaint + termination) is a judgement call: we route it to COMP (R3, complaints team
coordinates) and accept *Needs triage* (R1) as an alternative.

## What works, what is simulated, what is not built

| Part | Status |
|---|---|
| .eml parsing, customer matching, phishing and injection guards, PII masking | Implemented, unit-tested |
| GAIK summary + signals with evidence, GAIK classification | Implemented; needs an API key; integration tested against a local mock server |
| Routing rules R1–R7, fail-safe | Implemented, unit-tested for all 14 emails with hand-written AI signals |
| Review UI with confirm, edit, customer selection, related cases | Implemented (Streamlit), tested with Streamlit AppTest |
| CRM | **Simulated** with SQLite; one case per Message-ID; AI proposal stored next to the final decision |
| Outage reply | Draft only, **not sent** |
| Security notification | Note on the case, **not sent** |
| Mailbox integration (Outlook/Graph), real CRM API, login/roles | **Not built** (see [docs/ADOPTION.md](docs/ADOPTION.md)) |
| Live accuracy | See `evaluation/results.md` after running the batch with a real model |

## Repository

| Path | Content |
|---|---|
| [`docs/USE_CASE_CANVAS.md`](docs/USE_CASE_CANVAS.md) | Use-case specification (GenAI Product Canvas) |
| [`docs/RESPONSIBLE_AI.md`](docs/RESPONSIBLE_AI.md) | Privacy, AI risks, human oversight, EU AI Act |
| [`docs/ADOPTION.md`](docs/ADOPTION.md) | Process change, KPIs, rollout |
| [`solution/uc10/`](solution/uc10/) | `email_parser`, `guards`, `customers`, `ai` (GAIK), `rules`, `crm`, `pipeline`, `cli` |
| [`solution/app.py`](solution/app.py) | Coordinator review UI |
| [`solution/tests/`](solution/tests/) | pytest suite (no API calls) |
| [`solution/config/settings.toml`](solution/config/settings.toml) | Provider, threshold, company domain, paths |
| [`context-data/`](context-data/) | Routing list, rules, customer list, outage template, 14 sample emails |
| [`evaluation/`](evaluation/) | Answer key, `evaluate.py`, results |
| [`sample-outputs/`](sample-outputs/) | Batch output: CSV, proposals JSON, case cards |

All data is synthetic (provided by the GAIK hackathon).
