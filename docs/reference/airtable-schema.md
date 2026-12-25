---
type: reference
description: The Airtable display's ten tables and their fields as actually built, who owns each field, the choices they carry, and the five things the Airtable MCP cannot do.
status: current
---

# Airtable schema, as built

Rebuilt 2026-09-18 in the base the MCP now reaches, and verified by reading
every schema back rather than trusting the create calls' replies. Brought
current 2026-09-25T16:12Z for ADR-0050, which supersedes ADR-0046.

**No identifier appears in this file.** Base, table and field IDs are the
operator's secrets and this repository is public. They live in his secrets and
in the session that built them.

**An earlier base was built on 2026-09-17 and is stranded.** It held `Jobs` and
`Jobs test` with thirteen fields. The MCP was later authorised on a different
account, so that base is not reachable from a session and its tables are not
the ones the pipeline uses. Whichever base `AIRTABLE_BASE_ID` names is the
one that counts, and it must be this one.

**Every field has an owner, and the Owner column below is read by a test.**
ADR-0035: the pipeline writes only what it owns, because an upsert or an
update overwrites every field it sends. `tests/test_fitness.py` holds each
writer's field set to this column (ADR-0049), so a field added to the base
must be added here with its owner before the suite passes.

- **pipeline**: written by the projection or the sweep, and recomputed, so a
  wrong value costs a wrong value and nothing else.
- **operator**: set by hand, read by the sweep, never written by the
  pipeline. Losing one loses a judgement that cannot be reconstructed.
- **Airtable**: set by Airtable itself, a clock.

## The ten tables

| Table | Holds | Deletion |
|---|---|---|
| `Jobs` | Production rows projected from the filtered layer | Per ADR-0050: a classified row fifteen days after `Classified at`, a closed row fifteen days after `Closed`, a row the current rules drop at the next sweep, each only once its store holds it |
| `Jobs test` | Rows from a `--test-mode` run only | Same, against its own table |
| `rejected-not-a-fit` | Rightly shown, and he turns it down on finer grounds (ADR-0065) | Fifteen days after `Classified`, once the store holds the outcome |
| `rejected-poor-filtering` | Should not have been shown (ADR-0065). The defect log | Fifteen days after `Classified`, once the store holds the outcome |
| `accepted` | Shortlisted or applied to | **By no clock. A tool the operator runs deletes from Airtable alone, never from the store** |
| `rejected-not-a-fit test`, `rejected-poor-filtering test`, `accepted test` | The sweep's test-mode copies, created 2026-09-24 on the operator's decision D7 | As their production twins |
| `Health`, `Health test` | The pipeline's health: contract findings and run failures, one row each, written by the fetch run (`src/health.py`). Created 2026-10-07 through the connector, on the operator's yes | By no clock. The operator deletes rows by hand; a deleted row is not sent again |

**What the two rejection tables mean, ADR-0065 (2026-12-25).** A row is
**poor filtering** when the pipeline should not have shown it: it lies outside
his broad field however it reached the pool (an HR, finance or sales job, or a
role outside his field matched by an AI word); or a rule in force the day it
was shown should have dropped it and missed (experience over the limit for its
reader, a place or right to work that shuts him out, a seniority word, a
vendor); or it is not an opening at all; or it repeats a posting already
shown. These are the hard gates, what shuts him out or nearly. A row is **not
a fit** when it was rightly shown, inside his broad field and inside every
rule of the day, and he turns it down on finer grounds, led by conditions he
does not yet meet (a stack or a requirement), then an AI sub-domain not his
for now, years within the limit yet more than he wants, seniority in
substance, language, employer or pay. **The experience line is the pipeline's
limit of the day for the posting's reader**: asking more, poor filtering;
asking within it, not a fit. His broad field is `docs/reference/fields.md`. A
measure re-judges each mark under the rules it measures against and never
rewrites one (`src/measure.py`); a duplicate is counted on a line of its own.

*Until 2026-12-25 this file repeated ADR-0043's Context: not a fit, "the role
was correctly surfaced and he chose not to apply. This teaches what to stop
admitting, which is a question about the title pool"; poor filtering, "the
pipeline should not have surfaced it at all". ADR-0065 reads those sentences
through itself and leaves ADR-0043's stores and routing unchanged.*

`Jobs test` and the three test tables exist because ADR-0033 requires a test
run to be incapable of touching production state. Each has its own secret,
and a test ID equal to a production one is refused.

## `Jobs` and `Jobs test`, twenty-one fields

`Title` is the primary field. Airtable requires one and it cannot be removed,
only renamed.

