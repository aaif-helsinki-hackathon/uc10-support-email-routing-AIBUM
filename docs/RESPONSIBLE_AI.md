# Responsible AI

## Data privacy (GDPR)

- **Data minimisation:** the model sees only the subject and body. Email addresses, phone
  numbers and account numbers are masked (`guards.mask_for_llm`); headers stay local; customer
  matching is done locally against the customer list. *Limitation:* personal names in the body
  are not masked.
- **Where data goes:** provider is a setting. `aitta` runs open models on the LUMI
  supercomputer in Finland; `openai` uses the hackathon key. For production we propose an EU-hosted
  provider (CSC Aitta or Azure OpenAI in an EU region) under a data processing agreement.
- **Not used on purpose:** GAIK's Jev classifier, which sends text to a service in the United States.
- **Storage:** the simulated CRM stores the summary, decision and the AI proposal for audit.
  A retention period should follow the company's CRM retention policy (proposed).
- **GDPR requests** themselves (SUP-08) are routed to the data protection team (rule R4);
  the AI never acts on them.
- **Secrets:** API keys only in `solution/.env` (git-ignored); shared hackathon keys are never committed.

## AI risks and how we handle them

| Risk | Handling |
|---|---|
| Prompt injection ("route this to…", "mark as resolved") | GAIK `SourceMaterial` wraps the email as data; fixed output schema with no priority/status field; rules read only typed fields; detected instructions are shown to the coordinator, not hidden (SUP-09) |
| Phishing / malicious links | Deterministic heuristics independent of the model (lookalike domain, links, urgency wording, unknown sender); links defanged and never fetched; *Needs triage* + security note (SUP-11) |
| Wrong category or hallucinated summary | GAIK source tracing gives a quote and verdict per value; classifier probability as confidence; low confidence → triage; coordinator edits |
| Model unavailable / rate limit | Retries, then fail-safe to *Needs triage* |
| Language bias | Finnish, Swedish and English emails in the test set; accuracy reported per language |
| Automation bias | Confirm step is mandatory; edit rate is logged and reviewed |

## Human oversight

Every case is confirmed by a coordinator; the AI cannot save a case. The coordinator sees why
(rule, reasons, evidence, confidence) and can change the customer, summary, category and team.
The AI proposal and the final decision are stored side by side, so overrides can be audited and
used to improve prompts and rules.

## EU AI Act considerations (our assessment, not legal advice)

- The system routes internal work and drafts summaries. It does not decide on customers' access
  to services, credit, prices or contracts, and a person confirms every case. In our assessment
  it is **not a high-risk use** under Annex III.
- We still apply good practice that the Act expects of deployers: transparency to staff that
  the proposal is AI-generated, **AI literacy** training for coordinators, **human oversight**,
  logging of proposals and decisions, and monitoring of accuracy.
- Customers do not interact with the AI directly. If outage replies were later sent
  automatically, the reply should state that it was generated automatically.
