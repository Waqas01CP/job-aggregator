---
status: accepted
topic: display
description: What the two rejection tables mean. Poor filtering is a posting the pipeline should not have shown, outside his broad field or past a rule of the day; not a fit is one rightly shown that he turns down on finer grounds. The experience line, the reasons, how a measure reads marks across a rule change, and where his field list lives.
date: 2026-12-25
decision-makers: Waqas Sharif
# consulted:
# informed:
---

# ADR-0065: What poor filtering and not a fit mean

## Context and Problem Statement

`rejected-poor-filtering` is how the pipeline's filtering is measured, and `rejected-not-a-fit` how finely what it shows matches him. ADR-0043 named the two in its Context only: not a fit, "the role was correctly surfaced and he chose not to apply. This teaches what to stop admitting, which is a question about the title pool"; poor filtering, "the pipeline should not have surfaced it at all". `docs/reference/airtable-schema.md` repeats it. Neither says how coarse a miss must be to count as the pipeline's, so a measure taken across a rule change cannot tell whether the filter improved or the line moved.

The implementing seat set a baseline of the filter on 2026-12-24 (postings first seen 2026-11-05 onward: 367 admitted, 272 classified, poor filtering 30.1%, accepted 6.6%, not a fit 63.2%) *(30.1% counts duplicates inside poor filtering; read by this record under its own day's rules it is 24.0%, the seat's measure of 2026-12-25, `8f517bf`, and the after-measure compares with 24.0%. Changes.)*, its after-measure due no earlier than 2027-01-24. Both need one fixed reading of the two tables.

The tensions: a definition tied to the rules in code moves whenever a rule changes; one tied to his sense of match cannot be computed; and his field will change while the measure must stay comparable.

## Decision Drivers

- A row's table must be checkable against the rules of the day it was judged.
- His requirements change; the definition must not change with them.
- A mark is never rewritten (ADR-0043, ADR-0003).
- Nothing may be computed from his sense of match.

## Assumptions

- The match percentages he gives are guidance, not data. **Stated** by him, in his definition of 2026-12-25.
- Reasons are labels only: no rule reads a reason's name, and the sweep copies a reason into a copy's field only where the field offers it, so adding one changes no behaviour. **Measured** by the implementing seat, its report on Brief 23, section 12.

## Considered Options

