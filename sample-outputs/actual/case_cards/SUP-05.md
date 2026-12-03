# SUP-05.eml: Redirect (template)

| | |
|---|---|
| From | Kahvila Pulla <info@kahvilapulla.example> |
| Subject | Sähköt poikki koko korttelissa! |
| Customer | A-202001 Kahvila Pulla Oy (sender_email) |
| Category | OUTAGE Outages – redirect to grid company |
| Rule | R6 |
| Confidence | 1.00 (classifier: OUTAGE) |
| Language | fi |
| Model | openai / gpt-6-luna / uc10-prompt-v1 |

## AI summary

The customer reports a power outage affecting the entire block in Turku and asks when electricity will be restored.

## Why

- Power outage or grid fault: handled by the local network company. Send the redirect template.

## Reply draft (outage template)

Hei, sähkökatkot ja verkkoviat hoitaa alueesi sähköverkkoyhtiö. Näet häiriökartan ja ilmoitat viasta verkkoyhtiön sivuilla. Kiitos ymmärryksestä! – Kajo Energia

## Evidence (GAIK source tracing)

| Field | Value | Quote in email | Verdict |
|---|---|---|---|
| summary | The customer reports a power outage affecting the entire block in Turku and asks when electricity will be restored. | Meillä on sähköt poikki nyt, koko kortteli pimeänä | reworded |
| language | fi | Milloin tulee takaisin | unchecked |
| primary_topic | OUTAGE | Meillä on sähköt poikki nyt | reworded |
| secondary_topic | NONE | Meillä on sähköt poikki nyt | reworded |

## Email (links defanged)

```
Meillä on sähköt poikki nyt, koko kortteli pimeänä. Milloin tulee takaisin?? Kahvila Pulla, Turku
```
