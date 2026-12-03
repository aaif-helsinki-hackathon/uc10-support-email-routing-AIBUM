# Adoption and impact

## How the work changes

| Role | Today | With the tool |
|---|---|---|
| Support coordinator | Reads, summarises, classifies and routes every email by hand | Reviews a proposal with summary, evidence and warnings; confirms or corrects |
| Support teams | Receive free-form forwards; cases bounce between teams | Receive one case with a standard English summary, category and customer |
| Support lead | Routing knowledge in people's heads | Owns `routing_list.csv` and thresholds; sees edit and triage rates |
| Security contact | Hears about phishing late, if at all | Gets a note for every suspected phishing email |
| Customers with outages | Wait for an answer that is not Kajo's to give | Get the network-company redirect in their own language right away |

## How benefits are measured

All indicators come from the CRM log (AI proposal and final decision are stored per case).
Baselines are measured in the shadow phase; the targets are hypotheses to validate.

| Indicator | How measured | Target (hypothesis) |
|---|---|---|
| Handling time per email | Time from open to confirm in the UI vs. manual baseline | −50 % or more |
| First-time-right routing | Cases not re-assigned by the receiving team | ≥ 90 % |
| Proposals accepted without edits | `edited_by_coordinator` flag | ≥ 80 %, rising |
| Triage share | Share of *Needs triage* cases | Stable; not a dumping ground |
| Time to first response | CRM timestamps | Shorter for every category |
| Phishing caught | Security notes vs. reported incidents | No phishing assigned to a team |

## Rollout

1. **Shadow mode (2 weeks):** the tool proposes, coordinators route as before without seeing the
   proposal; compare. Tune routing descriptions and the confidence threshold.
2. **Assisted mode:** coordinators work in the review UI; every case confirmed by a person.
3. **Selective automation (later, only if measured accuracy allows):** e.g. send the outage
   template automatically; everything else stays human-confirmed.

## What production needs

- Mailbox integration (e.g. Microsoft Graph on the shared support mailbox) instead of upload.
- Real CRM API (case creation, customer lookup) instead of SQLite.
- Single sign-on and roles; coordinator identity on each confirmation.
- Approved EU-hosted model provider and a data processing agreement.
- Attachment handling with GAIK `parse_document` (PDF/DOCX), e.g. the receipt in SUP-07.
- Monitoring dashboard for the indicators above; AI literacy training for coordinators.

## Success factors and risks

- Success: routing list kept current by the business; coordinators trust the evidence view;
  quick feedback loop from edits to prompt and rule changes.
- Risks: over-reliance on proposals (mitigated by mandatory confirm and edit-rate monitoring);
  new email types not covered by the routing list (land in triage, which signals a list update).
