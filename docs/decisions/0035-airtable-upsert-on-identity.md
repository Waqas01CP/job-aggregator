---
status: accepted
topic: display
description: The projection upserts on Identity so a retried write creates no duplicates, and writes only pipeline-owned fields.
date: 2026-09-17
decision-makers: Waqas Sharif
# consulted:
# informed:
---

# ADR-0035: The projection upserts on Identity

## Context and Problem Statement

ADR-0004 decides at line 40 *(line 42 since `dc02b0f` added two frontmatter lines on 2026-09-18)*: "We will write the filtered layer to an Airtable base using batched creates of ten records per call. We will perform no reads. We will determine novelty entirely from repository-side state."

Plain creates are not idempotent. A projection that writes ten rows, receives a network error after the service has accepted them, and retries, creates twenty rows. The operator then reviews the same posting twice, and the duplicate carries no marker distinguishing it from a genuine second posting.

Determining novelty from repository-side state is sound and is not in question. The gap is what happens when a write whose outcome is unknown is retried.

Airtable offers an upsert: a write that matches on up to three fields and updates when it finds a match, creates when it does not. The schema built on 2026-09-17 carries an `Identity` field in both `Jobs` and `Jobs test`, holding the pipeline's own identity for a posting, which is unique by construction and is what the seen store keys on.

## Decision Drivers

- A retried write must not produce a duplicate row, because the operator cannot tell a duplicate from a real second posting.
- Novelty must stay a repository-side decision, so the display cannot become authoritative.
- The display is a projection and must be reconstructible.

## Assumptions

- Airtable's upsert matches on a field the caller names and is available on the records endpoint. **Sourced** from Airtable's API documentation, not exercised: nothing has written to the base yet.
- `Identity` is unique across the filtered layer. **Measured**: it is the seen store's key, and the store holds 804 entries with no collision. The dedupe key, which deliberately collapses city copies, is a different value and is not used here.

## Considered Options

- Batched creates, as ADR-0004 says, and tolerate duplicates after a failed retry.
- Batched creates, with the writer reading back to check before retrying.
- Upsert matched on `Identity`.

## Decision Outcome

Chosen option: "upsert matched on `Identity`".

**The projection upserts, matching on the `Identity` field, in batches of ten.** A retry after an unknown outcome is then safe: the second attempt matches the rows the first attempt created and updates them in place.

**This amends ADR-0004's "batched creates" and leaves the rest of it standing.** Batching, the batch size, and the direction of authority are unchanged.

**It does not strain "We will perform no reads."** An upsert is a write that matches server-side. The pipeline still learns nothing from Airtable, still decides novelty from the seen store and the filtered file, and still never treats the base as authoritative. The clause exists so that repository state is the source of truth, and it remains so.

**A consequence worth naming: the operator's own edits are at risk.** An upsert updates every field it is given. If the projection sends `Status`, a re-projection overwrites the operator's review. **The projection therefore writes only pipeline-owned fields**: Title, Employer, Location, Link, Published, First seen, Order date, Board, Matched term, Identity. `Status`, `Pipeline reason` and `Choice reason` are the operator's and are never written by the pipeline.

### Consequences

The projection becomes safely repeatable, which also makes ADR-0030's backfill safe to project.

The writer must be able to name the fields it sends, rather than sending a whole row, which is a small constraint on how the projection is built.

Any field added to the schema later must be classified as pipeline-owned or operator-owned before the writer touches it. Getting that wrong silently destroys review data, which is the worst failure available in this system.

If Airtable's upsert turns out not to be available on the plan in use, the fallback is creates plus the same field discipline, and duplicates after a failed retry become a known defect rather than a surprise.

### Confirmation

Project the same batch twice against `Jobs test`. The row count must be identical after the second run, and every pipeline-owned field unchanged.

The check that can fail: before the second projection, set `Status` on one test row by hand. After the projection, that value must still be there. If it is empty, the writer is sending operator-owned fields and the discipline above is not implemented.

## Pros and Cons of the Options

### Batched creates, tolerate duplicates

Good, because it is exactly what ADR-0004 already says and needs no change.
Bad, because the duplicate is indistinguishable from a real posting, and the operator pays for it by reviewing the same role twice.

### Creates with a read-back check

Good, because it detects the duplicate before creating it.
Bad, because it reads from Airtable, which is the clause ADR-0004 wrote to prevent the display becoming authoritative, and it doubles the call cost against a small allowance.

## More Information

Amends ADR-0004, which carries a Changes row pointing here. Answers question B of the 2026-09-17 architecture brief.

ADR-0034 decides that the writer is a separate client. The schema, including `Identity`, is recorded in `docs/reference/airtable-schema.md`.

## Changes