| Field | Type | Owner | Holds |
|---|---|---|---|
| Title | single line text | pipeline | The normalised title, on the operator's decision of 2026-09-23: a trailing " - <city>" equal to the row's own location is removed, because Location lists every city in the group. The raw title stays in the stored layers as `title` |
| Employer | single line text | pipeline | ADR-0026 records how it is derived per source |
| Location | long text | pipeline | Every member's location, one per line. ADR-0037 |
| Link | URL | pipeline | Canonical URL, given or constructed, per ADR-0026 |
| Published | date with time | pipeline | The board's stated publication date. Empty where the platform exposes none |
| First seen | date with time | pipeline | When the pipeline first recorded the posting |
| Order date | date with time | pipeline | Publication date where one exists; empty where none, so a view sorted on it latest first shows a posting without a date after every dated one (the operator's rule, 2026-10-07; first seen, ADR-0007's fallback, until then). Sort on this |
| Board | single line text | pipeline | Source and board, for example `greenhouse:careem` |
| Matched term | single line text | pipeline | The pool term that admitted the row, per ADR-0021 |
| Identity | single line text | pipeline | The pipeline's identity. What ADR-0035's upsert matches on |
| Family | single line text | pipeline | The role family of the matched term, ADR-0038. Created 2026-09-24 |
| Who reads | single line text | pipeline | ADR-0058's fourth derived value, 2026-10-19: who the description says reads the application, one of founder, engineer, agency, recruiter or a named person, the first of those it gives grounds for; empty when it says none. A label only, never a name, an address or any word of the posting. Sent at once, not with the description's four. **Made by the operator by hand**, at no API cost, before the commit that sends it is pushed: a read or write naming a field the table lacks fails the call |
| Closed | date | pipeline | The date the pipeline first saw the posting closed, ADR-0050; empty while open. The sweep writes it and nothing else touches it. Created 2026-09-25 |
| Years asked | number, integer | pipeline | Brief 13: the largest number of years the description asks, from the row's stored facts, never its words (ADR-0011); empty when it asks none, or when a line opens the role to graduates. **Made 2026-10-17, not yet sent**: see below the table |
| Required in | single line text | pipeline | The places the description requires a right to work, citizenship or residence in, as the configuration names them: one requirement's places joined by commas, requirements by semicolons; empty when none. **Not yet sent** |
| On site | checkbox | pipeline | The description says on site or hybrid and offers no remote option. **Not yet sent** |
| No description | checkbox | pipeline | The posting carried no description text, so no description rule could judge it: once Senior leaves the seniority words on 2026-11-01, a Senior posting with none passes on its title alone, and this flags it. **Not yet sent** |
| Status | single select | operator | The operator's classification. See the choices below |
| Reason | single select | operator | ADR-0062, 2026-10-16: his reason, set with `Status`, so it no longer waits for a copy. Its choices are those of `Choice reason` and `Pipeline reason` together. The sweep writes it into a new rejection copy's reason field when the field offers it, fills an empty one, and keeps it in every store record beside the copy's own |
| No. | autonumber | Airtable | ADR-0062: a number Airtable assigns, so a row keeps a number he can quote. No client writes it, and the projection, the read-back, the sweep and the clearing tool each read only the fields they name, so none reads or compares it but the sweep, which copies it into `accepted` as `Jobs No.` |
| Classified at | last modified time, watching `Status` alone | Airtable | When the classification was last set or changed, a clear included. The clock `Jobs` retires classified rows on |

**The description's four are made and not yet sent.** The projection
sends them, and the read-back names them, only while
`description_fields_shown` is on in `config/sweep.json`, since a read or
write naming a field the table lacks fails the call. The seat made them in
`Jobs` and `Jobs test` on 2026-10-17 at about 19:55Z, on the operator's
word, ahead of the switch; a commit turns it on from 2026-11-01 by Brief 13,
when the month has room for the one re-send of every row they cost, about
16 calls at 150 rows.
Nothing recurs after that, because the values are the same each run, with one
trap the comparison handles: **Airtable omits a checkbox that is false**, so
the read-back reads false and empty as the same value, or every row would be
sent again on every run.

`Classified at` was created on 2026-09-20 on both tables and verified by
reading the schema back: its `referencedFieldIds` holds the `Status` field and
nothing else. Read again on 2026-09-25 after `Closed` was created: still
`Status` alone.

Watching `Status` alone is not a detail. A last-modified field watching every
field would move on every projection write, restarting the retention clock
twice a day, and nothing in `Jobs` would ever be deleted. `Closed` is a field
of its own for the same reason.

