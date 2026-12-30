---
status: accepted
topic: filtering
description: An employer is dropped whole only where none of its postings would be good for his career; otherwise its unwanted postings drop by employer and title together. The annotation-vendor list held to that, a title-level list for the AI-training roles of employers kept, and a separate list of employers excluded for what they post.
date: 2026-12-25
decision-makers: Waqas Sharif
# consulted:
# informed:
---

# ADR-0066: An employer drops whole only where none of its postings is good for him

## Context and Problem Statement

`docs/reference/annotation-vendors.md` drops an employer whole, before the title rule, because annotation vendors post engineering-sounding titles for annotation work. Since 2026-11-09 his standing rule added any employer of that category: "the welo global or any other should go as long as it is under the category and is agianst our constraints and goals".

The employer match is cheap and catches titles that only sound like engineering. It also drops the postings he wants from the same employer:
- **Volga Partners**, added on 2026-12-23, dropped its "Professional & Technical SME | AI Evaluator | T2", which he had accepted on 2026-12-05. Taken off on 2026-12-24 (`3f62ed1`).
- **Rise Data Labs** posts the category, 84 postings, every one AI training, evaluation or annotation; he accepted three on 2026-12-07, among them "AI Training Specialist - Python Developer".
- **Xperteez**, 227 postings, every one a contract and most coding for AI training, paid per task; he accepted four in October.
- **Invisible Technologies**, on the list since 2026-11-08, posts Python, Kotlin and software-infrastructure AI-trainer roles beside its language ones.

Another employer posts nothing he wants, though not annotation work: **EWOR**, a template of founding roles, 34 stored postings first seen 2026-09-25 to 09-28, none accepted or applied to (21 poor filtering, 3 not a fit, 10 removed unreviewed). The vendor list's stated reason does not fit it.

## Decision Drivers

- No rule may drop a posting of a kind he has accepted.
- A drop must name why it happened, so a list's name must match its reason.
- Preferences live in versioned files with a change log (ADR-0031).
- The pipeline's Airtable calls stay under the 900 ceiling.

## Assumptions

- A posting accepted or applied to is good for his career. **Stated** by him, through his principle of 2026-12-24.
- An employer's roles repeat in kind, so a title pattern per employer catches its unwanted roles without catching its others. **Measured** for Rise Data Labs and Xperteez by the implementing seat (its report on Brief 23, section 1); **not measured** for the patterns themselves, which are measured before they are built.

## Considered Options

- Keep the employer-level list for every employer of the category.
- Drop by employer only where none of its postings is good for him, otherwise by employer and title together.
- Drop the category by title alone, whoever posts it.

## Decision Outcome

Chosen option: "drop by employer only where none of its postings is good for him, otherwise by employer and title together".

**We will drop an employer whole only where none of its postings would be good for his career.** The annotation-vendor list holds such annotation vendors; one that posts anything he would take comes off it. Invisible Technologies comes off.

**Otherwise we will drop by employer and title together:** a title-level list, per employer, of the roles not his (domain-expert, language and subject trainer roles and the like), matched only within that employer's postings, in a versioned configuration file with a change log. Rise Data Labs, Xperteez, Invisible Technologies and Volga Partners are its first entries.

**We will keep a list of excluded employers apart from the vendor list**, for an employer dropped for what it posts rather than for annotation work, each entry with its evidence and its reason. EWOR is its first entry.

**Before any employer or title pattern is added to any of these lists, its stored postings are checked against his accepted and applied rows, by employer and title as well as by identity;** a hit is put to him, never added *(unless he decides to list it with the hit before him, recorded as his exception; 2026-12-26, Changes)*.

### Consequences

Postings he took from these employers keep reaching him; their gigs drop by title, and a new kind of role from them shows until a pattern covers it.

Three lists where there was one, each read by the filter and each named in a drop, so a run log says which dropped a posting.

The standing rule of 2026-11-09 still adds an employer to the vendor list, now only where none of its postings is good for him.

A title pattern is narrower than an employer: a reworded gig from a kept employer shows until he marks it and the pattern widens.

### Confirmation

**An employer on the vendor list or the excluded-employer list must have no posting among his accepted or applied rows, unless his decision to list it with that evidence before him is recorded.** *(Reworded 2026-12-26; Changes.)* A test on made-up stores, and the same check run over the real stores before each addition.

**A title-level drop must match only its own employer's postings:** the same title from another employer is kept.

