# Cashless Authorization Evidence Auditor

A hospital waited 80 minutes for a pre-authorization response. Was the insurer's decision late? For synthetic request A1, intake took 20 minutes, the decision took 55 and acknowledgement took another 5. A single turnaround figure hides which team to contact.

This offline Python tool gives an insurance operations analyst one review row per request and stage. It separates intake, insurer processing and delivery, and identifies cases where the evidence cannot support a timing comparison.

## Try the example

Python 3.11–3.13, standard library only. Run from the repository root.

```sh
python audit.py
python -m unittest -v
```

The first command reads [events.csv](events.csv) at 13:00 IST on 1 December 2026 and replaces queue.csv. Compare with [example.csv](example.csv). Run **python generate.py** to recreate the synthetic input.

| At the snapshot | Count | Next step |
|---|---:|---|
| Within time | 3 | Trace the acknowledgements for A3 and A8 that arrived after the decision deadline |
| Late decision | 2 | Review A2 and A9 with the insurer |
| Open past deadline | 1 | Confirm the decision status of A4 |
| Still open within time | 1 | Monitor A5 |
| Evidence on hold | 3 | Resolve missing receipt, conflicting receipts or reversed timestamps |

Two of five completed, comparable decisions exceeded the screening limits. Open cases and evidence holds stay outside that denominator. A repeated event in A8 counts once.

## Run on local exports

Map both systems to the same pseudonymous IDs and concatenate their rows with one UTF-8 CSV header. Keep private data outside version control. Do not include patient names, medical details or policy numbers.

```sh
python audit.py private/log.csv --as-of 2026-12-01T13:00:00+05:30 -o private/review.csv
```

| Column in order | Meaning |
|---|---|
| request | Unique request cycle ID. Start with an ASCII letter or digit. Hyphens and underscores allowed thereafter. Use a new ID for each resubmission. |
| stage | pre for initial authorization or final for discharge authorization |
| event | Hospital sent, insurer received, insurer decision or hospital ack. Use the literal codes sent, received, decision and ack. |
| timestamp | ISO 8601 to whole seconds with Z or a numeric offset, as in the command above |

Valid events after the snapshot are ignored. Equal instants collapse within an event type. Conflicts, malformed timestamps, impossible chronology, missing receipt or acknowledgement without decision trigger a hold. Absent send or acknowledgement times leave the corresponding duration blank. Invalid headers or event codes stop the run. All duration fields use seconds. Deadlines use UTC.

## Interpretation

The [Ministry of Finance update of 26 March 2026](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2245575&lang=2&reg=3) reports IRDAI timelines of one hour for cashless pre-authorization and three hours for final authorization. This screen measures continuous time from recorded insurer receipt to decision, including the exact boundary as timely. It assumes synchronized clocks and applies no pauses. Delivery flags prompt a message trace. An absent decision may also reflect an incomplete export.

Review applicable rules, source logs and request completeness before drawing conclusions. The tool makes no claim decisions or legal findings. The example contains no real patient records.