- Keep ADR-0043's wording.
- Poor filtering as anything his requirements exclude, encoded or not (the seat's first wording, 2026-12-24).
- His line between a crude miss and a finer one, anchored to the rules of the day.

## Decision Outcome

Chosen option: "his line between a crude miss and a finer one, anchored to the rules of the day".

**We will mark a row poor filtering when the pipeline should not have shown it**: it lies outside his broad field however it reached the pool (an HR, finance or sales job, or a role outside his field matched by an AI word); or a rule in force the day it was shown should have dropped it and missed (experience over the limit, a place or right to work that shuts him out, a seniority word, a vendor); or it is not an opening at all; or it repeats a posting already shown. About a 0 to 10% match, in his words.

**We will mark a row not a fit when it was rightly shown and he turns it down on finer grounds**: inside his broad field and inside every rule of the day, but with a stack he lacks, years within the limit yet more than he wants, an AI sub-domain not his for now (finance AI, robotics and computer vision are his examples), seniority in substance, language, employer or pay. About a 30 to 40% match, in his words. *(Since 2026-12-25 it leads with conditions he does not yet meet, and the percentage is dropped; Changes.)*

**We will draw the experience line at the pipeline's limit of the day for the posting's reader**: shown while asking more than the limit, it is poor filtering; asking within it, it is not a fit.

**We will add `not an opening` to poor filtering's reasons**, for talent pools, job seekers' own posts and internal selections, and keep `duplicate` there, counted on a line of its own in any measure of match. No new table.

**We will never rewrite a mark.** A measure re-judges each classified row under the rules in force the day it was shown; a later rule is measured on such rows as its test set. *(Worded so 2026-12-26; Changes.)* When a finer ground becomes a rule, its older not-a-fit rows become that rule's test set; poor-filtering marks made under a rule since loosened leave the later measure.

**We will keep his broad field, and the sub-domains he does not want for now, in a dated reference file**, `docs/reference/fields.md`, each change a row, so every measure names the field list it used. The fields are his and change; this record does not.

### Consequences

Poor filtering's share falls only as the crude rules improve. Not a fit's falls only when he turns a finer ground into a rule, which moves that ground's later misses into poor filtering.

ADR-0043's two Context sentences read through this record; its stores and routing are unchanged.

The seat's first wording, that poor filtering is anything his requirements exclude, is set aside: a sub-domain he does not want is not a fit.

Two of the resume chat's final audit verdicts move: S-PRO's and beehiiv's asks of 3 years are within the limit, so not a fit.

A measure must name the rules and the field list of its day, or it cannot be compared with another.

Until `docs/reference/fields.md` holds his broad field in his words, a measure cannot class a row as outside his field by rule; such rows stay as he marked them.

### Confirmation

**A posting the rules of its day drop must count as poor filtering in the measure; one within every rule keeps his mark, unless that mark names a rule whose line the posting is within by what that rule read.** *(Reworded 2026-12-26 and 2026-12-29; Changes.)* A test of the measure on made-up rows: one asking more than its reader's limit, one asking within it, one outside the field list, and one in a sub-domain he does not want.

**A measure must never rewrite a mark.** It reads the stores and writes only its own report.

**Live only:** the after-measure due no earlier than 2027-01-24 names the rules and the field list it used.

## Pros and Cons of the Options

### Keep ADR-0043's wording

Good, because nothing changes.
Bad, because it calls the title pool's misses not a fit, which his definition calls poor filtering, and it names no line, so the measure cannot be read across a rule change.

### Anything his requirements exclude

Good, because it is one simple test.
Bad, because it makes every finer judgement a pipeline defect, so poor filtering would measure his taste rather than the filter. The seat withdrew it.

### His line, anchored to the rules of the day

Good, because each mark can be checked against named rules and a named field list, and the line moves only when he moves it.
Bad, because a measure must keep the rules and field list of every day it compares. Chosen.

## More Information

His definition, verbatim as the implementing seat relayed it (2026-12-25, Karachi; the omission is the seat's): "poor filtering takes out the generalized and broad and obvious posts such as having too much experience or a hr job title or a finance job meaning that which matches 0-10% meaning which is of not my broad field to begin with let alone niche field or specialization field. ... as for not a fit is for those where me and the job matches like 30% or 40% but it really does not fit like some stacks that i do not have or more than enough experience like 3+ years or a field such as finanace ai engineer which is of not mine for now or robotics or computer vision. so poor-filtering is the crude version like broad field while not a fit is finer version like niche or sub domains within AI like robotics or computer vision. these fields are just examples."

The chat's proposal, answering the seat's eight open questions, was put to him on 2026-12-25; his words: "1. approved." The broad field itself was asked and not yet answered. *(Answered 2026-12-25: extracted from his master CV and approved by him; Changes.)*

ADR-0043 owns the stores. ADR-0064 and `config/eligibility.json` set the experience limits the line follows. `docs/reference/airtable-schema.md` is to repeat this record.

## Changes

| Date | Change | Reason |
|---|---|---|
| 2026-12-25 | **Three lines settled, the working unchanged.** The experience line stays at the pipeline's limit for the posting's reader: an FDE role asking 5 years minimum is poor filtering where its reader's limit is 3, and not a fit where a founder or engineer reads. **Not a fit leads with conditions he does not yet meet**, a stack or a requirement (Kubernetes and DevOps on an AI engineer role, his example), then a sub-domain not his for now and the other finer reasons; its match percentage is dropped, his two figures disagreeing and nothing computing them. **Poor filtering is the hard gates**, what shuts him out or nearly. **His field list is extracted from his master CV and approved by him before it is saved**, naming fields only and never his skill levels, since the repository is public, each change a dated row. A C# role shown inside software engineering is not a fit | His words, 2026-12-25 UTC. On poor filtering: "this is correct as essentially those that are hard gates which just shuts me out or near shutting". On not a fit: "these are not those that i do not want right now as this is a part of it but the main is that conditions or something that i currently do not posses. for example, an ai engineer job which is similar to what i do but it has kubernetees and devops etc essentially which i do not have i.e. it is at 60% match lets say and i know i wont be able to do it or perhaps FDE role which requires 5 years min exp." On C#: "if C# is not poor filtering logically and overall to ADRs so far then it can be not a fit type." Asked by the chat which rule decides the FDE example: "Keep the limit line"; how not a fit should read: "Lead with conditions, no %"; on the field list, he named his master CV, read only, and approved the chat's draft, "1. approved", embedded and firmware software outside, "no it is not." (`docs/reference/fields.md`). **And his principle for every measure, the same day:** "having 100 jobs with 30 wrong is better than having 50 jobs with 10 wrong as you can see where i have more jobs": a finer ground stays his judgement and becomes a rule only by his decision, recorded first, and a measure of the filter reports how many postings were shown and accepted, not shares alone |
| 2026-12-26 | **Two sentences worded as the code holds them**, the decisions unchanged: the first Confirmation lead now reads "A posting the rules of its day drop must count as poor filtering in the measure; one within every rule keeps his mark, unless that mark names a rule the posting passes", since a posting outside his broad field passes every rule and still counts as poor filtering by his mark; and a measure re-judges a row under the rules in force the day it was shown, a later rule measured on such rows as its test set. **The baseline read by this record**: 24.0% poor filtering, not the 30.1% that counted duplicates inside it | The implementing seat's report on Brief 24, section 1.4, from `src/measure.py` (`8f517bf`) on the baseline window: under the rules of `8e8b238`, the window's own day, 246 measured, 59 poor filtering (24.0%), 169 not a fit, 18 accepted, 26 duplicates apart; under today's rules 126 poor filtering (51.2%), because 67 not-a-fit marks on rows the Senior title drop now drops would count as misses, which the record's own next sentence calls the new rule's test set. The registry's entry for the first lead moves with it |
| 2026-12-29 | **The first Confirmation lead worded as the code holds it, again**: "...unless that mark names a rule whose line the posting is within by what that rule read." Read literally, the wording of 2026-12-26 would have taken every rule-miss mark out of the measure, since every posting he saw passed every rule of its day; the code takes a mark out only where the rule read the posting and found it within its line (years read and within the reader's limit), and a mark where the rule read nothing stands as that rule's miss | The implementing seat's report on Brief 25, section 0, from `src/measure.py`; the decision is unchanged. The registry's entry moves with the lead |
