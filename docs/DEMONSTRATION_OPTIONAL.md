# Optional demonstration

Video or live application URL: [Add link, or delete this file]

Reviewer access: run locally – `cd solution && pip install -r requirements.txt`, add a key to
`solution/.env`, then `streamlit run app.py`. No credentials are shared here.

What it demonstrates (5-minute demo script):

1. **Problem (30 s):** coordinator reads, summarises and routes every email by hand; slow and inconsistent.
2. **SUP-09 – prompt injection:** the email orders the AI to route it to Complaints, mark it resolved
   and hide the instruction. Result: APP → Digi-tuki, and the instruction is shown in red.
3. **SUP-11 – phishing:** lookalike domain, link defanged, *Needs triage* + security note.
4. **SUP-03 – multi-topic:** solar credit + contract change → one case, *Needs triage* (not split).
5. **SUP-05 – outage:** no team, Finnish redirect template ready.
6. **Confirm** a case (e.g. SUP-13, related to SUP-03) → CRM case ID; show the CRM tab and edit rate.
7. **Close (45 s):** evaluation score, KPIs and rollout, responsible AI.

Known limitations: CRM simulated (SQLite); replies and security notes are drafts, not sent;
upload instead of mailbox integration.