Like the three `Classified` fields, it displays in the viewer's local zone on
a 12 hour clock and the connector offers no way to change that. The stored
value is a real timestamp returned in ISO, so the sweep's arithmetic is
unaffected.

## `Health` and `Health test`, six fields

Written only when something is wrong or new: a contract finding that is not
"unchanged", and a fetch-run failure. The fetch run writes both, the
contract check's from its logs, so the contract workflow holds no Airtable
secret. Each table's ID comes from its own secret, `AIRTABLE_HEALTH_TABLE_ID`
and `AIRTABLE_HEALTH_TEST_TABLE_ID`; while one is unset its rows wait in the
run logs and nothing fails.

| Field | Type | Owner | Holds |
|---|---|---|---|
| Key | single line text | pipeline | The event's key, unique: what the upsert matches on |
| When | date with time | pipeline | When the check or run that found it ran, UTC |
| Source | single line text | pipeline | `contract check` or `fetch run` |
| Subject | single line text | pipeline | The platform, board or part of the run it concerns |
| Status | single line text | pipeline | What happened: changed, re-baselined, unreachable, check failed, baseline, failed, error, unparseable, not reached, stopped |
| Detail | long text | pipeline | The field and its shapes, or the failure as the run log records it; never a posting's text |

## The three classification tables

All three, and their test copies, carry the ten identifying fields the sweep
copies from `Jobs`, then the one operator field that applies, then
`Classified`. A reason has one home: on day 15 the sweep reads it from the
copy and writes it to the store with the row. What leaves Airtable any
other way is saved first, the operator's D12 of 2026-09-26: a rejection
copy superseded by a status change goes to `removed_copies.json` with its
reason, then is deleted; an `accepted` copy leaves only on its `Delete`,
saved the same way. A cleared status removes nothing. ADR-0050, amended
by D12 for the architecture chat to record.

| Field | Owner | Holds |
|---|---|---|
| Title | pipeline | Copied from `Jobs` |
| Employer | pipeline | Copied from `Jobs` |
| Location | pipeline | Copied from `Jobs` |
| Link | pipeline | Copied from `Jobs` |
| Published | pipeline | Copied from `Jobs` |
| First seen | pipeline | Copied from `Jobs` |
| Order date | pipeline | Copied from `Jobs` |
| Board | pipeline | Copied from `Jobs` |
| Matched term | pipeline | Copied from `Jobs` |
| Identity | pipeline | Copied from `Jobs`; what the store is keyed on and the verify checks |
| Jobs No. | pipeline | `accepted` and `accepted test` only: the row's `No.` in `Jobs`, written by the sweep when it makes the copy, so one number follows the posting (ADR-0062) |
| Choice reason, Pipeline reason or Stage | operator | The one that applies to the table, below |
| Delete | operator | `accepted` and `accepted test` only. A single select whose one choice is yes: the operator's mark to remove the row from Airtable, once it is saved. Empty means keep. The pipeline reads it and never writes it (D12). *(2026-09-30: it has two writers, both his: him in the browser, and his clearing tool acting for him, which sets it on the rows he clears from `accepted` (ADR-0055). No pipeline writer sends it)* |
| Classified | Airtable | Created time: when the copy arrived. The fifteen-day clock of the two rejection tables |