**Live only:** each addition's check against his accepted and applied rows, by employer and title, reported before it is switched on.

## Pros and Cons of the Options

### The employer-level list for the whole category

Good, because it is one cheap match and catches every title such an employer invents.
Bad, because it dropped a posting he had accepted, and would drop the kinds he accepted from Rise Data Labs, Xperteez and Invisible.

### Employer, then employer and title

Good, because nothing he has taken is dropped, and the gigs still go.
Bad, because each kept employer needs its own patterns, and a new kind of gig shows until one is added. Chosen.

### The category by title alone

Good, because it needs no employer list.
Bad, because the same titles appear at employers whose roles he wants, so a title alone cannot tell a gig from a job.

## More Information

His principle, given through the resume chat's audit on 2026-12-24 and confirmed to the implementing seat, as the seat records it: drop an employer only where none of its postings would be good for his career, otherwise by title or kind. His yes to title-level drops for Rise Data Labs and Xperteez, and his acceptance of EWOR on the condition that none of its postings reached accepted or applied, relayed by the seat, 2026-12-23 (his 24th). On Invisible Technologies, put to him by the chat on 2026-12-25 UTC: "3. yes."

The vendor list's evidence and history stay in `docs/reference/annotation-vendors.md`. ADR-0031 supplies the frame: preferences are configuration. ADR-0065 counts a vendor that should have dropped as poor filtering.

## Changes

| Date | Change | Reason |
|---|---|---|
| 2026-12-25 | **Built** (`25e02b9`): Invisible Technologies off the vendor list, and **Mercor off too**, the first Confirmation's check over the real stores finding two of its postings among his accepted rows, "AI Safety Expert - Red Team - AI Trainer" and "Adversarial AI Specialist - Fully Remote" *(stored as "Adversarial AI Specialist - Fully Remote | Upto $22/hr"; the seat's report on Brief 24 had shortened it, 2026-12-29)*, its only two the title pool admits, so no title pattern could separate them. The vendor list holds `welo data`, `welocalize`, `innodata`, `aptura`, `welo global` and `imerit`. The employer-title list (`config/employer_title_drops.json`) drops by two word sets, languages and subjects, with keep words (python, software, developer, engineer, LLM, machine learning and the like, and his own languages) keeping a title whatever else it names: 172 pool-admitted titles at Invisible Technologies, Xperteez, Volga Partners and Rise Data Labs, none he accepted or applied to. EWOR on the excluded-employer list (`config/excluded_employers.json`), matched on whole words | The implementing seat's report on Brief 24, section 3. Over the 1,434 stored kept rows: the excluded-employer list drops 34, the employer-title list 86; in `Jobs` one row would leave, Volga's musicologists evaluator, already classified by him, so it stays. Mercor was added on 2026-11-09 under his standing rule; this record's first rule takes it off, applied by the seat and reversible by one line on his word |
| 2026-12-26 | **Mercor back on the vendor list, his exception**: listed though two of its postings are among his accepted rows, his decision with that evidence before him. The first Confirmation lead and the rule on hits now allow such an exception, recorded with its evidence; any other hit is still put to him, never added | His words, 2026-12-26 UTC, told that the check had taken Mercor off for his two accepted postings: "leave as i remember correctly that mercor is off limits for pakistan and if in 4 months or 3 months i got 2 jobs then it is not worth it." The chat read "leave" as dropping it and asked; his answer: "Yes, drop Mercor". Whether its postings shut out Pakistan is his recollection, to be checked over the stores by the implementing seat, Brief 25; his decision rests on the yield as well |
| 2026-12-29 | **His working languages are Urdu and English**: the employer-title list's keep words keep a trainer role in Urdu, and Punjabi, Sindhi, Pashto and Saraiki leave them, so such roles drop by the language set as other languages do. **An employer's other names are matched too**, such as "Meridial Marketplace by Invisible" for Invisible Technologies, each checked against his accepted and applied rows before it is added | His words, 2026-12-29 UTC, asked which languages he works in: "only urdu and english." The five keep-language words were the implementing seat's own, written 2026-12-25 as "languages he can work in" with no source; the resume chat's read of `Jobs` on 2026-12-27 found Invisible's Pashto and Sindhi roles shown (Nos. 1036, 1037) and a Spanish mathematics role from "Meridial Marketplace by Invisible" (No. 1007) escaping the list. On the variants: "4. yes." |
