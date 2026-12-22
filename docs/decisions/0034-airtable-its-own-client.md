---
status: accepted
topic: display
description: Airtable gets its own client, a scoped exception to the one-HTTP-module rule, with retry and backoff kept shared.
date: 2026-09-17
decision-makers: Waqas Sharif
# consulted:
# informed:
---

# ADR-0034: Airtable gets its own client, as a scoped exception

## Context and Problem Statement

CLAUDE.md says: "All fetch behaviour lives in one shared HTTP module. Retry, backoff, budget counting, circuit breaking. An adapter parses and nothing else. Copying retry logic into an adapter is the specific failure this rule prevents."

That rule was written about fetching job boards, and it has held. Eleven boards across three platforms share one module, and no adapter carries retry logic.

The Airtable writer does not fit it. Every dimension differs:

| | Board fetching | Airtable writing |
|---|---|---|
| Verb | GET | POST and PATCH with a JSON body |
| Authentication | none *(2026-10-21: a job board's own key in a header since Startup.jobs, Changes)* | bearer token, a repository secret |
| Budget | ADR-0028's per-run request ceiling | roughly 33 calls a day, a separate monthly allowance |
| Rate limit | politeness, self-imposed | 5 requests per second per base, enforced |
| On limit | back off and retry | HTTP 429 then a required 30-second wait |
| On failure | drop the board, log a zero, continue | the row is not displayed, and the run's output is wrong |

Forcing both through one module means that module grows two auth paths, two budget counters, two rate-limit policies and two failure semantics, while the thing it was built to prevent, an adapter carrying its own retry logic, is not at issue here at all.

## Decision Drivers

- The rule's purpose is that retry, backoff and breaker logic exist once. That purpose can be served without one module owning every HTTP verb.
- A module that serves two callers with nothing in common becomes the place every change lands.
- The writer and the weekly sweep are blocked until this is settled.
- An exception that is not written down becomes a precedent nobody can bound.

## Assumptions

- Airtable's documented limits are as stated: 5 requests per second per base, HTTP 429 then 30 seconds, and a monthly call allowance. **Sourced** from Airtable's API documentation, not exercised, because nothing has written to the base yet.
- The pipeline's write volume stays far under the allowance. **Measured** indirectly: 24 filtered rows in two runs, batched ten per call, against roughly 33 calls a day.

## Considered Options

- Extend the shared module with authenticated writes and a second budget.
- Give Airtable its own client, sharing nothing.
- Give Airtable its own client, with retry, backoff and breaking as shared utilities both import.

## Decision Outcome

Chosen option: "its own client, with retry, backoff and breaking as shared utilities".

**Airtable gets its own client module.** It owns the token, the write verbs, the 429 and its 30-second wait, and its own call budget, which is counted per month rather than per run.

**Retry, backoff and circuit breaking become shared utilities that both the fetch module and the Airtable client import.** That is what CLAUDE.md's rule is actually protecting, and it is preserved exactly. What is not preserved is the incidental claim that one module owns all HTTP.

**This is a scoped exception, and the scope is the verb.** Fetching a job board goes through the shared fetch module, always, with no exceptions. Writing to a display service goes through that service's own client. A second display service, if one ever existed, would follow this record rather than extend the fetch module.

**CLAUDE.md is amended to say so**, because a rule with an undocumented exception is worse than either the rule or the exception.

### Consequences

The writer and the weekly outcome sweep are unblocked.

Retry and backoff move out of the fetch module into a shared utility, which is a refactor of a component eleven boards depend on. It is behaviour-preserving and covered by the existing HTTP tests, and it must be proved by mutation rather than assumed.

Two budgets exist with different units: requests per run for fetching, calls per month for Airtable. The run log must report both, or one of them goes unmeasured, which is how ADR-0028's ceiling came to be a guess.

A failure to write to Airtable is not a failure to fetch. The run must distinguish them, and exit 1's two causes already carry that distinction. *(Changed 2026-09-23: a failed projection exits 2, not 1. See Changes.)*

### Confirmation

Grep the Airtable client for any import of the fetch module's request function, and the fetch module for any mention of a token or a write verb. Either is a violation. *(Annotated 2026-10-21: narrowed with his approval of 2026-10-20: the fetch module may carry a job board's own key in a header, never Airtable's token by any of its names nor a write verb. Changes.)* *(2026-11-08: the guard's test missed two forms, the fifth audit's F9, whose own mutation survived; it now flags any import naming the Airtable client and a write verb called through a variable, `90f63fa`.)*

The shared utilities are proved by mutation: break the backoff calculation once, and both the fetch module's tests and the Airtable client's tests must fail. If only one fails, the utility is not actually shared and the duplication this record was written to prevent has already happened.

## Pros and Cons of the Options

### Extend the shared module

Good, because CLAUDE.md's sentence stays literally true.
Bad, because it produces one module with two auth schemes, two budgets, two rate limits and two failure semantics, which is the god-module the original rule was itself written against.

### Its own client sharing nothing

Good, because it is the smallest change and the two are genuinely different.
Bad, because retry and backoff would then exist twice, which is exactly the failure CLAUDE.md names.

## More Information

Answers question A of the 2026-09-17 architecture brief.

ADR-0035 decides how the writer avoids duplicates. ADR-0004 remains the record of what the display layer is for.

CLAUDE.md carries the amended rule and points here.

## Changes

| Date | Change | Reason |
|---|---|---|
| 2026-09-23 | A failed projection exits 2, not 1. The run records the failure in its log, commits the fetch, and exits 2; the workflow's exit-2 warning names the projection beside the request budget and the circuit breaker | Exit 1 stops the workflow's push, which would lose the run's fetched data for a failure of the display alone, while ADR-0040 re-projects the whole filtered layer on every run, so a failed projection is resumable by construction. The failure is still distinguished from a fetch failure, which is what this record's Consequences required, by the run log's `airtable` block and the run's own output rather than by exit 1. The operator's decision, 2026-09-23, carried by Brief 6. `CLAUDE.md`'s exit-code line says the same |
| 2026-09-24 | Three failed projections in a row mark the run failed, after it has committed and pushed | Exit 2 shows as a green run, so a failure repeating for a week would look healthy. The run counts failures in a row from the previous run logs on the branch and, on the third, asks the workflow to fail the run in a step placed after the push, so no data is ever lost to it. Exit codes are unchanged. A private-store failure will count the same way once ADR-0047 is built. *(Built 2026-09-24 in `1187193`, and it does: `test_a_private_store_failing_run_after_run_counts_toward_escalation`, renamed `test_a_private_store_failure_marks_the_run_failed_at_once` when D9 made that failure escalate at once. Annotated after that day's audit, F8.)* The operator decided it on 2026-09-24 and ruled that GitHub emailing him about a failed run does not breach his no-notification rule |
| 2026-09-24 | A private-store failure marks the run failed on its first occurrence, after the push; a projection failure still waits for the third in a row | The operator's decision, D9: he wants to hear of a private-store failure so it can be fixed, and its causes, an expired or revoked token or a moved repository, do not clear on their own, while Airtable's own errors often do. The workflow's last step is renamed "Fail the run if it needs attention" and still runs only after the push, so marking a run failed never costs its data |
| 2026-09-24 | The month's call count covers the workspace: each run reads both branches' run logs, and the workflow fetches the other mode's branch read-only to make that possible | The allowance is per workspace and test runs spend it too. Before this, production counted 5 calls while the workspace had spent 22 (the audit of 2026-09-24). The operator's go, G7. The run log carries the count per branch |
| 2026-10-09 | The month's call count includes the clearing tool's calls. The projection's read of `Jobs` is made through the sweep's client, so the writer still only writes | The clearing tool's calls were never counted: 2 and 4 on the operator's test-mode clearings, read from `data-test`. The count and ADR-0050's budget line now sum every block that spends calls (commit `425433e`). The read is ADR-0060's |
| 2026-10-21 | The fetch module may carry a job board's own key, in an `Authorization` header and never a URL, for a source whose API requires one; it still never carries Airtable's token by any of its names, nor a write verb, and the guard's test checks exactly that with cases built to defeat it. The first such source is Startup.jobs (`b37a35b`): the adapter declares its key's environment name and its pace, a run without the key does not poll it and touches no other source, and the key is scrubbed from run logs. The scope of the exception, the verb, is unchanged: fetching stays in the shared module | Startup.jobs' API requires a key (ADR-0063's Changes of 2026-10-20). The narrowing was approved by the operator on 2026-10-20, asked by the implementing seat before the build, as its report on Brief 18 records. The implementing seat's report on Brief 18, 158 lines, read end to end and checked by the chat on 2026-10-21: every commit it cites is on `origin/main`, `fa3fd01` pushed the same day after the chat found it local |
| 2026-10-28 | **When Airtable says the workspace's month is spent, the run stops at once.** A 429 of the type `PUBLIC_API_BILLING_LIMIT_EXCEEDED` raises `AllowanceSpent` after one attempt, in both clients; every later call of that client is refused without a request, and each later client stops at its first answer, so a run sends at most one more request a client, and it exits 2 as at the ceiling, with the fetch stored (`85dce1f`) | The operator's approval, 2026-10-28 UTC (10-29 his time), of the option D2 among those weighed that day; the error's type is from Airtable's troubleshooting page, read by the implementing seat that day. *(2026-11-08, from the fifth audit's F14: the seat's first account said every later call that run is refused without a request, which the code does not do across clients; worded here as corrected.)* Recorded by the chat on 2026-12-22 |
