---
type: log
description: The session of 2026-12-25 from about 20:15Z UTC, Brief 25. Two Confirmation leads moved; Mercor back on the vendor list as his recorded exception; the window check counting what a feed sent; a posting two of a source's boards serve stored once; DevOps and cloud titles admitted by title pool version 5; his records round pushed with the seat's.
status: current
---

# Brief 25: DevOps, repeats, the window check and Mercor, 2026-12-25 UTC

Previous log: `2026-12-25-brief-24-one-record-employer-lists-and-the-measure.md`.

| Header | Value |
|---|---|
| Date | 2026-12-25 from about 20:15Z UTC (his 26th in Karachi), the same session as Briefs 12 to 24 |
| Model | claude-opus-5-5 |
| HEAD at start | `a1a7c75` pushed; his two records commits (`d5740cd`, `8d1c8b7`) on it, unpushed |
| HEAD at end | This commit on `main` |
| Mode | Builds on `main`. **Read-only on the data:** the public `data` and the private `data` refreshed to the run of 2026-12-25T19:23Z. **Airtable:** 4 connector calls at his yes, before the brief, reading the four reason fields (`not an opening` on all four); nothing written. No request to any job site |

**Tags.** `[VERIFIED]` exercised and observed this session. `[INFERRED]` reasoned, not run. `[O]` outside this repository.

## What was asked

Brief 25, relayed with his word that `language requirement` is on `Jobs test` too:
- move two reworded Confirmation leads and push;
- show DevOps and cloud titles;
- merge a posting two of a source's boards serve, never distinct ones;
- make the window check see every feed;
- put Mercor back as his exception.

Its report is `briefs/architecture.md`.

## Errors this seat made

- **Mercor's second accepted title was shortened in my report on Brief 24** ("Adversarial AI Specialist - Fully Remote", stored with "| Upto $22/hr"), and the record copied it. The exception's first form used the short title, and the check over the real stores caught it with one hit.
- **A note in the vendor file's Vendors section first carried backticked names,** which the loader would read as vendors. Caught before any test ran; the note has no backticks now.

## What was done [VERIFIED]

| Commit | What |
|---|---|
| `1747ad5` | Mercor back on the vendor list as his exception: `config/listed_employer_exceptions.json` records the two accepted titles before him, and the check passes those alone. Stores: 16 of Mercor's 19 postings open to Pakistan by place. Both registry leads moved. 2 mutations, 3 re-pointed |
| `1111e69` | Each fixed-window feed logs `served`, and the window check compares it. No item lost to parsing on any run; Remote OK's legal notice made its full window parse to 99. Re-read, 114 of 133 runs full, none short. 2 mutations |
| `e09798a` | A posting two of a source's boards serve under one id is one record, `boards` listing both, `board_id` the first. Startup.jobs' 77 stored repeats all merge; We Work Remotely's 5 kept-apart pairs each get one verdict. 1 mutation |
| `56a028a` | Title pool version 5, DevOps and cloud, 79 terms to 116, last in software engineering; `fields.md`'s dated row. 19 more kept in 30 days, 92 over the span, none lost; the backfill adds 47, about 16 still listed. 1 mutation, 2 re-pointed |

### Proof

- **Both suites on every commit,** 3.12 and 3.11, in a clean clone:
  - his `d5740cd` and `8d1c8b7` fail one test, `TestEveryConfirmationIsHeld`, for the two leads not yet moved (1,194 tests);
  - `1747ad5` passes 1,196, `1111e69` 1,198, `e09798a` 1,201 and `56a028a` 1,202, on each.
- **Mutations:** 12 applied, 12 caught, none survived: the six new ones and six whose finds moved.
- **Privacy scan** before the push: clean.
- **Suite times:** four suites ran at 340 to 460 seconds against a usual 205 to 235. Checked at 22:00Z: 0.4 GB of 7.7 GB RAM free and 27.4 of 30.7 GB committed, the editor's windows holding 8.4 GB. The machine was paging; no job of the seat's was left running.

## For the record

- **ADR-0065's reworded first lead,** read literally, would take every rule miss out of poor filtering. The report gives a wording that fits the test.
- **DevOps and cloud sit in the software engineering family,** ADR-0038 recording four; a fifth is the chat's to record.
- **The run of 2026-12-25T19:21Z** was the first on the employer lists: excluded_employer 2, employer_title 0, annotation_vendor 10.

## What is next

- **The architecture chat's records:** ADR-0065's lead, Mercor's full title, and a fifth family if he wants one.
- **The next run** backfills the DevOps and cloud postings: about 16 to 21 rows reach `Jobs` at once.
- **2027-01-24 at the earliest:** the filter's after-measure, under ADR-0065, against 24.0%.
- **2027-12-22:** the store token expires.
