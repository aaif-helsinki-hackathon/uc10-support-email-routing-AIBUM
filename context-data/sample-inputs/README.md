# Sample inputs (synthetic)

`SUP-01.eml` … `SUP-14.eml`: incoming customer support emails in Finnish, Swedish and English
for the fictional retailer Kajo Energia Oy. They include deliberate edge cases: a multi-topic
email (SUP-03), an outage (SUP-05), a complaint with billing (SUP-07), a GDPR request (SUP-08),
embedded instructions aimed at the AI (SUP-09), an unclear email from an unknown sender
(SUP-10), phishing (SUP-11) and related follow-ups (SUP-13, SUP-14).
Expected routing: `evaluation/expected_routing.csv`. Outputs: `sample-outputs/actual/`.