| Table | Its operator field | Choices |
|---|---|---|
| `rejected-not-a-fit` | Choice reason | employer, compensation, stack, recently applied to this employer, seniority in substance, language requirement *(from 2026-11-23, once he has added it)* |
| `rejected-poor-filtering` | Pipeline reason | wrong title match, location wrong, expired at surfacing, experience level, duplicate, not an opening *(ADR-0065, from 2026-12-25, once he has added it: talent pools, job seekers' own posts, internal selections)* *(added by him 2026-12-25 and read back through the connector the same day on this field and its test twin, and on `Reason` in `Jobs` and `Jobs test`; `language requirement` was on `Jobs`'s `Reason` and he added it to `Jobs test`'s then. `Choice reason` was not read)* |
| `accepted` | Stage | shortlisted, applied, gone |

`Stage` on `accepted` is the operator's own distinction. Both values feed
ADR-0044's star and nothing automated reads the difference.

**Since ADR-0062 the sweep writes these operator fields, but only as a
transcription of a value he set in `Jobs` on the same posting**: `Stage`
applied when he sets `Status` to `applied`, raised from empty or shortlisted
and never lowered; a reason from `Reason`, into a new copy or an empty
reason, when the field offers it. It never writes `gone` into `Stage`; he
sets that himself on a posting he had accepted and found dead, and the sweep
records it in `gone.json`. The client refuses any other write to them.
The reason choices are mirrored in `config/sweep.json`, so a choice he adds
here is added there too, or that value is kept in the store only.

## Dates

**Every `dateTime` field is stored with time, ISO date format, 24 hour clock,
and the `utc` time zone.** The pipeline reasons in UTC throughout.

**The three `Classified` fields are the exception, and not by choice.** A
`createdTime` field displays in the viewer's local zone on a 12 hour clock and
the MCP offers no way to change it: `create_field` accepts no options for that
type, and `update_field`'s options accept only a formula. The stored value is
a real timestamp and the API returns it in ISO, so the sweep's arithmetic is
unaffected. Only the display differs, and it is recorded here so nobody reads
it later as an inconsistency somebody chose.

## The choices

- **Status**, on `Jobs` and `Jobs test`: `rejected-not-a-fit`,
  `rejected-poor-filtering` and `accepted`, the names of the tables they
  feed, set by the operator only. Renamed from ADR-0014's `rejected_choice`,
  `rejected_pipeline` and `applied` by the operator in the browser on
  2026-09-24, and `expired_before_review` deleted; read back that day: each
  choice kept its ID, every marked row its meaning, and no `Classified at`
  moved. ADR-0046's `not fit` and `poor filtering` never reached the base.
  Empty means not yet reviewed, and that is what the `To review` view filters
  on. **ADR-0062, 2026-10-16, adds `applied` and `gone`**: `applied` feeds
  `accepted`, its copy made with `Stage` applied; `gone`, for a posting he
  finds dead, feeds no table: the sweep records it in `gone.json` and removes
  the row. **He adds the two options only once the seat says the handling is
  pushed**: before it, a row marked `applied` would get no copy.
- **Reason**, on `Jobs` and `Jobs test`: the choices of `Choice reason` and
  `Pipeline reason` together.
- **Choice reason**, **Pipeline reason** and **Stage**: as the table above
  lists, each on its own classification table; `gone` joins `Stage` with
  `applied` and `gone` in `Status`.

## What the Airtable MCP cannot do

Five limits. The first four were found by trying.

**It cannot add a choice to an existing single select field.** `update_field`
accepts a name, a description and `options`, and `options` accepts only a
formula. There is no path to a `choices` array on an existing field. This is
read from the connector's own schema, not from an attempt, because the schema
rejects the argument before a call is made. It is why ADR-0046's three `Status`
choices are the operator's to add in the browser.

**It cannot delete a field.** There is `create_field` and `update_field` and no
delete. This is why a base's default table is replaced rather than edited: its
default `Status` field collides with ADR-0014's `Status`, field names being
unique case-insensitively, and four other default fields would stay forever.
`create_table` sets the primary field and every other field in one call.

**It cannot create a view.** `list_views_for_table` reads; nothing creates a
grid view. The `To review` view was made by hand in the browser by the
operator and exists as of 2026-09-19, confirmed through the MCP, which lists
it on `Jobs`. Its filter and sort are not readable through the MCP and have
not been verified here; they are specified in step 3 of
`docs/how-to/airtable-token-and-secrets.md` as an empty Status and Order date
newest first. The filter needed no data to set, because "is empty" is an
operator rather than a value in the choice list.

**It cannot set a `createdTime` field's display format**, as above.

**Its own schema documents the `dateTime` time zone wrongly.** It gives `"UTC"`
as the example for an IANA identifier; Airtable's API rejects `"UTC"` with a
422 and accepts `"utc"`.

## Changes

| Date | Change | Reason |
|---|---|---|
| 2026-12-25 | `not an opening` read back on all four fields after he added it; `language requirement` added by him to `Jobs test`'s `Reason`, which lacked it | Read through the connector, 4 calls, at his yes; the `Pipeline reason` row annotated in place |
| 2026-12-25 | The two rejection tables' meaning repeats ADR-0065, ADR-0043's wording kept beneath it as history; `not an opening` joins `Pipeline reason` and so `Reason`, for him to add in the browser, `rejected-poor-filtering` and its test twin before `Jobs` and `Jobs test` | ADR-0065, Brief 24 item 1. The connector cannot add a choice, as below. `config/sweep.json` lists it from the same day: no copy can carry it before `Jobs` offers it, so the order keeps every copy's field able to take it |
| 2026-10-19 | `Who reads` added to `Jobs` and `Jobs test`, single line text, pipeline-owned, sent by the projection from the next run after the operator makes it | The operator's decision of 2026-10-19, in ADR-0058's and ADR-0035's Changes; Brief 17, item 4. Made by hand rather than through the connector, whose schema writes are not shown to count against the month's allowance or not |
| 2026-09-30 | `Delete`'s row annotated: it has two writers, both the operator's, him in the browser and his clearing tool acting for him; no pipeline writer sends it *(this row added 2026-10-01: the annotation was made in Brief 8's commit without one, the fourth audit's F19)* | ADR-0055: the tool sets `Delete` on the rows he clears from `accepted`, so the row's "the pipeline reads it and never writes it" needed its scope, or ADR-0035's ownership check would read the tool as a violation |
| 2026-09-26 | `Delete` on `accepted` and `accepted test`, created through the connector and read back; the copy rules restated | The operator's D12, answering the audit of 2026-09-25's F1: a status change or a clear no longer removes an `accepted` copy, a superseded rejection copy is saved before it goes, and an `accepted` copy leaves Airtable only on his `Delete`, saved first. The descriptions in the base were rewritten the same day (F8) |
| 2026-09-23 | `Title` carries the normalised title | The operator's decision, answering the implementing seat's question after the first test-mode projection. A display row is a group whose Location lists every city, so a raw title naming one city misled; the raw title is kept in the store. Annotated in the table above rather than rewritten |
| 2026-09-23 | The `Status` choices become three, and `expired_before_review` is retired | ADR-0046, on the operator's decision. The pipeline never writes `Status`, so no value on this field is the pipeline's. Field re-read through the connector the same day: the four ADR-0014 values are still what exists |
| 2026-09-22 | `Stage` carried to the accepted store on day 15, like the reason | ADR-0046 extended on the operator's decision |
| 2026-09-22 | Says how a reason reaches the store: read from the copy on day 15, in the same run | ADR-0046 extended on the operator's decision; before it, step 2 read only `Jobs` and no reason would have been stored |
| 2026-09-20 | `Classified at` created on `Jobs` and `Jobs test`, watching `Status` alone, and verified by reading the schema back. A fifth connector limit recorded: it cannot add a choice to an existing single select field | ADR-0046 needs a clock in `Jobs` that moves when a classification changes, which no date field already present does. The three `Status` choices could not be added the same way, so they stay with the operator |
| 2026-09-20 | Deletion column rewritten for ADR-0046's fifteen-day clocks; two pending field changes recorded; the `To review` view recorded as existing; the ADR-0045 and four-secret references brought current | ADR-0046 superseded ADR-0045: classification is a status the operator sets rather than a row he moves, so `Jobs` now deletes classified rows and needs a clock of its own. The pending marks exist because this file describes what was read back from the base, and neither change has been made yet |
| 2026-09-17 | File created. Two tables, `Jobs` and `Jobs test`, thirteen fields each | The schema was built through the MCP and verified by reading it back |
| 2026-09-18 | Rebuilt in a different base, now five tables, and the main table drops two fields | The MCP was authorised on another account, so the 2026-09-17 base is unreachable and stranded; the new base is the one the pipeline will use. The three classification tables are ADR-0043's stores given a surface, and ADR-0045 makes classification a move rather than a status edit, which is why `Pipeline reason` and `Choice reason` moved out of the main table to the table each belongs to. A fourth MCP limit was found: a `createdTime` field's display format cannot be set |
| 2026-09-25 | Rebuilt for ADR-0050: eight tables, fourteen fields on `Jobs`, `Family` and `Closed` added, an Owner column for every field, the `Status` choices as renamed, and the stale "not yet built" passages removed | ADR-0050 superseded ADR-0046 and adds `Closed`; Brief 7 asked for `Closed` to be recorded here. The Owner column makes ADR-0035's ownership a property a test reads (ADR-0049), so a field added later must declare its owner. `Closed` was created on both tables through the connector and read back |
| 2026-10-07 | `Order date` is empty for a posting with no publication date | The operator's rule that no job is skipped for lacking a date and none is shown as newer than it may be; Airtable sorts blanks last in a latest-first sort, by its support documentation. Manatal is the first source with no date |
| 2026-10-07 | `Health` and `Health test` added, six pipeline-owned fields | ADR-0059 requires every contract finding and every failure to reach Airtable; the operator chose one table for both, "general health", if the cost is low |
| 2026-10-16 | `Reason` and `No.` added to `Jobs`, `Jobs No.` to `accepted` and `accepted test`, `gone` and `applied` among the statuses, made by the seat through the connector on the operator's word | ADR-0062 |
| 2026-10-17 | `Years asked`, `Required in`, `On site` and `No description` added to `Jobs` and `Jobs test`, made by the seat on the operator's word and not sent until a commit turns `description_fields_shown` on, from 2026-11-01 | Brief 13, the Senior change's build |
