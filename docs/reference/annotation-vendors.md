---
type: reference
description: The annotation and data-labelling vendors whose postings are dropped, why the list exists, what it is sourced from, and how thin that evidence is.
status: current
---

# Annotation vendors

Employers whose postings are dropped before the title rule runs, because their
roles are data annotation and labelling work rather than engineering.

The rule matches the **employer** name, not the title, because these vendors
post engineering-sounding titles for annotation work. It runs before the title
rule, so a dropped row is counted as a vendor drop and not as a title miss.

## How the names match

On the employer string, normalised exactly as titles are: lowercase, hyphens,
dashes, underscores and slashes to spaces, commas, parentheses, periods and
colons deleted, whitespace collapsed. A name matches if it appears in the
normalised employer string.

## Vendors

`welo data` · `welocalize` · `innodata` · `aptura` · `welo global` · `imerit` · `mercor`

*Mercor is listed as his exception (ADR-0066, 2026-12-26): two of its postings are among his accepted rows, and he listed it with them before him. The exception and its evidence are in the config folder's listed-employer exceptions file, which ADR-0066's check reads; any other Mercor posting he takes is a hit again. No name in backticks goes in this note: the loader reads every one in this section as a vendor.*

## The evidence, and how thin it is

One census, quoted in `docs/reference/title-pool.md`: 17 of 34 rows in a prior
harvest were Welo Data, Welocalize and Innodata. That is a real measurement of
a real problem, half of one sample, and it is the only measurement there is.

**Nothing has been measured on this pipeline's own boards.** No row fetched by
this pipeline has been dropped by this rule, because none of the eleven
configured boards is one of these vendors. The rule is carried forward against
future boards and against the aggregators, where these employers actually
appear.

Until then, treat this file as a hypothesis that has never fired, rather than
as a filter with a track record.

*(2026-10-21: it has fired. Startup.jobs' measurement of 2026-10-20 dropped
12 postings by these names; and Aptura, the fourth name, met the test below
on a board this pipeline polls: 14 of the 44 postings kept at reading.)*

## What would justify a fourth name

A vendor earns a place when its postings have been seen on a board this
pipeline polls, and the roles are annotation work under an engineering title.
A name added on reputation alone drops an employer that may be hiring
engineers, and a dropped row never reaches the display to be argued with.

The safer direction is the drop log: `tools/title_pool_report.py --dropped`
lists titles the pool rejected, and a vendor posting engineering titles will
show up there first.

## Changes

| Date | Change | Reason |
|---|---|---|
| 2026-12-26 | `mercor` back, as his exception | His words, 2026-12-26 (Karachi; 2026-12-25 UTC), told that the check had taken it off for his two accepted postings, "AI Safety Expert - Red Team - AI Trainer" and "Adversarial AI Specialist - Fully Remote | Upto $22/hr" (the row of 2026-12-25 below, and ADR-0066's Changes from it, quote the second without its pay, the seat's shortening): "leave as i remember correctly that mercor is off limits for pakistan and if in 4 months or 3 months i got 2 jobs then it is not worth it", and to the architecture chat's question whether "leave" meant dropping it, "Yes, drop Mercor". ADR-0066's Changes of 2026-12-26. **What the stores show about Pakistan** (the implementing seat, 2026-12-25 UTC): 19 stored Mercor postings, all from one aggregator; the location rule finds 16 open to him by place, 13 naming Pakistan, and 3 closed; none requires a right to work elsewhere. So its postings do not shut him out by place, and the decision rests on the yield. The exception is recorded in `config/listed_employer_exceptions.json` with those two titles |
| 2026-12-25 | `mercor` removed | ADR-0066's Confirmation, run over the real stores before the employer lists were switched on: two of his accepted rows are Mercor's, "AI Safety Expert - Red Team - AI Trainer" and "Adversarial AI Specialist - Fully Remote", and an employer on this list must have none. Mercor's stored postings the title pool admits are those two alone, so no title pattern is added for it |
| 2026-12-25 | `invisible technologies` removed | ADR-0066, his "3. yes." of 2026-12-25 UTC: it posts Python, Kotlin and software-infrastructure AI-trainer roles beside its language ones, so not every posting of its is outside what he would take. Checked first: none of its 205 stored postings is among his accepted or applied rows, by identity or by employer and title. Its language and subject trainer roles drop by title, in `config/employer_title_drops.json` |
| 2026-12-24 | `volga partners` removed | His principle of 2026-12-24, given through the resume chat's audit and confirmed to the seat: an employer drops only where none of its postings would be good for his career; otherwise by title or kind. He accepted Volga's "Professional & Technical SME \| AI Evaluator \| T2" on 2026-12-05, and the filter measure found today's rules dropping it by this entry. Its domain-expert evaluator titles are to drop by title instead, once the architecture chat has recorded that new rule kind; until then they show |
| 2026-12-23 | `volga partners` added, the operator's decision of 2026-12-23: "then volga can be taken out as they are gigs" | Its 24 stored postings, 23 from Himalayas and 1 from We Work Remotely, first seen 2026-11-01 to 12-20: 23 are AI-evaluation or AI-training gigs for subject experts (finance, law, insurance, music, real estate), on call or freelance; the 24th, an AI/ML engineering role, is in India, which the location rule drops. The name matches no other stored employer. The seat did not add it under the standing rule alone, because he had applied to one of its postings (`Jobs` No. 885); he decided once told. Rows he already classified stay where they are: the sweep removes only unclassified rows a rule drops |
| 2026-09-17 | File created from the constant `ANNOTATION_VENDORS` in `src/filters.py`, with no change to the three names | The list was a tuple in code with a comment saying it was provisional and carried by no record. ADR-0031 requires that a preference live in a versioned file with an audit trail, like the title pool and the seniority list, so this is that file. The names are unchanged, so no filtering behaviour changes with this move |
| 2026-11-09 | `welo global`, `imerit` and `mercor` added, under the operator's standing rule of 2026-11-09 Pakistan time: "the welo global or any other should go as long as it is under the category and is agianst our constraints and goals" | Every employer among the 1,083 rows both filtered layers held on 2026-11-09 was read for the category. Welo Global: 31 of 31 an AI-trainer network listing by language, which `welo data` did not match. iMerit, a data-annotation company: 1, an AI-trainer listing. Mercor: 2, both AI-training gigs, one paid by the hour. Each name matches no other employer stored. Left off as not this category: G2i and Toptal, talent pools posting engineering roles, and Xperteez and Juni, contract engineering; Cocient, one unclear posting, watched |
| 2026-11-08 | `invisible technologies` added, the operator's decision of 2026-11-09 Pakistan time, on his own test for Aptura | Seen on Himalayas, a board this pipeline polls: 88 stored postings, every one a freelance AI-training listing, and 77 more among the postings the cap had left unread. 82 of the 88 came in the batch of 2026-11-01. The match is on the employer, so an engineering role from it would drop too; none has been seen |
| 2026-10-21 | `aptura` added, the operator's decision of 2026-10-21 | Seen on Startup.jobs, a board this pipeline polls: 14 postings, one text in fourteen fields ("Accounting AI Research Contributor", "Legal AI Research Contributor" and so on), each an independent contract of about 4 to 6 weeks, paid by the task, writing Excel tasks and yes-or-no marking criteria to test frontier AI models, asking 3 or more years in that field and no engineering. Kept by the title pool's `ai research`. The operator: "the aptura 14 roles can be left behind as they are of not my domain and simple repetetive work". The name matches inside any employer name; no stored employer but Aptura contains it, checked over every stored layer the same day |