| Date | Change | Reason |
|---|---|---|
| 2026-09-23 | Two fields are classified pipeline-owned ahead of being built, so the sent set becomes twelve when they exist: `Family`, ADR-0038's label, and `Star reason`, ADR-0044's explanation. Both single line or long text, never a single select | This record requires a field added later to be classified before the writer touches it, because an upsert overwrites what it sends. Both are derived and recomputed every run, from the matched term and from the accepted store, so neither can carry a judgement of the operator's that an overwrite could destroy. A select is refused because the Airtable connector cannot add a choice to an existing field, which would make every new family a manual step. `Star reason` empty means not starred, so no checkbox can disagree with its own reason. The operator's decision, 2026-09-23 |
| 2026-09-24 | The reference to ADR-0004's line 40 annotated as line 42 | `dc02b0f` moved every record's lines down by two on 2026-09-18. Annotated by the implementing seat under ADR-RULES, which allows a stale or wrong fact to be annotated unasked; the Decision Outcome is untouched. Found by the corpus audit of 2026-09-23 |
| 2026-10-16 | Three kinds of field classified before they are built. **Pipeline-owned:** the values ADR-0058 derives from the description, shown in `Jobs`: the years asked, the places a right to work is required in, and the on-site flag, derived by the pipeline at fetch and carrying no judgement of his. Their names and types are the implementing seat's to propose, with this record's 2026-09-23 caution on select fields. **Operator-owned:** a reason field in `Jobs`, which he sets with `Status` and the sweep reads; the pipeline never writes it. Copying it into a rejected table's `Choice reason` or `Pipeline reason` would have the pipeline write a field this record's Decision Outcome reserves to him, on his instruction; how that is squared is for the consolidation of ADR-0050 to state. **Neither:** a number in `accepted` that Airtable assigns and no client writes, so a row keeps a number he can quote when rows around it are deleted; the classification this record asks for is met by recording that no client writes it. The resume chat proposed one in `Jobs` too, which was not put to him. *(Put to him the same day and decided: "yes, the row number should be in jobs as well." The same classification holds there.)* He creates each field once the seat has confirmed how the pipeline treats it *(2026-10-16, from the implementing seat's design, the names it chose under the operator's delegation: pipeline-owned `Years asked`, `Required in`, `On site`, and a fourth, `No description`, true when the posting carried no description text, so a Senior posting kept for want of one can be found; operator-owned `Reason`; `No.` in `Jobs`, which Airtable assigns; and in `accepted`, instead of a number of its own, `Jobs No.`, pipeline-owned, written once by the sweep from the row's `No.` when it makes the copy, so one number follows the posting. ADR-0062 carries the flow.)* *(Made through the connector by the implementing seat on the operator's word: `Reason` (ten choices), `No.` and `Jobs No.` on 2026-10-16 at about 20:33Z, so the free plan does offer the autonumber; the four description fields in `Jobs` and `Jobs test` on 2026-10-17 at about 19:55Z, read and written by nothing until the switch of November 1, `description_fields_shown` in `config/sweep.json`. The row's own fact is `described`, false when the posting carried no description, since ADR-0011's shape test refuses a row field named for the description.)* *(Switched on 2026-11-05, four days late, `285d228`. Annotated 2026-12-22.)* | The operator's decisions of 2026-10-16 UTC on the resume-tailoring chat's proposals (the chat's ledger, item 150): A1, "yes."; A8 and A9, "yes, do it now."; A7, a permanent row number in `accepted`, "yes." That chat's review of 13 to 15 Oct took about 90 description fetches, the largest cost of its three days, and its view, not measured, is that perhaps two-thirds of rows could be decided without opening the description if five facts were visible, of which these three values are part. Row numbers in `accepted` shifted when the sweep deleted rows, and he works by row number. The reason field's place in the flow, with a `Status` meaning applied and one meaning gone, belongs to the consolidation of ADR-0050 (item 152) |
| 2026-10-19 | `Who reads` classified pipeline-owned before it is built: single line text, ADR-0058's fourth derived value, recomputed from the saved posting and carrying no judgement of his; a single select refused, as on 2026-09-23. Shown now rather than with the November 1 switch, at one re-send of every row, about 16 calls in October *(wrong when written, 2026-10-20: one call. A row with no label sends an empty field, which the read-back takes as unchanged, so only labelled rows are re-sent, 7 of 124 on 2026-10-20. Built 2026-10-20, `011fd16`, after he made the field by hand at no API cost. The implementing seat's report on Brief 17.)*; the November 1 switch re-sends every row again for the description fields. It holds only a label, never a name or any word of the posting | The operator's decision of 2026-10-19 UTC, in ADR-0058's Changes. The name, type and cost are the implementing seat's proposal in its report on Brief 16 |
