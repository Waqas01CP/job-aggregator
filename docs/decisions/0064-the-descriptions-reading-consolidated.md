---
status: accepted
topic: filtering
description: The description's reading in one record, consolidating ADR-0058 at its eighth amendment. Every text field read once at fetch, and again from the saved posting when a reader changes, for four derived values: the years asked, the places a right to work is required in, an on-site flag, and who reads the application, an agency first. More than three years drops; a decimal figure and years in other languages left unread, by decision; two more wordings of a work-authorisation requirement read. Supersedes ADR-0058.
date: 2026-12-22
decision-makers: Waqas Sharif
# consulted:
# informed:
---

# ADR-0064: The description's reading, consolidated, with an agency first and two more authorisation wordings

## Context and Problem Statement

ADR-0058 decided on 2026-10-03 that every text field a source gives is read once, at fetch, with deterministic phrase patterns, and that only derived values are kept on the row: the years of experience asked, the places a right to work is required in, and a flag that the role is on site, with a posting asking more than three years dropped. It holds seven Changes rows: the commit guard its Confirmation named, built, and that clause annotated; on-site wording widened for Manatal's postings; a line opening the role to graduates read over the whole description; Senior postings reaching the years rule; stored postings re-read when a reader changes; and a fourth value, who reads the application.

Four more decisions bear on it.

