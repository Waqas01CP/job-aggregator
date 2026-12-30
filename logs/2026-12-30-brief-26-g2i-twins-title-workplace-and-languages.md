---
type: log
description: The session of 2026-12-30 UTC, Brief 26. ADR-0065's lead moved; G2i read and put to him; the same role on two sources joined into one display row at 3 days; a title's on-site words read as the workplace; Invisible's other name and his languages on the employer-title list; four facts for the resume chat; an interim reading of the filter; CAPABILITIES.md's figures measured.
status: current
---

# Brief 26: G2i, twins, a title's workplace and his languages, 2026-12-30 UTC

Previous log: `2026-12-25-brief-25-devops-repeats-window-and-mercor.md`.

| Header | Value |
|---|---|
| Date | 2026-12-30 UTC from about 11:10Z, the same session as Briefs 12 to 25 |
| Model | claude-opus-5-5 |
| HEAD at start | `0a66373` pushed; his records commit `6e505fc` on it, unpushed |
| HEAD at end | This commit on `main` |
| Mode | Builds on `main`. **Read-only on the data:** the public `data`, the private `data` and `data-full`, all at the run of 2026-12-30T05:21Z. **Airtable:** one connector read of `Jobs`, 172 rows, kept locally without record ids. No request to any job site |

**Tags.** `[VERIFIED]` exercised and observed this session. `[INFERRED]` reasoned, not run. `[O]` outside this repository.

## What was asked

Brief 26, pasted with no words of his own, so his go: the lead moved and the push; G2i read under ADR-0066; the same role on two boards measured and built at the smallest clean window; a title's workplace words measured and built if clean; Invisible's other names and his two languages; four facts for the resume chat; an interim reading of the filter; the figures. Its report is `briefs/architecture.md`.

## Errors this seat made

- **The keep words' "languages he can work in"** (Punjabi, Sindhi, Pashto, Saraiki) was the seat's own assumption of 2026-12-25, first written in a scratch script at 15:27Z, from no word of his. The change log says so.
- **My Brief 25 forecast of 16 to 21 backfilled rows** used last-seen dates where the closure test decides; 34 reached `Jobs`, 13 retiring as closed more than 15 days and 5 shown marked Closed.
- **My Brief 24 run test read its cassette from the working directory,** which a sweep or projection test leaves in a temporary folder; it failed when those modules ran first. It reads from its own file now.

## What was done [VERIFIED]

| Commit | What |
|---|---|
| `a9f0b95` | ADR-0065's registry entry moved to the lead of 2026-12-29 |
| `d1b61d0` | `dedupe.join_twins`: groups of different sources, same employer and normalised title, published at most 3 days apart, one group a source. Over 773 kept rows: 1 day joins 1, 3 days 18, 7 days 20; none joins postings he judged differently, nor two roles. 2 mutations |
| `740369f` | A title's on site, onsite or hybrid read as the workplace on every source, to close only, never beside remote. Over 1,533 kept rows it drops one, No. 987, which he had marked poor filtering. 2 mutations |
| `a05b7d0` | Invisible's other name, "Meridial Marketplace, by Invisible"; Punjabi, Sindhi, Pashto and Saraiki out of the keep words. 5 more drop (Nos. 1007, 1036, 1037 among them), none he took. 2 mutations |

### Measured, nothing built

- **G2i:** 96 stored postings, 51 titles, from Himalayas and Startup.jobs. Kinds: AI task creation 33, a domain expert's long coding tasks for a frontier model, paid per accepted task, training unpaid; AI research projects 13; coding-agent evaluation 14, senior, all dropped by seniority; talent pools 24; client and own roles 12. His marks: none accepted or applied; not a fit 2, poor filtering 7 (all duplicate), gone 5, aged out 15. In `Jobs` since: 16 poor filtering, wrong title match. Put to him; not added.
- **Item 5:** micro1's and Xperteez's Senior rows are among the 4 the seniority rule removed (the "8" counts each twice, stored on 12-24, deleted on 12-25). Pleno C# has no place at all on Startup.jobs' remote board, so it is open by the rules. N26's description states no workplace and the reader stored none. Of the 47 backfilled, 34 reached `Jobs`: 29 open, 5 marked Closed; about 10 of the open were last fetched in October and November on sources the closure test cannot see absent.
- **Interim reading:** 132 shown since 2026-12-24T05:12Z (51 backfilled), 53 classified under the rules of their day: poor filtering 32 (60.4%), 16 of them G2i; not a fit 21; accepted 0; duplicates 15 apart; 56 unclassified. Over-filtering: 1 of 4,412 raw postings kept then and dropped now, none he took.
- **Figures** at `a05b7d0`: 65 records, 10 superseded; 243 Changes rows across 59; 838 mutations in 118 files; 1,212 tests; 325 commits; 45 logs.

### Proof

- **Both suites on every commit,** 3.12 and 3.11, in a clean clone:
  - his `6e505fc` fails one test, `TestEveryConfirmationIsHeld`, for the lead not yet moved (1,202 tests);
  - `a9f0b95` passes 1,202, `d1b61d0` 1,206, `740369f` 1,210 and `a05b7d0` 1,212, on each.
- **Mutations:** 6 applied, 6 caught, none survived.
- **Privacy scan** before the push: clean.

## After the report: his decisions of 2026-12-30 [VERIFIED]

- **His principle:** no vendor or employer dropped whole where it posts engineering roles or talent pools; keep those, the rest out, starting with G2i as option B.
- **`04ebdff`:** gig markers on the employer-title list, which drop a title whatever keep word it names. G2i's entry drops its AI task-creation, research-project and training gigs: 46 more postings, none he took; its engineering roles and talent pools show. Both suites pass, 1,213 tests on 3.12 and 3.11; 2 mutations, both caught.
- **Over every employer dropped whole:** the seven vendors post gigs alone and stand. EWOR posts founding-team roles, 29 of which would pass if unlisted; put to him, and he kept it excluded the same evening: "ewor should stay dropped for now as they are founding roles which usually requires a higher standard."
- **The date:** his decisions arrived at about 19:00Z on 2026-12-30, his 31st in Karachi. `04ebdff` and `344d29a` first dated them 2026-12-31 in four files; corrected to UTC in the commit after them.
- **His comparison, this month against last,** by his marks as made:
  - November: shown 381, marked 182, accepted 13, not a fit 147, poor filtering 22 (12.1%).
  - December to the 30th: shown 315, marked 180, accepted 12, not a fit 97, poor filtering 71 (39.4%).
  - Most of the rise is remote postings naming no place, shown before 12-24, and G2i.
  - In November he let 137 rows age out unmarked, so the shares aren't counted alike.

## What is next

- **Remote postings that name no place,** most of December's poor filtering: reading their descriptions for a place they are restricted to would be a rule change, his and the chat's to decide, measured first.
- **The architecture chat's records** for this round.
- **2027-01-24 at the earliest:** the filter's after-measure, under ADR-0065.
- **2027-12-22:** the store token expires.
