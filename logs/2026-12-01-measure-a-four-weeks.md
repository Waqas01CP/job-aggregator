---
type: log
description: The session of 2026-12-01. Measure A over its four weeks, 2026-11-01 to 11-29, met, with the parts Brief 20's decision 1 asked apart; every scheduled fetch run in the window ran and none failed, one contract check cancelled at its timeout; the runs of 11-24 to 12-01, the Startup.jobs check's first week, and Cursor's board answering 404, kept a week; two public lines of 11-23 corrected; and version 1.0.0 declared done by the operator, its test kept as a standing check.
status: current
---

# Measure A's four weeks, 2026-12-01 UTC

Previous log: `2026-11-23-brief-20-his-decisions-built.md`.

| Header | Value |
|---|---|
| Date | 2026-12-01 from about 10:55Z, the same session as Briefs 12 to 21, reopened by the operator |
| Model | claude-opus-5-5 |
| HEAD at start | `6def3a9`, level with `origin/main` |
| HEAD at end | This commit on `main` |
| Mode | **Read-only on the data:** `data` and the private repository's `data` from scratch clones at the run of 2026-12-01T03:38Z; GitHub's Actions API for the runs; two requests to Ashby and three to Cursor's site for its failed board. **No Airtable call** |

**Tags.** `[VERIFIED]` exercised and observed this session. `[INFERRED]` reasoned, not run. `[O]` outside this repository.

## What was asked

Measure A's report, due on 2026-11-29 in a session he opens (Brief 20, decision 1); he opened this one on 2026-12-01 and asked for the work that could not run while the window was closed. Nothing of this seat's runs on a schedule: the report needs the private store, whose token is on his laptop.

## Errors this seat made

- **The Startup.jobs check's first morning was predicted wrongly** in the report on Brief 21, the 11-23 log and `STATE.md`: "about 14 rows marked `Closed`". It marked none, correctly: the sweep marks only rows nobody has classified, and all 14 had a status. Found on 2026-11-24 at 22:30Z, the report and handoff corrected then, the two public lines here.
- **Brief 20's decision 1 names F1's fix as raising Measure A's 90th percentile.** Measured here: it raised the 90th percentile of every posting Himalayas showed, not of the admitted ones (section 1). Where the claim began is not checked: this seat's reports of November are overwritten, and if it began in its addenda of 11-08 to 11-17, the error is this seat's.

## What was done

### 1. Measure A, 2026-11-01T00:00Z to 11-29T00:00Z [VERIFIED]

`tools/measure_a.py`, kept local by his decision of 2026-11-25, over the filtered and seen layers of both data branches. First appearance is the row's first sight, the start of the run that admitted it.

| Population | Rows | Median | 90th percentile |
|---|---|---|---|
| **The window, every admitted posting** | **376** | **6.1 h** | **29.7 h** |
| Without Startup.jobs (Workable has none admitted) | 322 | 6.1 h | 14.7 h |
| 11-01 to 11-05T20:33Z, before November 1's switch landed | 200 | 6.1 h | 14.5 h |
| 11-05T20:33Z to 11-29 | 176 | 9.6 h | 31.7 h |
| 11-05T20:33Z to the evening of 11-09 | 40 | 13.4 h | 30.9 h |
| The evening of 11-09, F1's first whole read | 7 | 4.7 h | 6.5 h |
| 11-10 to 11-29 | 129 | 8.6 h | 32.0 h |

**Met: median 6.1 hours and 90th percentile 29.7, against 24 and 72.**

