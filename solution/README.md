# Solution

```bash
pip install -r requirements.txt
cp .env.example .env          # add OPENAI_API_KEY (or AITTA_API_KEY and LLM_PROVIDER=aitta)
python -m pytest -q           # unit tests, no API calls
python -m uc10.cli            # batch: 14 emails -> ../sample-outputs/actual/
python ../evaluation/evaluate.py
streamlit run app.py          # coordinator review UI
```

| Module | Role |
|---|---|
| `uc10/email_parser.py` | .eml → text (quoted-printable, encoded headers, HTML fallback, size limit, stable ID) |
| `uc10/guards.py` | Phishing heuristics, embedded-instruction detection, link defanging, PII masking |
| `uc10/customers.py` | Sender → customer account (email, account number, name), verified or not |
| `uc10/ai.py` | **GAIK** `extract_fields` (with source tracing) and `classify_text`; retries; never raises |
| `uc10/rules.py` | Routing rules R1–R7 and fail-safe, from typed signals only |
| `uc10/crm.py` | Simulated CRM (SQLite), one case per Message-ID, AI proposal kept for audit |
| `uc10/pipeline.py` | Orchestration and case building |
| `uc10/cli.py` | Batch run, CSV/JSON/case cards |
| `app.py` | Streamlit review UI |
| `config/settings.toml` | Provider, confidence threshold, company domain, security contact, paths |

Errors: an unreadable email is refused with a clear message; a failed model call (timeout,
rate limit, missing key) is retried and then sent to *Needs triage* with the reason shown.