- **An agency first, 2026-11-23 UTC.** The fifth audit's F7 found that the order in which `Who reads` picks its one label read an agency's own founder or engineer, writing in the first person on behalf of a client, as a founder or an engineer: the labels he uses to find a posting such a person reads. It was latent. Over 27,510 saved descriptions, none gave grounds for both an agency and a founder or an engineer.
- **Decimal years, 2026-12-22 UTC.** The reader does not read a figure with a decimal, so a posting asking 4.5 or more years is kept today. Measured by the implementing seat on 2026-11-23 over 44,926 saved descriptions: 50 state a decimal number of years, 0.11%; admitting one decimal place, read as its whole part, the reader would read a new figure in 39, and 1 kept posting's verdict would change. His rule of 2026-11-23 for such a case was that a change touching one or two postings in a thousand must justify its cost, so nothing was built and the chat recommended leaving it. On 2026-12-22 he agreed that 3.5 is over his limit and chose to leave decimals unread all the same.
- **Two work-authorisation wordings, 2026-12-22 UTC.** His question of 2026-11-23, why postings saying the role must be in the United States reach `Jobs`, led the implementing seat to count 51 kept postings whose text states a place restriction their source's place field does not: 15 closed to him in substance, 32 ambiguous and 4 wrongly matched, so no phrase rule over places is safe. Two of the 15, though, are not place statements but work-authorisation requirements, which this reader exists to read, worded in two ways it does not match: one requires the candidate to prove a right to work in the United States, the other requires both residence there and the right to work there. One of the two was in `Jobs`.
- **Years in other languages, 2026-12-22 UTC.** 14 kept rows ask four or more years in Portuguese, German, Spanish or French, which the reader does not read. Each is written wholly in that language, and he rejects such a posting with the "language requirement" reason he added on 2026-11-23 (ADR-0062's Changes).

A row on ADR-0058 for any of them would be its eighth, the Decision Record Standard's supersession trigger (ADR-RULES), which fires when it is met, in his words of 2026-09-28 (ADR-RULES): "when the conditions are met only then the consequence will trigger and there is no near so just do it." This record consolidates ADR-0058 and adds the four.

The tensions are ADR-0058's: a pattern that misreads drops a job he can take, a pattern that misses keeps one he cannot, and the employer's words cannot be republished. To them the decimal adds his own cost rule against his own reading of his limit, which he settled for the rule.

## Decision Drivers

- Each requirement read is one the operator has said stops him, so leaving it unread shows him jobs he cannot take.
- Nothing he can take may be lost to a misreading, so every pattern fails toward keeping and is measured before it is switched on. His caution, 2026-10-19: "have to be careful as to not drop even a single post as that might be a legitimate job that i might be eligible to apply for."
- The employer's words never reach the public branch, in any form.
- Every rule is named and deterministic (ADR-0010), and every threshold is configuration (ADR-0031).
- A label exists to tell him who stands between him and the employer.

## Assumptions

Carried from ADR-0058:
- Phrase patterns read these facts well enough to act on. **Measured** before the first rules were switched on, over the 1,708 postings then on the private full branch: of the 50 that passed every rule but age, 7 dropped, 6 for asking five or more years and 1 Lahore role whose description says it is on site, and none was newly kept. Every pattern since has been measured over every saved description before it was switched on.
- Three years is the most he will consider. **Stated** by the operator: "the most it can say is 3+ and not 4+ years like 3 or 3+ is the max accepted years".
- A preferred figure counts like a required one. **Stated**: "5+ years preferred is already out since the max is 3 or 3+ years".
- A line welcoming fresh graduates sets no minimum, and a posting asking 0 to 1 years with 3 preferred passes. **Stated** on 2026-10-03: "must be 0-1 years experience or a bachelors required and in preferred says 3+ or 3 years ... then this is a pass already".
- Who reads the application is stated in a minority of descriptions. **Measured** by the implementing seat on 2026-10-20 over all 5,750 saved descriptions: a label on 281, a founder on 12.

New:
- A figure with a decimal is rare. **Measured** 2026-11-23 over 44,926 saved descriptions: 50 state one. The seat's breakdown of the figures, which sums to 51, so one description states two: 1.5 thirty-five times, 3.5 nine times, 4.5 and 2.5 twice each, 9.6 twice and 3.6 once; read as its whole part, 1 kept posting's verdict changes. Read as written, 3.5 and 3.6 would be over three as well; how many kept postings that would change is not measured, since nothing is to be built.
- 3.5 years is over his limit of 3, and decimals stay unread. **Stated**, 2026-12-22: "yes 3.5 is more than 3.", his answer to the chat's question whether 3.5 should count as over his limit, put with its recommendation to leave decimals unread; and, asked the same day whether he meant the reader to be built, "i meant to leave it as in 3.5 is above the 3 limit i placed."
- An agency's founder or engineer writing in the first person is rare. **Measured** by the fifth audit, 2026-11-05, over 27,510 saved descriptions: none.
- The two authorisation wordings change few postings. **Measured** 2026-11-23: 2 of the 51 kept postings stating a restriction, 1 of them then in `Jobs`. Over every saved description, **not yet measured**. *(Measured 2026-12-23 over 71,466: 2 drop, neither then in `Jobs`. Changes.)*
- Years stated in another language belong to postings he rejects on language. **Measured** 2026-11-23: each of the 14 such rows is written wholly in that language; and **stated**, his "acceptable" of 2026-12-22 to the chat's recommendation of no rule.

## Considered Options

- Keep ADR-0058 and give it an eighth row.
- One new record per change, each extending ADR-0058.
- Consolidate ADR-0058 with the four.

For decimal years: leave them unread, the chat's recommendation; read a decimal as its whole part, so 3.5 reads as 3; read it as written.

## Decision Outcome

Chosen option: "consolidate ADR-0058 with the four", and for decimal years, "leave them unread".

**Everything below is in force. Where it repeats ADR-0058, that is deliberate, so this record can be read alone.**

**We will read every text field a source gives, once, when the posting is fetched**, with deterministic phrase patterns, **and again from the saved posting whenever this reader, or a rule that reads its facts, changes**, so a stored row is judged on what today's reader finds (ADR-0040).

**We will keep four derived values on the row and nothing else from the text**: the years figures it states; the configured names of the places it requires a right to work, citizenship or residence in; a flag that it says the role is on site; and who reads the application, one label from a configured list. The text stays on the private full branch under ADR-0051.

**We will drop a posting that asks for more than three years** *(five where a founder or engineer reads, since 2026-12-23; Changes)*, required or preferred. A range counts by its low end. **A figure with a decimal is not read**, so a posting asking 3.5 or 4.5 years, though over his limit, stays for him to reject. A line anywhere in the description that opens the role to graduates or freshers sets no minimum for the posting, whatever another line asks. `max_years_experience` is configuration. This rule runs after the level rule, so its count is of relevant roles, and since 2026-10-16 that includes Senior postings, which ADR-0032 no longer drops.

**We will not read years stated in another language.** A posting written in a language he does not work in is his to reject, with the "language requirement" reason.

**We will hand two values to ADR-0057**, which decides eligibility from them: the required places by its authorisation rule, and the on-site flag as a stated workplace. **The requirement reader also reads two more wordings**: a requirement of proof of eligibility to work in a place, and a requirement that the candidate be based in, and authorised to work in, a place. "No visa sponsorship" is never read as a requirement.

**We will give who reads the application one label, the first in this order that the description gives grounds for: an agency, a founder, an engineer, a recruiter, a named person.** An agency writing for a client outranks a founder or an engineer writing in the first person, the agency's own included; a founder who names a recruiter screening first stays a founder. Empty when the description does not say. The roles a first-person writer names are configuration, `config/who_reads.json`. The label says only what kind of person the posting names, never a name or any word of the posting. It drops nothing and is shown in `Jobs` (ADR-0035).

**We will measure each pattern over every saved description before switching it on**, and report what it would drop and what it would newly keep, listed by row wherever it changes what reaches `Jobs`.

**We will describe a description's sentence, never quote it, in anything committed.** Tests, comments, logs and records carry sentences written to the same shape instead. The implementing seat set this on 2026-10-03 after finding employer sentences in its own committed work, and it binds every seat.

### Consequences

ADR-0016's deferred experience rule stays built, as ADR-0058 built it.

The derived values sit on the public branch for employer-board rows, and are shown in `Jobs` as pipeline-owned fields: who reads since 2026-10-20 (`011fd16`), and the years asked, the required places, the on-site flag and a flag for a posting with no description since 2026-11-05 (`285d228`), four days after the November 1 they were due (ADR-0035's Changes). ADR-0011 is clarified rather than changed: a value from a closed vocabulary, a number, a configured place name or a flag, is metadata, and cannot carry an employer's words.

A posting whose description is missing, truncated or unreadable yields no derived values, and is kept, a Senior posting among them. *(2026-12-23: a Senior title drops again on ADR-0032's list before the description is read, his decision; ADR-0032's Changes.)*

A pattern that misses a phrasing keeps a job he cannot take. A pattern that misreads drops one he can, which is why each is measured before it is switched on and why "no visa sponsorship" is excluded by name.

**Leaving decimals unread keeps postings over his limit.** At most those stating 3.5, 3.6 or 4.5, 12 statements in 44,926 descriptions by the counts of 2026-11-23, and 1 kept posting read as a whole part; each is his to reject.

**The two wordings close postings only where they name a place closed to him**, as every requirement does under ADR-0057. They do not touch the other 13 postings the implementing seat found closed to him by a place stated only in their text; those stay his to reject, with a reason, since no phrase rule over places was found safe.

**Agency first changed no label** when it was built on 2026-11-23 (`62bc45d`), the audit having found no description it would change.

The two wordings are decided and not yet built. *(Built 2026-12-23, `ff30541`. Changes.)* They are to be built in Brief 22, measured over every saved description and listed by row before they are switched on, and a stored row is judged again by the re-read.

A posting asking years in another language stays in his table until he rejects it on language.

### Confirmation

**No derived value may be anything but a number, a configured place name, a flag or a label from a configured list.** A test asserts the type and vocabulary of each, and the commit guard refuses description text on the public branch.

**The experience rule's edges**: a range by its low end; preferred counted like required; a fresh-graduate line anywhere setting no minimum; 0 to 1 required with 3 preferred passing; 4 or more dropping. *(For a reader not a founder or engineer; where one reads, 6 or more drops, since 2026-12-23. Changes.)*

**"No visa sponsorship" must never set a required place.**

**Each of the two requirement wordings of 2026-12-22 must set its place.**

**A posting with no description must be kept.**

**An agency writing for a client must be labelled an agency, whoever writes for it, and a founder naming a recruiter must stay a founder.**

**Live only:** each new pattern's measurement over the saved descriptions, reported before it is switched on.

## Pros and Cons of the Options

### An eighth row on ADR-0058

Good, because nothing is rewritten.
Bad, because the eighth row is the supersession trigger, and the rule is that a trigger met fires.

### One record per change

Good, because each change sits in a record of its own.
Bad, because each would extend ADR-0058 by a Changes row there, the binding act ADR-RULES requires, which fires the same trigger, and the reading would be spread across five records.

### Consolidate

Good, because one record states the description's reading in full, today.
Bad, because ADR-0058's history moves to a superseded record and its Changes table.

### Decimals left unread

Good, because 50 statements in 44,926 do not clear his own bar for the cost of a build.
Bad, because a posting asking 3.5 or 4.5 years, over the limit he states, stays in his table for him to reject. Chosen, by his decision.

### Decimals read as their whole part

Good, because it reads "4.5+ years" and drops it.
Bad, because it reads 3.5 as 3 and keeps it, which he has said is over three.

### Decimals read as written

Good, because it applies his limit as he states it.
Bad, because a decimal that is not a number of years could be misread; the list by row before the build ships is where that is caught.

## More Information

**Supersedes ADR-0058**, which carries the pointer back. ADR-0011, ADR-0016, ADR-0032, ADR-0035, ADR-0057, ADR-0059 and ADR-0063 name ADR-0058; their references now mean this record, ADR-0057's annotated to say so on 2026-12-22, as ADR-0063's did for ADR-0059.

**Carried forward from ADR-0058 unchanged:** every text field read once at fetch with deterministic patterns; only derived values kept, the text private; more than three years dropping, required or preferred, a range by its low end; the graduate line; the two values handed to ADR-0057; "no visa sponsorship" never a requirement; every pattern measured before it is switched on; a sentence described, never quoted; a posting with no description kept; and its Confirmation clauses, four of the five leads word for word, with its "Live only:" item; the first lead is carried as its own annotation of 2026-10-19 widened it, to a label from a configured list, and the body of the experience rule's edges gains "anywhere", from its Changes row of 2026-10-16. Its seven Changes rows are folded into the text above as they stand: the commit guard, built 2026-10-03 (`eb0134e`), and the Confirmation clause that named it annotated as wrong when written (2026-10-04); on-site wording as Manatal's postings word it (`ae170fa`, 2026-10-07); the graduate line read over the whole description (`fb4fdb7`, 2026-10-15); Senior postings reaching this rule (2026-10-16, ADR-0032); the re-read from the saved posting (`5cb797d`, 2026-10-16, ADR-0040); and who reads the application (`011fd16`, 2026-10-20). **Changed:** who reads' order, an agency first; and two requirement wordings read. **Decided and left as built:** decimal figures and years in other languages, both unread. **Also changed, the chat's, not his:** a measurement is now listed by row wherever it changes what reaches `Jobs`, the practice the chat's briefs have asked of the seat since Brief 20, written here as a rule; "Greenhouse and Lever rows" on the public branch is "employer-board rows", since every employer platform built since writes there; and ADR-0058's Consequence that rows stored before its rules keep their verdict is dropped, stale since the re-read of 2026-10-16.

ADR-0057 decides eligibility from two of these values. ADR-0040 owns the re-read. ADR-0051 keeps the text this reads. ADR-0011 governs what may be public. ADR-0032 answers level, which is a different question from years. ADR-0035 classifies the fields shown in `Jobs`. ADR-0062 holds the reasons he gives, "language requirement" among them. ADR-0049 requires the checks above to be held by tests.

The operator's decisions this record carries: reading the description, 2026-10-02, "high time that we use the description"; the three-year limit and preferred counting, 2026-10-02; fresh graduates, citizenship and security clearance, 2026-10-03; Senior postings and the re-read, 2026-10-16; who reads, 2026-10-19, "this needs switching now as i should know  the founder ones separate as targeting those might yield much better results and people claim that as well."; an agency first, 2026-11-23 UTC, on the chat's recommendation, "5. yes."; and on 2026-12-22 UTC, each put to him with the chat's recommendation: the two wordings, "yes, why would i keep the jobs which i am unable to do anyway as i am filtered out immediately."; decimal years, left unread as the chat recommended, "yes 3.5 is more than 3." and then "i meant to leave it as in 3.5 is above the 3 limit i placed."; and no rule for years in other languages, "acceptable".

Evidence: the implementing seat's report on Brief 21, 2026-11-23, for the decimals, the restrictions stated in text and the other-language rows; the fifth audit's report, `logs/audit/2026-11-05-fifth-audit.md`, F7; the session log `logs/2026-11-23-brief-20-his-decisions-built.md`.

## Changes

| Date | Change | Reason |
|---|---|---|
| 2026-12-23 | **The two requirement wordings built** (`ff30541`): a requirement of eligibility or authorisation to work in a place, its place ending before the words that say it is required, and the same with a comma after "to work in", read for any place. **And a place that ends in a function word is no requirement**: the reader had taken "working in person" as a requirement in "in", and "a", "the", "this" and others likewise, which kept postings whose real requirement was closed, since a requirement the rules cannot read keeps its posting | The implementing seat's report on Brief 22, measured over every saved description (71,466) and the 1,266 postings the layer held, the reader as edited against the reader as committed: 2 postings drop, neither then in `Jobs`, each requiring work authorisation in the United States; 111 readings change in all, almost all junk words gone, no other verdict changing. The junk was found while measuring, on 64 postings in the layer, and is why the posting behind the second wording had reached `Jobs`. Tested on sentences of the same shape for Canada, the European Union, Germany and Spain; four mutations and one re-pointed, all caught. The Confirmation clause on the two wordings is held by those tests (`tests/confirmations.py`, `11957de`, `ff30541`). The re-read ran on the first scheduled run after it, 2026-12-23T19:29Z: 71,603 saved postings read again, none unparseable |
| 2026-12-23 | **Up to five years where a founder or engineer reads**: a posting whose `Who reads` is a founder or an engineer (`technical_readers` in `config/eligibility.json`) is kept asking up to 5 years; for every other reader the limit stays 3, a posting asking 3 still shown and 4 or more dropping (`cc7711f`) | His words of 2026-12-23 (his 24th), through the resume chat's audit and then to the implementing seat: "it is to be kept simple that 3 years for every one of them besides those that are found based or reviewed by people who are technical and not HRs as hrs tend to just filter out on the basis of certain metrics. so where technical people are present and reviewing then it can even go up to 5years." It replaces the resume chat's reading, "3+ years out". Its reach today is small, measured by the seat: `Who reads` names a founder or engineer on 98 of about 80,000 postings fetched and on 5 of 1,410 stored kept rows, none changing verdict |