- **By source over the window:** Himalayas 214 at 6.0 and 11.1; Jobicy 65 at 11.6 and 16.8; Startup.jobs 54 at 30.3 and 36.5; Hacker News 17 at 4.1 and 8.1; We Work Remotely 14 at 2.7 and 13.2; Remote OK 7 at 28.9 and 30.0; Ashby 2, Hacker News' job stories 2, Greenhouse 1.
- **Dateless:** 2 admitted, one Manatal, one Python.org; outside the median, counted. Coverage 376 of 378.
- **Backfill:** the runs in the window backfilled 229 rows, November 1's switch; none admitted was published before its board's first successful run.
- **Day-only dates:** Startup.jobs dates 15 of its 54 admitted at midnight, 6,589 of the 18,083 it showed; Workable 15 of 15, none admitted. Startup.jobs' 30 hours are the source's: every posting it showed reached its API a median 29.9 hours after its date, day-only or not.
- **The rise after 11-05 is Startup.jobs' share,** about one row in four after the switch against one in twenty-five before, at its 30 hours.
- **F1's fix:** the page cap at 130 first ran on the evening of 11-09 and stored the 329 Himalayas postings the cap had left, a median 203 hours old. Over every posting Himalayas showed in the window, its 90th percentile rose from 12.7 hours (to that evening) to 202.7; 14.4 from 11-10. None of the 329 was admitted, the age rule dropping them, so Measure A did not move.

### 2. The rest of version 1.0.0's test, over the same four weeks [VERIFIED]

- **Every scheduled run happens:** 56 of 56 fetch slots, 2 a day for 28 days, all succeeded; none stopped, no board failed, no projection, sweep or private store failure. The evening of 11-23 ran at 00:42Z on 11-24.
- **Contract checks:** 27 of 28 logged. The run of 2026-11-19T15:58Z was **cancelled by its ten-minute job timeout** in its check step; every other day took under a minute. A cancelled check writes no log and no `Health` row, the limit `docs/versions/v1.0.0.md` already records. Why it hung is not tested.
- **He uses the tables:** met in his judgement, his words of 2026-11-23, through the resume chat; nothing classified from about 11-01 to 11-22 by the chat's reading of the run logs (Brief 20) [not re-checked]; on 11-24 the sweep copied 73 rows to not-a-fit and recorded 24 he marked gone.
- **Airtable:** the pipeline's November, 451 calls of its 900.

### 3. The runs of 2026-11-24 to 12-01 [VERIFIED]

Fifteen runs, none failed or stopped, no walk capped, 1 agreement disagreement (11-28). Mornings 245 to 257 requests of 400.
- **The Startup.jobs check:** 14 gone on 11-24, 2 on 11-27, 1 on 11-28, 1 on 11-30, none unanswered; 1 row marked `Closed` on 11-30.
- **Cursor's Ashby board answered 404** on the run of 2026-12-01T03:38Z, having read 87 postings on every run to 11-30; 404 again at about 11:00Z when asked once. Its careers page names no board in its source. Not investigated further; the next runs say whether it persists.

### 4. Corrected

`STATE.md`'s line for the Startup.jobs check and the 11-23 log's Next line, each annotated with the date, as above.

## Version 1.0.0, declared done

**The operator, 2026-12-01 UTC, verbatim:** "also the 1.0.0 can be considered done now. make sure that this is reflected and noted as of today. one thing to keep in mind that this is like a check from now on that it must continue to meet the conditions of the 1.0.0 and not fail as failing is considered a basic version being broken but do not make these conditions something that has to be done everytime a single small component changes and only done when there is enough reason for this to happen and can be a check after major version change such as from 1.0.0 to 1.1.0 or 2.0.0"

Recorded the same day: `docs/versions/v1.0.0.md` (a done line at the top, the four weeks in the test's statuses, a section "The test from now on", a Changes row), ADR-0063's Changes, `STATE.md` and `CAPABILITIES.md`. The record's test is unchanged; it is declared met and given its use from now on. For the architecture chat's review, since records are its to keep.

**Cursor's board:** kept for now, his decision of 2026-12-01: checked again about 2026-12-08. Asked at 15:40Z: no board on Ashby, Greenhouse or Lever under its likely names, and its careers page lists no open positions, so it has not moved. Each failing run writes one `Health` row.

## What is next

- **His and the chat's:** the report's addendum in `briefs/architecture.md`.
- **About 2026-12-08:** Cursor's board, kept until then by his decision; if it still answers 404 and its page lists nothing, propose taking it out of the registry.
- **2026-12-20:** the chat reminds him to rotate `AGGREGATOR_STORE_TOKEN`.
