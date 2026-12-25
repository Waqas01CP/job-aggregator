"""The fetch run. Loads config, polls every board, writes both layers.

Exit codes, because the orchestrator needs to tell three things apart:

  0  finished
  1  could not start, or fetched and could not store the result
  2  stopped deliberately and resumable, the projection to Airtable failed,
     the sweep failed (ADR-0050), the clearing tool refused or failed
     (ADR-0055), or the private store could not be restored or written

Exit 1 has two causes because CLAUDE.md fixes the codes at three, and a
completed fetch that cannot be stored is neither a clean finish nor a
deliberate stop. The printed message says which cause it was. Run 35179218050
failed at the commit after fetching 1239 postings, and was reported as "could
not start" because nothing distinguished the two.

**A failed projection exits 2, not 1.** The operator's decision of
2026-09-23, recorded in ADR-0034's Changes. Exit 1 stops the workflow's push,
which would lose the run's fetched data for a display failure, while ADR-0040
re-projects the whole layer every run, so the next run repairs the display by
construction. The run records the failure in its log, commits, and exits 2.

**So does a private store that cannot be restored or written.** The
operator's decision of 2026-09-24, D6: the public fetch is kept, the run log's
`private_store` block names the failure, and the aggregator boards are not
polled, because nothing they returned could be kept. ADR-0047's "fail
visibly" is the run log, the workflow's warning, and after three runs in a row
a failed run.

**So do a failed sweep and a clearing tool that refused or failed.** The
sweep (ADR-0050) deletes nothing it has not verified, so the next run sweeps
again; the operator approved exit 2 for it on 2026-09-25. The tool (ADR-0055)
writes stores and deletes nothing, so a refused confirm loses nothing and is
dispatched again after a dry run. Neither may cost the fetch.

Two runs a day, early PKT morning and early PKT evening. ADR-0006.

**A run logs every board every run, including the ones that returned zero.**
A board returning nothing for a week is a broken adapter, and without a zero
logged it is indistinguishable from a quiet market.

Stopping is not failing. When the request budget is exhausted or the circuit
breaker opens, the run records which boards it did not reach and exits 2. The
next run picks them up, which is safe because ADR-0007 makes a late posting a
latency cost rather than a loss.
"""

import argparse
import os
import sys
import traceback
from datetime import datetime, timedelta, timezone

from . import clearing, envfile, facts, private_store, projection, storage
from .airtable_sweep import CLASSIFICATION_TABLES, JOBS, SweepClient, TABLE_SECRETS
from .closure import Closure, covered as walk_covered
from .sweep import JOBS_FIELDS, Sweep, older_than
from .adapters import (ashby, greenhouse, hackernews, hasjob, himalayas, hnjobs, jazzhr, jobgether,
                       jobicy, lever, manatal, pythonorg, remoteok, smartrecruiters, startupjobs,
                       weworkremotely, workable)
from . import health
from .airtable import (BASE_ENV, CALL_LOG_KEYS, HEALTH_LOG_KEY, HEALTH_TABLE_ENV,
                       HEALTH_TEST_TABLE_ENV, RUN_LOG_KEY, TABLE_ENV, TEST_TABLE_ENV,
                       TOKEN_ENV, AirtableClient, month_to_date, pipeline_fields)
from .contract import LOG_DIR as CONTRACT_LOG_DIR
from .backfill import backfill
from .config import (AIRTABLE_BASE_RECORDS, ConfigError, is_publishable, load_boards,
                     load_sweep_config, public_detail)
from .dedupe import counts as dedupe_counts
from .dedupe import group, split_new
from .filters import (ELIGIBILITY, FilterError, TitleMatcher, apply_chain, drop_counts,
                      rule_location)
from .http_client import (BudgetExhausted, CircuitOpen, HttpClient, HttpError,
                          source_options)
from .normalise import UNCONFIRMED_PUBLISHED, Row, dumps, iso, loads, normalise

EXIT_OK = 0
EXIT_CANNOT_START = 1
EXIT_STOPPED_RESUMABLE = 2

# One platform a line, so adding one moves no other's line.
ADAPTERS = {
    "greenhouse": greenhouse,
    "lever": lever,
    "himalayas": himalayas,
    "manatal": manatal,
    "workable": workable,
    "smartrecruiters": smartrecruiters,
    "ashby": ashby,
    "hackernews": hackernews,
    "hnjobs": hnjobs,
    "jobicy": jobicy,
    "remoteok": remoteok,
    "weworkremotely": weworkremotely,
    "hasjob": hasjob,
    "startupjobs": startupjobs,
    "pythonorg": pythonorg,
    "jazzhr": jazzhr,
    "jobgether": jobgether,
}

# A paginated feed is read until it reaches postings already stored, or
# postings too old for the age rule to admit. The cap is a runaway guard on top
# of both, in the same spirit as ADR-0028. 40, not 25, since 2026-09-26: a
# board's first walk reads back a week, and Himalayas' Pakistan search held 25
# pages across 6.4 days that day, so a week was about 28 pages. 80, not 40,
# since 2026-10-02, the operator's yes: that day's test-mode walk stopped at
# 40 pages and 707 postings, about 17.7 a page, short of a week, and the
# mornings of 10-01 and 10-02 found 96 and 104 new postings, so a week is now
# about 41 pages. 80 holds a week with room for the feed to grow by half, and
# a walk that reaches it uses 80 of the run's 400 requests (500 until
# 2026-10-21). 130, not 80, since 2026-11-08 UTC, the operator's yes: Himalayas'
# search held 102 pages and 1,920 postings that day, and its morning walk reads
# to the feed's end (the fifth audit's F1). Read whole in one run, it counts for
# the closure test and ADR-0053's agreement check, as a capped walk never does.
# 130 holds that with room for the feed to grow by a quarter, and a walk that
# reaches it uses 130 of the run's 400. The cap holds per run, a walk's head and
# tail together, and what it leaves the next run reads on from.
MAX_PAGES = 130


def walk_floor(source, now):
    """The date a whole page must be older than to end a paginated walk on
    age: a posting first seen now and published before it is never admitted
    (D14). One second before the limit, so a posting exactly at it, which the
    age rule keeps, never ends the walk. None for a source whose date is not
    proven to mean publication, since the age rule never drops its rows."""
    if source in UNCONFIRMED_PUBLISHED:
        return None
    return iso(now - timedelta(days=ELIGIBILITY.max_age_days, seconds=1))

# Every value that must never reach a run log or the console: the run log is
# committed to the public data branch. Scrubbed from any projection failure
# before it is recorded, as a last line behind the clients' own discipline.
SECRET_ENVS = (TOKEN_ENV, BASE_ENV, TABLE_ENV, TEST_TABLE_ENV, HEALTH_TABLE_ENV,
               HEALTH_TEST_TABLE_ENV,
               storage.PRIVATE_STORE_TOKEN_ENV, storage.PRIVATE_STORE_REPO_ENV,
               startupjobs.AUTH_ENV) + tuple(
    name for mode in (False, True) for key, name in sorted(TABLE_SECRETS[mode].items())
    if key != "jobs")


# The operator's decision of 2026-09-24: a failure that is resumable exits 2
# and shows as a green run, so one that repeats would look healthy for a week.
# On the third run in a row the run still commits and pushes, then the
# workflow's last step marks it failed. A single failure stays quiet.
ESCALATE_AFTER = 3


def needs_attention(run_log):
    """A run whose display, sweep or private store failed, which exit 2
    hides. A log that is not an object needs none, so attention() can never
    raise on one: it runs before the commit. The sweep counts because a
    sweep that silently does nothing lets `Jobs` fill to the record cap."""
    if not isinstance(run_log, dict):
        return False
    for block in (run_log.get(RUN_LOG_KEY), run_log.get("private_store"),
                  run_log.get("sweep")):
        if isinstance(block, dict) and block.get("failure"):
            return True
    return False


def private_store_failed(run_log):
    block = run_log.get("private_store") if isinstance(run_log, dict) else None
    return isinstance(block, dict) and bool(block.get("failure"))


def attention(run_log, test_mode, no_commit):
    """How many runs in a row, this one included, have needed attention, and
    whether the workflow should mark this one failed. Reads the previous logs
    from the branch; a no-commit run neither reads the branch nor escalates.
    Never raises: failing to count must not cost the run its commit.

    **A private-store failure escalates at once.** The operator's decision of
    2026-09-24, D9: he wants to hear so it can be fixed, and its causes, an
    expired or revoked token or a moved repository, do not clear on their
    own. A projection failure still waits for ESCALATE_AFTER runs, because
    Airtable's own errors often do."""
    if not needs_attention(run_log):
        return {"failed_in_a_row": 0, "escalate": False}
    at_once = private_store_failed(run_log)
    if no_commit:
        return {"failed_in_a_row": 1, "escalate": False}
    try:
        previous = storage.read_recent_run_logs(ESCALATE_AFTER - 1, test_mode)
    except Exception as e:
        return {"failed_in_a_row": 1, "escalate": at_once,
                "note": "previous run logs unreadable: %s" % type(e).__name__}
    streak = 1
    for log in reversed(previous):
        if not needs_attention(log):
            break
        streak += 1
    return {"failed_in_a_row": streak, "escalate": streak >= ESCALATE_AFTER or at_once}


def tell_the_workflow(name, value):
    """A step output for the workflow, when running inside one."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write("%s=%s\n" % (name, value))


def monthly_ceiling():
    """ADR-0062's ceiling on the pipeline's own Airtable calls, from
    `config/sweep.json`: 900 since 2026-10-16, against Airtable's 1,000 for
    the whole workspace. Every client the run builds refuses a call past it."""
    return load_sweep_config().monthly_call_ceiling


def description_fields_shown():
    """Whether the projection sends the description's four fields, from
    `config/sweep.json` (Brief 13). The read-back names them, and the writer
    may carry them, only while it is on: a call naming a field the table
    lacks fails."""
    return load_sweep_config().description_fields_shown


def make_airtable_client(test_mode, used_this_month):
    """The one place the run builds its Airtable client. Tests replace it with
    a fake transport, so no unit test can reach a live base."""
    return AirtableClient.from_env(test_mode, used_this_month=used_this_month,
                                   monthly_ceiling=monthly_ceiling(),
                                   fields=pipeline_fields(description_fields_shown()))


def make_private_store(test_mode):
    """The one place the run builds its private store. Tests replace it with
    a local bare repository, so no unit test can reach GitHub."""
    return private_store.PrivateStore(os.environ.get(storage.PRIVATE_STORE_REPO_ENV),
                                      os.environ.get(storage.PRIVATE_STORE_TOKEN_ENV),
                                      test_mode=test_mode)


def open_private_store(paths, test_mode):
    """Open the private store and restore the aggregator working copies from
    it. ADR-0047. Returns (the store or None, the run log's block).

    Never raises. On any failure it returns no store, so the run has nothing
    to write with: **a run that could not restore never writes**, since
    pushing after a failed restore would replace the stored history with one
    run's snapshot, ADR-0003's failure."""
    block = {"branch": storage.data_branch(test_mode), "restored": 0, "pushed": None,
             "failure": None}
    store = None
    try:
        store = make_private_store(test_mode)
        store.open()
        block["restored"] = len(store.restore(paths))
        return store, block
    except Exception as e:
        if store is not None:
            store.close()
        block["failure"] = redact_secrets("%s: %s" % (type(e).__name__, e))
        return None, block


def reread_facts(store, paths, boards):
    """ADR-0040's and ADR-0058's re-read (src/facts.py): when the code or
    configuration that derives a row's facts has changed since the overlay
    was read, every saved posting is read again and the overlay rewritten,
    before anything is judged. Never raises: a failure is recorded, the old
    overlay stands, and the next run tries again."""
    current = facts.fingerprint()
    _, held = facts.load(paths)
    block = {"fingerprint": current, "reread": False, "failure": None}
    if held == {current}:
        return block
    try:
        texts = store.read_full()
        seen = storage.SeenStore.load_many([paths["seen"], paths["local_seen"]])
        records, counts = facts.reread(texts, boards, seen.first_seen_map(), ADAPTERS)
        facts.write(paths, records, current)
        block.update(reread=True, files=len(texts), **counts)
    except Exception as e:
        block["failure"] = redact_secrets("%s: %s" % (type(e).__name__, e))
    return block


def save_private_store(store, block, paths, run_at, key="pushed"):
    """Commit and push the run's aggregator files. Never raises; a failure is
    recorded in the block and the run exits 2. Called twice: once after the
    fetch, so the data goes first, and once after the sweep, for the
    aggregator outcomes it wrote, recorded under `key`. The caller closes
    the store."""
    if store is None:
        return
    try:
        files = private_store.files_to_push(paths)
        if key == "pushed":
            block["files"] = len(files)
        block[key] = bool(files and store.commit_and_push(files, "run %s" % run_at))
    except Exception as e:
        block["failure"] = redact_secrets("%s: %s" % (type(e).__name__, e))


def save_full_postings(run, store, block, run_at):
    """D11: every posting this run fetched that the private full branch does
    not hold yet, saved whole, descriptions included, as one file, and read
    back. Only then are the postings marked saved in both seen stores, so
    a failed save is retried by the next run that sees them listed. Never
    raises: a failure is the private store's failure, recorded in its block,
    so the run exits 2 and is marked failed at once (D9)."""
    pending = run.full_pending
    out = {"pending": len(pending), "saved": 0, "file": None, "verified": False,
           "failure": None}
    block["full"] = out
    if store is None:
        out["held"] = "the private store could not be restored; the next run saves them"
        return
    if not pending:
        return
    path = "%s/%s.json" % (storage.FULL_DIR,
                           run_at.replace(":", "").replace("-", ""))
    text = dumps(pending)
    try:
        store.save_full(path, text, "full postings %s" % run_at)
    except Exception as e:
        out["failure"] = redact_secrets("%s: %s" % (type(e).__name__, e))
        block["failure"] = block["failure"] or (
            "the full postings could not be saved: %s" % out["failure"])
        return
    saved = {r["identity"] for r in pending}
    for key in ("seen", "local_seen"):
        seen = storage.SeenStore.load(run.paths[key])
        for identity in saved & set(seen.entries):
            seen.mark_full_saved(identity, run_at)
        seen.save(run.paths[key])
    out.update(saved=len(pending), file=path, verified=True, bytes=len(text.encode("utf-8")))


def redact_secrets(text, environ=None):
    """Every secret the run holds, scrubbed, including the private store's
    token in the encoded form git sends it in. The audit of 2026-09-24 put an
    exception quoting that encoded header through the run, and it reached the
    run log intact while the raw token was scrubbed."""
    environ = os.environ if environ is None else environ
    for name in SECRET_ENVS:
        value = (environ.get(name) or "").strip()
        if value:
            text = text.replace(value, "<%s>" % name)
    token = (environ.get(storage.PRIVATE_STORE_TOKEN_ENV) or "").strip()
    if token:
        text = text.replace(storage.private_store_basic(token),
                            "<%s, encoded>" % storage.PRIVATE_STORE_TOKEN_ENV)
    return text


def month_so_far(now_iso, test_mode):
    """The month's Airtable calls per branch, projection and sweep together.
    The allowance is per workspace, so both modes' branches count (G7)."""
    month = now_iso[:7].replace("-", "")
    return {storage.data_branch(mode): month_to_date(
        storage.read_month_run_logs(month, mode), now_iso)
        for mode in (test_mode, not test_mode)}


def gone_path(paths):
    return "%s/%s" % (paths["local_agreement_dir"], GONE_FILE)


def read_gone(paths):
    """{identity: day} of the postings their source said are gone, or {}
    when none is stored. One that cannot be read raises: it is the closure
    test's evidence, and a closure test that fails is recorded and skipped,
    never run on half its evidence."""
    path = gone_path(paths)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        gone = loads(f.read())
    if not isinstance(gone, dict):
        raise ValueError("%s is not a map of identity to day" % GONE_FILE)
    return gone


def closure_for(run, boards, test_mode, no_commit, run_log, config):
    """ADR-0050's closure test over this run's state: last seen from both
    seen stores, the recent run logs with this run's own appended, and the
    postings their source said are gone (Brief 21, item 3). A no-commit run
    reads no branch and judges from this run alone."""
    seen = storage.SeenStore.load_many([run.paths["seen"], run.paths["local_seen"]])
    last_seen = {k: v.get("last_seen") for k, v in seen.entries.items()}
    logs = [] if no_commit else storage.read_recent_run_logs(config.run_log_window, test_mode)
    paginated = {b.board_id: bool(getattr(ADAPTERS[b.platform], "PAGINATED", False))
                 for b in boards}
    return Closure(last_seen, logs + [run_log], lambda board_id: paginated.get(board_id, False),
                   config.closed_after_polled_runs, iso(run.now), gone=read_gone(run.paths))


def retired_by(closure, config, now):
    """Whether a display group closed more than the retirement span ago."""
    def retired(g):
        day = closure.group_closed_on(g.members)
        return day is not None and older_than(day + "T00:00:00Z", config.retire_after_days, now)
    return retired


def project_display(run, no_commit, test_mode, restore_failure=None, retired=None, slot=None):
    """Project the filtered layer to `Jobs`, or to `Jobs test` in test mode.

    Returns (projection stages, the airtable block, failure or None, `Jobs`
    as written or None). Never raises: a failed projection is recorded, the
    run still commits, and the caller exits 2.

    **One read of `Jobs` serves the sweep too** (ADR-0060's Changes, the
    operator's yes of 2026-10-19): the read carries the sweep's fields as
    well as the projection's, and what the upsert wrote is merged into it
    (`projection.as_written`). A projection that failed hands the sweep
    nothing, and the sweep reads `Jobs` itself.

    **The evening sends against the last view of `Jobs`** (A1, the operator's
    approval of 2026-10-29 Pakistan time). Every run that reads `Jobs` stores
    it as its upsert left it, privately; a scheduled evening run with a view
    of the last JOBS_VIEW_HOURS sends what differs from that view and reads
    nothing. What it cannot see: a row he deleted by hand that day comes back
    at the next morning, and a field he edited is put right then too. A
    missing, stale or unreadable view, or a private store not restored, and
    the evening reads as before.

    **A private store that could not be restored withholds only the
    aggregator rows.** The operator's decision of 2026-09-24, D9: the public
    rows always update. Until then the whole projection failed, the seat's
    first design, so one expired token froze the display. The private
    outcome stores are unknown, so the aggregator rows are held back rather
    than projected against stores that might retire them. A group mixing a
    public row with an aggregator one retired only in the private store would
    come back. ADR-0001's key includes the publication date and an
    aggregator stamps its own, which is why the Motive role sits in `Jobs`
    twice rather than merged, so such a group is not expected; none has been
    looked for.

    **The month's Airtable calls are counted from both branches.** The
    allowance is per workspace and both modes spend it. The operator's go of
    2026-09-24, G7: before it, production counted 5 calls while the workspace
    had spent 22.

    **A no-commit run reaches no base and no private store.** It plans the
    projection from the local files and sends nothing, so the counts can be
    checked offline."""
    now_iso = iso(run.now)
    stages = {}
    client = reader = None
    try:
        described = description_fields_shown()
        held = load_sweep_config().held_from_display
        if no_commit:
            stages["mode"] = "dry run: a no-commit run reaches no base and no private store"
            records = projection.plan(projection.held_back(projection.load_rows(run.paths), held,
                                                           stages),
                                      now_iso, run.matcher,
                                      projection.identities_in(
                                          projection.public_store_texts(run.paths)
                                          + projection.private_store_texts(run.paths)), stages,
                                      retired=retired, described=described)
            return stages, {"calls_used": 0, "rows_sent": 0, "failure": None,
                            "would_send": len(records)}, None, None

        by_branch = month_so_far(now_iso, test_mode)
        # The display read back first, by the sweep's client, the one that
        # reads (the operator's decision of 2026-10-07); then the writer,
        # whose monthly guard counts the read's calls as spent.
        view, why = None, None
        if slot == "evening":
            view, why = (None, "the private store was not restored") if restore_failure \
                else read_jobs_view(run.paths, run.now, described)
        if view is not None:
            reader, shown = None, view
            stages["jobs_from"] = "the last view (A1)"
        else:
            reader = make_sweep_client(test_mode, sum(by_branch.values()))
            shown = reader.list_records(JOBS, tuple(dict.fromkeys(pipeline_fields(described)
                                                                  + JOBS_FIELDS)))
            stages["jobs_from"] = "read" + (": %s" % why if why else "")
        client = make_airtable_client(test_mode, sum(by_branch.values())
                                      + (reader.calls_used if reader is not None else 0))
        projection.project(run.paths, now_iso, run.matcher, client,
                           projection.private_store_texts(run.paths), stages,
                           public_only=bool(restore_failure), retired=retired,
                           displayed=lambda: shown, described=described, held=held)
        written = getattr(client, "written", None)
        jobs = None if written is None else projection.as_written(shown, written)
        if view is not None:
            # The evening runs no sweep, and the view's rows carry no record ID.
            jobs = None
        elif jobs is not None and not restore_failure:
            try:
                write_jobs_view(run.paths, now_iso, described, jobs)
            except (OSError, ValueError) as e:
                # The next evening reads, as before; never the fetch's cost.
                stages["jobs_view_failure"] = "%s: %s" % (type(e).__name__, e)
        return stages, with_reads(dict(client.counters(), failure=None,
                                       month_to_date_by_branch=by_branch), reader), None, jobs
    except Exception as e:
        failure = "%s: %s" % (type(e).__name__, e)
        for c in (client, reader):
            if c is not None:
                failure = c.redact(failure)
        failure = redact_secrets(failure)
        block = dict(client.counters()) if client is not None else {"calls_used": 0,
                                                                    "rows_sent": 0}
        block["failure"] = failure
        return stages, with_reads(block, reader), failure, None


# How far back the health step reads the branch's logs: more than its week
# at two scheduled runs a day and the operator's dispatches.
HEALTH_RUN_LOGS = 40
HEALTH_CONTRACT_LOGS = 10


def make_health_client(test_mode, used_this_month):
    """The one place the run builds the health table's writer, or None while
    its secret is unset. Tests replace it."""
    return AirtableClient.health_from_env(test_mode, health.HEALTH_FIELDS, health.KEY_FIELD,
                                          used_this_month=used_this_month,
                                          monthly_ceiling=monthly_ceiling())


def write_health(run_log, no_commit, test_mode, now, used_before):
    """The health rows of the last week no run has sent, this run's own
    failures among them (src/health.py). Never raises: a failure is recorded
    in the block, becomes a row itself on the next run that reaches the
    table, and costs the run nothing else. The keys are recorded as sent
    only once the upsert succeeded; a resend after a partial one matches the
    same rows."""
    if no_commit:
        return {"mode": "a no-commit run reaches no base", "calls_used": 0}
    block = {"calls_used": 0, "sent": [], "failure": None}
    client = None
    try:
        run_logs = storage.read_recent_run_logs(HEALTH_RUN_LOGS, test_mode) + [run_log]
        checks = storage.read_recent_logs(CONTRACT_LOG_DIR, HEALTH_CONTRACT_LOGS, test_mode)
        rows = health.pending(run_logs, checks, now)
        block["pending"] = len(rows)
        client = make_health_client(test_mode, used_before)
        if client is None:
            block["skipped"] = "no health table is configured for this mode"
            return block
        if rows:
            client.upsert(rows)
            block["sent"] = [r[health.KEY_FIELD] for r in rows]
        block.update(calls_used=client.calls_used, rows_sent=client.rows_sent)
    except Exception as e:
        failure = "%s: %s" % (type(e).__name__, e)
        if client is not None:
            failure = client.redact(failure)
            block["calls_used"] = client.calls_used
        block["failure"] = redact_secrets(failure)
    return block


def jobs_view_path(paths):
    return "%s/%s" % (paths["local_agreement_dir"], JOBS_VIEW_FILE)


def read_jobs_view(paths, now, described):
    """(the view's rows, None), or (None, why it cannot serve). A view that
    is missing, unreadable, older than JOBS_VIEW_HOURS, dated after now, or
    made for another set of fields is no view: the run reads `Jobs`."""
    path = jobs_view_path(paths)
    if not os.path.exists(path):
        return None, "no view of Jobs is stored"
    try:
        with open(path, encoding="utf-8") as f:
            doc = loads(f.read())
        at = datetime.fromisoformat(str(doc["at"]).replace("Z", "+00:00"))
        rows = doc["rows"]
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise ValueError("rows")
    except (OSError, ValueError, KeyError, TypeError) as e:
        return None, "the view could not be read (%s)" % type(e).__name__
    age = now - at
    if age < timedelta(0) or age > timedelta(hours=JOBS_VIEW_HOURS):
        return None, "the view is %.1f hours old" % (age.total_seconds() / 3600)
    if doc.get("described") is not described:
        return None, "the view was made for another set of fields"
    return [{"fields": dict(r)} for r in rows], None


def write_jobs_view(paths, at, described, jobs):
    """`Jobs` as this run's upsert left it, its fields alone."""
    rows = [dict(r.get("fields") or {}) for r in jobs]
    storage.write_atomic(jobs_view_path(paths),
                         dumps({"at": at, "described": described, "rows": rows}))


def with_reads(block, reader):
    """The projection's Airtable block with its read of `Jobs` counted in:
    `calls_used` is what the month's count sums, so a read it left out would
    be spent and never counted."""
    if reader is not None:
        block["read_calls"] = reader.calls_used
        block["calls_used"] = int(block.get("calls_used") or 0) + reader.calls_used
        if "month_to_date_before_run" in block:
            # The writer was told the read was already spent; before this
            # run, it was not.
            block["month_to_date_before_run"] -= reader.calls_used
    return block


def make_sweep_client(test_mode, used_this_month):
    """The one place the run builds the sweep's client. Tests replace it."""
    return SweepClient.from_env(test_mode, used_this_month=used_this_month,
                                monthly_ceiling=monthly_ceiling())


# How far back the sweep looks for the last copy step that finished: a week
# at two scheduled runs a day. None found, and it reads every table.
COPY_STEP_LOGS = 14


def last_copy_step_at(test_mode):
    """When the last run on this branch whose sweep read every table, so ran
    the copy step, and did not fail, ran; or None. The sweep reads the
    rejection tables for the copy step only if a status moved since. The
    previous run, whatever it did, was the mark until 2026-10-19: a copy
    step that failed would have been taken as done."""
    try:
        logs = storage.read_recent_run_logs(COPY_STEP_LOGS, test_mode)
    except Exception:
        return None
    for log in reversed(logs):
        sweep = log.get("sweep") if isinstance(log, dict) else None
        if isinstance(sweep, dict) and sweep.get("tables_read") and not sweep.get("failure"):
            return log.get("run_at")
    return None


# How many of this branch's recent run logs the clearing tool reads for the
# dry run a confirmed run must follow. Two scheduled runs a day and a few
# dispatches fit a two-day window many times over.
CLEARING_LOGS_READ = 20


def clear_display(run, no_commit, test_mode, request, private_ok, used_before, config):
    """ADR-0055's tool, when the dispatch asked for it. After the sweep, so
    the sweep's snapshot of origin cannot include what this writes, and a row
    cleared now is deleted by a later daily sweep, never by this run. Never
    raises: a failure is recorded, the run still commits, and it exits 2.

    **The mode reaches all three: the client, the logs and the tool.** A
    test-mode dispatch with a production client would set `Delete` on
    production `accepted` copies, and D12's path would then remove them.
    The fourth audit's F2 found nothing proving it."""
    table, days, confirmed = request
    if no_commit:
        return {"table": table, "older_than_days": days, "confirmed": confirmed,
                "mode": "a no-commit run reaches no base", "failure": None}
    client = tool = None
    try:
        client = make_sweep_client(test_mode, used_before)
        logs = storage.read_recent_run_logs(CLEARING_LOGS_READ, test_mode) if confirmed else []
        tool = clearing.Clearing(client, run.paths, run.now, private_ok, test_mode)
        report = tool.run(table, days, confirmed, logs, config.clearing_dry_run_valid_hours)
        report.update(client.counters())
        return report
    except Exception as e:
        failure = "%s: %s" % (type(e).__name__, e)
        if client is not None:
            failure = client.redact(failure)
        report = {"table": table, "older_than_days": days, "confirmed": confirmed,
                  "failure": redact_secrets(failure)}
        if client is not None:
            report.update(client.counters())
        # A clear that failed part-way has written some stores, and the next
        # sweep removes those rows as he asked. Say how many, so a green run
        # with a warning never hides a partial clear: confirming again
        # finishes it, counting those as already leaving.
        if tool is not None:
            report["stored_written"] = dict(tool.stores.written)
        return report


def sweep_display(run, no_commit, test_mode, slot, private_ok, closure, config, used_before,
                  closure_failure=None, jobs=None):
    """ADR-0050's sweep. The copy step runs on every committing run; the
    daily steps run except on the evening slot. Never raises: a failure is
    recorded, the run still commits, and the caller exits 2.

    `jobs` is `Jobs` as the projection read and wrote it; None, and the
    sweep reads `Jobs` itself.

    **The copy needs no closure test.** When it could not be built the copy
    still runs and the daily steps do not, and the run fails as a sweep
    failure so it is seen (the audit of 2026-09-25, nit 4).

    **A no-commit run reaches no base.** It sweeps nothing."""
    if no_commit:
        return {"mode": "dry run: a no-commit run reaches no base", "calls_used": 0,
                "failure": None}
    if slot == "evening":
        # A1: the copy step runs on mornings only, the operator's approval of
        # 2026-10-29 Pakistan time. A status he sets in the day is copied the
        # next morning; the evening's reads of the rejection tables and of
        # `Jobs` for them are the calls this saves.
        return {"mode": "the evening runs no sweep (A1); the next morning copies the day's "
                        "statuses", "daily": False, "calls_used": 0, "failure": None}
    daily = slot != "evening" and closure_failure is None
    client = None
    try:
        client = make_sweep_client(test_mode, used_before)
        report = Sweep(client, run.paths, run.now, run.matcher, closure, config,
                       private_ok).run(daily, since=last_copy_step_at(test_mode), jobs=jobs,
                                       by_hand=slot == "manual")
        report.update(client.counters())
        report["failure"] = None if closure_failure is None else (
            "the closure test could not be built, so only the copy ran: %s" % closure_failure)
        return report
    except Exception as e:
        failure = "%s: %s" % (type(e).__name__, e)
        if client is not None:
            failure = client.redact(failure)
        block = dict(client.counters()) if client is not None else {"calls_used": 0}
        block.update(daily=daily, failure=redact_secrets(failure))
        return block


# The private files ADR-0053's check keeps, in the private store's own
# `agreement/`, which it pushes: the postings in disagreement, and the
# ones waiting for a later walk to say whether the search returns them. The
# public run log carries counts alone: an aggregator's postings never reach
# the public branch.
AGREEMENT_FILE = "agreement_disagreements.json"
AGREEMENT_PENDING_FILE = "agreement_pending.json"
# Where a walk the cap stopped left off, one entry a board (the fifth audit's
# F1). Private, beside the agreement check's files: a cursor can be a posting's
# own ID, Startup.jobs' is.
WALK_RESUME_FILE = "walk_resume.json"
# A1, the operator's approval of 2026-10-29 Pakistan time: the last read of
# `Jobs`, as the upsert left it, so the evening sends against it rather than
# reading again, about 100 calls a month at 225 rows. Private, beside the
# agreement check's files: it names aggregator rows. Fields only, no record IDs.
JOBS_VIEW_FILE = "jobs_view.json"
# Brief 21, item 3, the operator's approval of 2026-11-23: each posting whose
# source answered, when asked about it alone, that it no longer lists it,
# with the day, by identity. Private, beside the agreement check's files: it
# names aggregator postings. The closure test reads it (src/closure.py).
GONE_FILE = "gone_at_source.json"
# The most postings one morning asks about. Startup.jobs paces itself at one
# request every 3.5 seconds, so 120 is about seven minutes and 120 of the
# run's 400 requests; `Jobs` held 55 of its rows on 2026-11-23. The oldest
# first seen are asked first, so a longer list waits a morning, never forever.
GONE_CHECK_CAP = 120
# How old the view may be. A morning run lands about 03:30 to 07:00Z and an
# evening one 17:30 to 23:00Z, so a view from that morning is 10 to 19
# hours old; an older one means the morning failed, and the evening reads.
JOBS_VIEW_HOURS = 22
# How long a browse posting the search has not returned waits before its
# absence can count. The search trails browse by hours: at the fourth audit's
# sample its newest posting was 6.3 hours old, older than all 20 on browse's
# first page. The search board is walked on both runs since 2026-10-03, so in
# practice the next walk twelve hours on decides; the longest the search was
# measured trailing a posting that day was 6.1 hours.
AGREEMENT_WAIT_HOURS = 12


def agreement(browse, search, searched_before, pending, eligibility, source, now, walk=None):
    """ADR-0053's check, as a function of what was read: `browse`, one page of
    the whole feed; `search`, what this run's country search returned;
    `searched_before`, every identity the search board stored on earlier
    walks; and `pending`, the postings earlier checks left waiting. Returns
    (counts, the postings still waiting, the postings in disagreement).

    **A browse posting is excluded by the search when neither this walk nor
    any earlier one returned it.** Not "absent from the pages read": the
    search pins four old postings on page one and its order has small
    inversions, so a window over the pages read would count a posting on an
    unread page as excluded. The seen store holds everything the search ever
    returned, which is the fact the check needs.

    **Every posting on the page is compared, now or on a later walk.** One
    the search has returned agrees. One the location rule would drop agrees
    whatever the search does. One the rule would admit and the search has
    not returned waits, privately, because browse's first page is minutes
    old and the search trails it by hours, so its absence today means
    nothing. A later walk decides: returned, it agrees; still absent once
    `AGREEMENT_WAIT_HOURS` have passed, on a walk that read back to its
    publication date, it is a disagreement. The first build compared only
    postings no newer than the search's newest, which on the live feed was
    none of them: 0 of 20, the fourth audit's F3.

    **A disagreement is an excluded posting ADR-0041 would admit**: the
    search has dropped something the operator could apply to."""
    searched = {"%s:%s" % (source, p.external_id) for p in search} | set(searched_before)
    counts = {"browse_read": len(browse), "returned_by_search": 0, "rule_excludes": 0,
              "newly_waiting": 0, "returned_since": 0, "disagreements": 0, "still_waiting": 0,
              "gave_up": 0}
    waiting = {e["identity"]: e for e in pending}
    for p in browse:
        identity = "%s:%s" % (source, p.external_id)
        if identity in searched:
            counts["returned_by_search"] += 1
        elif not rule_location(p, eligibility).keep:
            counts["rule_excludes"] += 1
        elif identity not in waiting:
            waiting[identity] = {"identity": identity, "source": source, "title": p.title,
                                 "location": p.location, "published_at": iso(p.published_at),
                                 "waiting_since": iso(now)}
            counts["newly_waiting"] += 1
    still, disagree = [], []
    for identity, e in sorted(waiting.items()):
        if identity in searched:
            counts["returned_since"] += 1
            continue
        published = e.get("published_at")
        if published and now - _parse(published) > timedelta(days=eligibility.max_age_days):
            # Older than any walk reads back to, so no later walk can settle
            # it, and the waiting list must not grow for ever. Counted.
            counts["gave_up"] += 1
            continue
        waited = now - _parse(e["waiting_since"]) >= timedelta(hours=AGREEMENT_WAIT_HOURS)
        # The walk must have covered its date for an absence to mean
        # anything, by the walk's own record: stopped at a mark older than
        # the posting, or read to the feed's end. Never by its oldest
        # posting, which a pinned one makes meaningless, as the closure test
        # learned on 2026-10-02. One with no date is judged on the wait
        # alone, so it cannot wait for ever.
        covered = published is None or walk_covered(walk, published)
        (disagree if waited and covered else still).append(e)
    counts["disagreements"], counts["still_waiting"] = len(disagree), len(still)
    return counts, still, disagree


def _parse(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc)


def budget_line(run_log, by_branch, config, now):
    """ADR-0050's guard: the month to date, and a loud line once it passes
    the configured share of the allowance before the configured day. Airtable
    warns of nothing, and its grace period is available once ever (ADR-0004).
    """
    spent = sum(by_branch.values())
    for key in CALL_LOG_KEYS:
        spent += int((run_log.get(key) or {}).get("calls_used") or 0)
    allowance = int((run_log.get(RUN_LOG_KEY) or {}).get("monthly_ceiling") or 1000)
    block = {"month_to_date": spent, "allowance": allowance,
             "share": round(spent / allowance, 3), "warning": None}
    if spent > config.budget_warning_share * allowance and now.day < config.budget_warning_before_day:
        block["warning"] = ("the month's Airtable calls are at %d of %d, past %d%% before day %d"
                            % (spent, allowance, round(config.budget_warning_share * 100),
                               config.budget_warning_before_day))
    return block


# D3: how far back a run looks for the Health rows already sent, the first
# time it counts the base's records with no count of its own before it. Every
# production run log since go-live is about a hundred.
RECORDS_SEED_LOGS = 2000
# How a count names the tables of a mode that has never counted.
OTHER_MODE_UNCOUNTED = "the other mode's tables"


def records_line(run_log, previous, other, config, seed_logs=()):
    """D3, the operator's approval of 2026-10-29 (Pakistan time): the base's
    records as this run knows them, with no call of its own, and a warning at
    `records_warning_at`. Airtable's free plan holds 1,000 records a base and
    says nothing of what happens at the limit.

    - `Jobs`: as this run read it, less the rows its sweep deleted.
    - Each classification table: as read this run, or as the last count
      carried it, plus the copies made and less those deleted this run.
    - `Health`: the last count, the first time every row the logs record as
      sent (`seed_logs`). The rows this run sends are added once they are
      sent (`count_records`), since the warning must go out with them.
    - The other mode's tables, the test tables for a production run: its last
      run's own count, with its date.

    Rows deleted by hand are not seen, which can only make it high. A table
    never yet read is named in `unknown` and left out rather than guessed,
    which can make it low until a morning has read it; mornings read the
    copy tables, so that is one day. The other mode's tables, when it has
    never counted, are named there too (the fifth audit's F13): they add
    nought until its next run, which may be far off. `previous` and `other`
    are the last run logs of this mode and the other."""
    prev = (previous or {}).get("records") or {}
    tables = dict(prev.get("tables") or {})
    sweep = run_log.get("sweep") or {}
    jobs = sweep.get("jobs_rows")
    if jobs is None:
        jobs = (run_log.get("projection") or {}).get("rows_in_base")
    if jobs is not None:
        tables["jobs"] = max(int(jobs) - int(sweep.get("deleted_from_jobs") or 0), 0)
    read = sweep.get("table_rows") or {}
    for t in CLASSIFICATION_TABLES:
        base = read.get(t, tables.get(t))
        if base is None:
            continue
        made = int((sweep.get("copied") or {}).get(t) or 0)
        gone = sum(int((sweep.get(key) or {}).get(t) or 0)
                   for key in ("copies_deleted", "stale_copies_deleted"))
        tables[t] = max(int(base) + made - gone, 0)
    health = prev.get("health")
    if health is None:
        health = sum(len((log.get(HEALTH_LOG_KEY) or {}).get("sent") or []) for log in seed_logs)
    health = int(health)
    own = sum(tables.values()) + health
    other_records = (other or {}).get("records") or {}
    other_own = other_records.get("own")
    estimate = own + int(other_own or 0)
    unknown = sorted({"jobs", *CLASSIFICATION_TABLES} - set(tables))
    if other_own is None:
        unknown.append(OTHER_MODE_UNCOUNTED)
    block = {"tables": tables, "health": health, "own": own,
             "other_mode": other_own, "other_mode_counted_at": (other or {}).get("run_at")
             if other_own is not None else None,
             "estimate": estimate, "unknown": unknown,
             "limit": AIRTABLE_BASE_RECORDS, "warning": None}
    if estimate >= config.records_warning_at:
        block["warning"] = ("the base holds about %d of its %d records by this run's count, past "
                            "%d; rows deleted by hand are not seen, so it may be fewer"
                            % (estimate, AIRTABLE_BASE_RECORDS, config.records_warning_at))
    return block


def count_records(run_log, test_mode, config):
    """`records_line` over the branches' last run logs, the seed read only
    when this mode has never counted. A count that cannot be made never costs
    the fetch: the failure is named and the run goes on."""
    try:
        previous = (storage.read_recent_run_logs(1, test_mode) or [None])[-1]
        other = (storage.read_recent_run_logs(1, not test_mode) or [None])[-1]
        seed = () if ((previous or {}).get("records") or {}).get("health") is not None else \
            storage.read_recent_run_logs(RECORDS_SEED_LOGS, test_mode)
        return records_line(run_log, previous, other, config, seed_logs=seed)
    except Exception as e:
        return {"failure": redact_secrets("%s: %s" % (type(e).__name__, e)), "warning": None}


def add_sent_health_rows(records, health_block):
    """The `Health` rows this run sent, added to the count after they were."""
    sent = int((health_block or {}).get("rows_sent") or 0)
    if sent and "own" in records:
        for key in ("health", "own", "estimate"):
            records[key] += sent


class Run:
    def __init__(self, boards, client, now=None, test_mode=False, matcher=None, slot=None,
                 private_unavailable=None):
        self.boards = boards
        self.client = client
        self.now = now or datetime.now(timezone.utc)
        self.test_mode = test_mode
        self.matcher = matcher or TitleMatcher()
        self.paths = storage.layout(test_mode)
        self.board_logs = []
        self.stopped = None
        # D11: each posting as the board returned it, by identity, and the ones
        # the private full branch does not hold yet.
        self.full = {}
        self.full_pending = []
        # ADR-0048: which scheduled slot this run is, from the workflow. None
        # for a dispatch or a local run, which polls every board.
        self.slot = slot
        # ADR-0047: why the private store is unavailable, or None. An
        # aggregator polled without it would keep nothing and be first
        # contact next time too, so it is not polled.
        self.private_unavailable = private_unavailable
        # ADR-0053: every identity each board stored, for the agreement
        # check's "has the search ever returned it". Filled by execute().
        self.board_seen = {}

    # ------------------------------------------------------------ per board
    def poll(self, board, seen_first_seen):
        """Fetch, parse and normalise one board. Raises only for stop
        conditions; a board-level failure is recorded and the run continues,
        because one dead board must not cost the other ten."""
        adapter = ADAPTERS[board.platform]
        log = {"board": board.board_id, "fetched": 0, "parse_problems": 0,
               "new": 0, "kept": 0, "drops": {}, "status": "ok", "detail": None}
        auth_env = getattr(adapter, "AUTH_ENV", None)
        if auth_env and not (os.environ.get(auth_env) or "").strip():
            # A keyed source without its key is not polled, and says so; no
            # request is made, and no other source is touched.
            log["status"] = "failed"
            log["detail"] = "%s is not set, so this keyed source was not polled" % auth_env
            self.board_logs.append(log)
            return []
        try:
            if getattr(adapter, "PAGINATED", False):
                payload = self._fetch_pages(adapter, board, log)
            elif getattr(adapter, "decode", None):
                # A feed that is not JSON, We Work Remotely's RSS: fetched as
                # text through the same client, decoded by its adapter.
                payload = adapter.decode(self.client.get_text(adapter.url_for(board),
                                                              board.source))
            else:
                payload = self.client.get_json(adapter.url_for(board), board.source)
                # A feed found through a first request, Hacker News' month's
                # thread: the adapter names the second, which is what it parses.
                follow = getattr(adapter, "follow", None)
                found = follow(board, payload) if follow else None
                if found:
                    payload = self.client.get_json(found, board.source)
            if getattr(adapter, "DETAIL", False):
                self._fetch_details(adapter, board, payload, seen_first_seen, log)
        except (BudgetExhausted, CircuitOpen) as stop:
            log["status"] = "not reached"
            log["detail"] = str(stop)
            self.board_logs.append(log)
            raise
        except HttpError as e:
            log["status"] = "failed"
            log["detail"] = str(e) if is_publishable(board.source) \
                else public_detail(e, board.source)
            self.board_logs.append(log)
            return []
        except Exception as e:
            # Distinct from "failed" on purpose: a board answering 500 is the
            # board's problem, an unexpected exception here is ours, and a run
            # log that spelled them the same would hide our own bugs among
            # theirs.
            log["status"] = "error"
            log["detail"] = public_detail(e, board.source)
            self.board_logs.append(log)
            return []

        try:
            parsed = adapter.parse(payload, board)
        except Exception as e:
            log["status"] = "unparseable"
            log["detail"] = public_detail(e, board.source)
            self.board_logs.append(log)
            return []

        log["fetched"] = len(parsed.postings)
        log["parse_problems"] = len(parsed.problems)
        served = getattr(adapter, "served", None)
        if served:
            # A fixed-window feed: the items it sent, which the window check
            # compares with the window. `fetched` is the postings parsed, and
            # Remote OK's legal notice made a full window read as one short.
            log["served"] = served(payload)
        if getattr(adapter, "AGREEMENT_URL", None):
            self._agreement(adapter, board, parsed.postings, log)
        rows = normalise(parsed.postings, board, self.now, seen=seen_first_seen)
        # D11: the posting whole, for the private full branch. Keyed the way
        # the normaliser keys a row, so only what became a row is kept.
        raw = {"%s:%s" % (p.source, p.external_id): p.raw
               for p in parsed.postings if p.raw is not None}
        for row in rows:
            if row.identity in raw:
                self.full[row.identity] = {"identity": row.identity, "source": row.source,
                                           "board_id": row.board_id,
                                           "fetched_at": iso(self.now),
                                           "posting": raw[row.identity]}
        # ADR-0050's closure test: a paginated feed read only to its stop did
        # not look at anything older than this, so an absence there is not
        # evidence of closure.
        published = [r.published_at for r in rows if r.published_at]
        log["oldest_published"] = min(published) if published else None
        self.board_logs.append(log)
        self._log_for = log
        return rows

    def _fetch_details(self, adapter, board, payload, seen_first_seen, log):
        """ADR-0028: a posting's detail is asked for once, ever, when the
        run first sees it; a posting the seen store holds is read from the
        list alone, its row already stored. What the detail gives is merged
        into the posting in place, so the parse reads it and the full branch
        saves it (D11), and a later re-read finds the description there.

        A detail that fails costs that posting its description, never the
        board its postings: the posting is stored from the list, its
        description recorded as not read, and counted here. A stop, the
        budget or the platform's breaker, ends the board as any request's
        does."""
        asked = failed = 0
        for entry in (payload.get(adapter.POSTINGS_AT) or []
                      if isinstance(payload, dict) else []):
            external_id = adapter.external_id_of(entry)
            if not external_id or "%s:%s" % (board.source, external_id) in seen_first_seen:
                continue
            asked += 1
            try:
                detail = self.client.get_json(adapter.detail_url(board, external_id),
                                              board.source)
            except HttpError:
                failed += 1
                continue
            entry.update(adapter.from_detail(detail))
        log["details"] = asked
        log["details_failed"] = failed

    def _agreement(self, adapter, board, search, log):
        """ADR-0053: one page of the whole feed against what the search
        returned, one request. Counts in the public log; the postings waiting
        and the postings in disagreement in the private store's `agreement/`,
        out of its outcome stores since 2026-10-03. A failure here is recorded
        and never costs the board its postings."""
        pending_path = "%s/%s" % (self.paths["local_agreement_dir"], AGREEMENT_PENDING_FILE)
        try:
            payload = self.client.get_json(adapter.AGREEMENT_URL, board.source)
            browse = adapter.parse(payload, board).postings
            held = storage.read_records(pending_path)
            pending = [e for e in held if e.get("source") == board.source]
            others = [e for e in held if e.get("source") != board.source]
        except (BudgetExhausted, CircuitOpen):
            raise
        except Exception as e:
            log["agreement"] = {"failure": public_detail(e, board.source)}
            return
        counts, still, disagree = agreement(browse, search,
                                            self.board_seen.get(board.board_id, ()), pending,
                                            ELIGIBILITY, board.source, self.now,
                                            walk=log.get("walk"))
        log["agreement"] = counts
        if still != pending:
            storage.write_atomic(pending_path, dumps(others + still))
        if disagree:
            checked = iso(self.now)
            storage.append_delta(
                "%s/%s" % (self.paths["local_agreement_dir"], AGREEMENT_FILE),
                [dict(e, key="%s|%s" % (e["identity"], checked), checked_at=checked)
                 for e in disagree], key="key")
            print("::warning::ADR-0053: the %s search has not returned %d posting(s) the "
                  "location rule would admit, a day after browse listed them; the private "
                  "store names them" % (board.board_id, len(disagree)))

    def _fetch_pages(self, adapter, board, log):
        """Read a paginated feed newest-first until it reaches what is already
        stored, or what is too old to admit, then stop. The anchor is the
        newest publication date actually stored by this board, never the
        previous run's clock: this feed is known to trail by at least 97.7
        minutes, so a clock anchor would step over postings that arrive late
        and never look again. A feed with no dates, Manatal's, never stops on
        the mark and is read to its end."""
        floor = walk_floor(board.source, self.now) or ""
        if self.slot in board.deep_slots:
            # ADR-0053's Changes, 2026-10-16: on this slot the walk reads past
            # what is stored, so a posting that reached the feed after the
            # walks that covered its date is read. The other slot keeps the
            # mark. To the feed's end, not the age limit, since 2026-11-08 (the
            # fifth audit's F1): the search is in date order only for its first
            # thirteen pages or so that day. Below them a page wholly older than
            # the week can sit above postings dated this week, page 65 holding
            # one dated the day before, so a walk stopping at the first such
            # page reads none of them. With the cap, about 300 postings of 1,920
            # had never been read; with the age rule held aside, the rules keep
            # 87 of them.
            mark = ""
        else:
            mark = max(self.high_water.get(board.board_id) or "", floor)
        # The pages merged under the adapter's own key, Himalayas' `jobs`,
        # Manatal's `results`, so its parse reads them as one response.
        merged = {adapter.POSTINGS_AT: []}
        stopped_by, cursor, pages = self._walk(adapter, board, merged, None, mark, 0)
        # What the cap left unread, read on from where it stopped (the fifth
        # audit's F1). The next walk's mark is the newest posting stored, so a
        # walk stopping there never reached the rest, and by the time a deep
        # walk did, a posting past seven days was dropped at first sight: lost,
        # not late. Startup.jobs' first walk lost about eleven hours that way.
        held = self._held_walk(board, log)
        resume, tail = None, None
        if stopped_by == "cap":
            # No pages left this run. The older of the two marks, so a walk
            # capped twice still owes everything the first one left.
            resume = {"board": board.board_id, "cursor": cursor,
                      "mark": min(mark, held["mark"]) if held else mark,
                      "capped_at": held.get("capped_at") if held else iso(self.now)}
        elif held and stopped_by != "end" and self._tail_mark(held, floor) < mark:
            # The rest is what lies between the held mark, or the age limit if
            # that is later, and this walk's own. A deep walk's own mark is no
            # mark, so a walk read to its end, or stopped by the cap above: a
            # held mark of none means the deep walk was cut short, and its
            # tail reads to the end too.
            tail_mark = self._tail_mark(held, floor)
            pages_before = pages
            try:
                how, cursor, pages = self._walk(adapter, board, merged, held["cursor"],
                                                tail_mark, pages)
            except HttpError as e:
                # What the walk already read is kept and the rest waits: a
                # stale cursor must not cost the board its new postings.
                how, cursor = "failed: %s" % type(e).__name__, held["cursor"]
            tail = {"stopped_by": how, "mark": tail_mark, "pages": pages - pages_before}
            if how == "cap" or how.startswith("failed"):
                resume = dict(held, cursor=cursor)
        self._keep_walk(board, held, resume)
        log["pages"] = pages
        # What the walk covered, for ADR-0050's closure test: stopped at the
        # mark, it read every posting newer than the mark; at the feed's end,
        # every posting. Its oldest posting says nothing, because the search
        # pins old postings on page one: every walk from 2026-09-27 to 10-02
        # logged 2026-09-16 as its oldest, one page or thirty, and the
        # closure test read that as reaching back to 09-16. It marked 47 open
        # Himalayas rows closed on 10-01 and 10-02, hiding them from the
        # `To review` view, fifteen days from being retired for good. A tail
        # read on from an earlier walk is logged beside it and claims nothing
        # for that test, and its cursor never reaches this public log.
        log["walk"] = {"stopped_by": stopped_by, "mark": mark}
        if tail:
            log["walk"]["tail"] = tail
        # The cap cuts the oldest days of the window unannounced, and only
        # `pages: 40` showed it: a recovery walk after several failed saves,
        # in a busy week, is the case (the fourth audit's F17). Logged and
        # warned, so it is read on the run's page, and a row in `Health`.
        log["capped"] = resume is not None
        if resume is not None:
            print("::warning::%s: the walk reached its cap of %d pages before the stop mark "
                  "or the age limit, so older postings in the window were not read; the next "
                  "walk reads on from where this one stopped" % (board.board_id, MAX_PAGES))
        return merged

    def _walk(self, adapter, board, merged, cursor, mark, pages):
        """Read pages from `cursor` into `merged` until a page is wholly at or
        before `mark`, the feed ends, or the run's pages reach the cap. Returns
        how it stopped, the cursor to read on from if the cap stopped it, and
        the pages read so far, this run's head and tail together."""
        key = adapter.POSTINGS_AT
        while pages < MAX_PAGES:
            payload = self.client.get_json(adapter.url_for(board, cursor), board.source,
                                           **source_options(adapter))
            pages += 1
            merged[key].extend(payload.get(key, []))
            if adapter.stop_after(payload, mark):
                return "mark", None, pages
            cursor = adapter.next_cursor(payload)
            if not cursor:
                return "end", None, pages
        return "cap", cursor, pages

    @staticmethod
    def _tail_mark(held, floor):
        return max(held["mark"], floor) if held["mark"] else ""

    def _resume_path(self):
        return "%s/%s" % (self.paths["local_agreement_dir"], WALK_RESUME_FILE)

    def _held_walk(self, board, log):
        """Where an earlier walk of this board stopped at the cap, or None.
        With the private store down its file was not restored, so nothing is
        known; a file that cannot be read costs the tail, never the walk."""
        if self.private_unavailable:
            return None
        try:
            for entry in storage.read_records(self._resume_path()):
                if (entry.get("board") == board.board_id and entry.get("cursor")
                        and isinstance(entry.get("mark"), str)):
                    return entry
        except (ValueError, storage.StorageError) as e:
            log["walk_resume_failure"] = type(e).__name__
        return None

    def _keep_walk(self, board, held, resume):
        """Write this board's entry only when it changed, so a run with no
        capped walk leaves the file as it found it. Never with the private
        store down: nothing here could reach origin."""
        if self.private_unavailable or resume == held:
            return
        try:
            others = [e for e in storage.read_records(self._resume_path())
                      if e.get("board") != board.board_id]
        except (ValueError, storage.StorageError):
            others = []
        storage.write_atomic(self._resume_path(),
                             dumps(others + ([resume] if resume else [])))

    def _check_gone(self):
        """Brief 21, item 3, the operator's approval of 2026-11-23: ask a
        source that can say so whether each of its rows `Jobs` shows is still
        listed, and record the ones it says are gone, with the day.

        Startup.jobs is walked newest first and never whole, so its absence
        can never close a posting, and the resume chat found ten of its rows
        dead on 11-22 that nothing had marked. Its API answers 404 for a
        posting it no longer lists and 200 for a live one of any age, tested
        on the 55 rows `Jobs` held that day.

        **Which rows:** the last view of `Jobs` (A1's file), each row of a
        board whose adapter names a per-posting URL and that was polled
        cleanly this run, not already recorded; oldest first seen first, at
        most GONE_CHECK_CAP. **Mornings only,** when the sweep that marks
        `Closed` runs (A1). **Never with the private store down:** the record
        it adds to could not be restored, nor reach origin.

        Only the source's own answer counts: any other status, or no answer,
        proves nothing and is counted, never recorded. The public run log
        carries counts alone; the identities stay in the private file.
        Returns the run log's block, or None when no board here can be asked."""
        boards = {b.board_id: b for b in self.boards
                  if hasattr(ADAPTERS[b.platform], "posting_url")}
        if not boards:
            return None
        block = {"checked": 0, "gone": 0, "open": 0, "unanswered": 0}
        if self.slot == "evening":
            block["skipped"] = "mornings only, when the sweep that marks Closed runs (A1)"
            return block
        if self.private_unavailable:
            block["skipped"] = ("the private store could not be restored, so the record of "
                                "gone postings is unknown (ADR-0047)")
            return block
        askable = {l["board"] for l in self.board_logs if l.get("status") == "ok"}
        view_path = "%s/%s" % (self.paths["local_agreement_dir"], JOBS_VIEW_FILE)
        try:
            gone = read_gone(self.paths)
            with open(view_path, encoding="utf-8") as f:
                rows = loads(f.read())["rows"]
        except FileNotFoundError:
            block["skipped"] = "no view of Jobs is stored, so no row to ask about"
            return block
        except (OSError, ValueError, KeyError, TypeError) as e:
            block["skipped"] = ("the view of Jobs or the record of gone postings could not "
                                "be read (%s)" % type(e).__name__)
            return block
        asks = sorted((str(r.get("First seen") or ""), r["Identity"], r["Board"])
                      for r in rows if isinstance(r, dict) and r.get("Board") in boards
                      and r.get("Board") in askable and r.get("Identity")
                      and r["Identity"] not in gone)
        block["waiting"] = max(0, len(asks) - GONE_CHECK_CAP)
        day = iso(self.now)[:10]
        found = {}
        for _, identity, board_id in asks[:GONE_CHECK_CAP]:
            board = boards[board_id]
            adapter = ADAPTERS[board.platform]
            try:
                status = self.client.status_of(
                    adapter.posting_url(identity.split(":", 1)[1]), board.source,
                    answers=(adapter.GONE_STATUS,), **source_options(adapter))
            except (BudgetExhausted, CircuitOpen) as e:
                block["stopped"] = str(e)
                break
            except HttpError:
                block["unanswered"] += 1
                continue
            block["checked"] += 1
            if status == adapter.GONE_STATUS:
                found[identity] = day
            else:
                block["open"] += 1
        block["gone"] = len(found)
        if found:
            try:
                storage.write_atomic(gone_path(self.paths), dumps(dict(gone, **found)))
            except OSError as e:
                block["failure"] = ("the record of gone postings could not be written: %s"
                                    % type(e).__name__)
        return block

    # ---------------------------------------------------------------- main
    def execute(self):
        seen = storage.SeenStore.load_many([self.paths["seen"], self.paths["local_seen"]])
        first_seen = seen.first_seen_map()
        # Per board, never per source. Himalayas' search board replaced browse
        # on 2026-09-26, and browse reached about a third of each day; stopped
        # at browse's mark, search would never fetch the eligible postings of
        # the week that browse missed. Entries stored before boards were
        # recorded set no mark, so a board's first walk reads back to the age
        # floor. The operator's yes, 2026-09-26.
        #
        # Only a posting saved in full sets a mark (D11). One whose full save
        # failed is then reached again by the next walk and saved, as an ATS
        # posting is by the next run that still lists it. The run of
        # 2026-09-27T03:59Z stored 361 new Himalayas postings and could save
        # none of the 460 it fetched in full.
        self.high_water = {}
        for identity, entry in seen.entries.items():
            if entry.get("board_id"):
                self.board_seen.setdefault(entry["board_id"], set()).add(identity)
        for entry in seen.entries.values():
            board_id, published = entry.get("board_id"), entry.get("published_at")
            if board_id and published and entry.get("full_saved_at"):
                self.high_water[board_id] = max(self.high_water.get(board_id, ""), published)

        all_rows, reached, stops = [], set(), []
        try:
            for board in self.boards:
                if not board.polled_on(self.slot):
                    # ADR-0048: skipped, and said so, so a skipped source is
                    # visible rather than absent and never reads as broken.
                    self.board_logs.append({
                        "board": board.board_id, "fetched": 0, "parse_problems": 0,
                        "new": 0, "kept": 0, "drops": {}, "status": "skipped",
                        "detail": "polled on the %s run only (ADR-0048); this is the %s run"
                                  % (" and ".join(board.poll_slots), self.slot)})
                    continue
                if self.private_unavailable and not is_publishable(board.source):
                    self.board_logs.append({
                        "board": board.board_id, "fetched": 0, "parse_problems": 0,
                        "new": 0, "kept": 0, "drops": {}, "status": "skipped",
                        "detail": "the private store could not be restored, so nothing "
                                  "fetched here could be kept (ADR-0047); the run log's "
                                  "private_store block says why"})
                    continue
                try:
                    rows = self.poll(board, first_seen)
                except CircuitOpen as stop:
                    # A platform's open breaker ends its own boards and no
                    # other's: the client keeps one per platform, so this
                    # platform's next board is refused unasked and the next
                    # platform is polled. On 2026-10-14T03:47Z five Manatal
                    # boards refused in a row, and the run's one breaker left
                    # all six Workable boards unread.
                    if str(stop) not in stops:
                        stops.append(str(stop))
                    continue
                reached.add(board.board_id)
                all_rows.extend(rows)
        except BudgetExhausted as stop:
            stops.append(str(stop))
        # Stopped, and exit 2, whenever a board went unread for either cause.
        self.stopped = "; ".join(stops) or None

        # Every board gets a line, including the ones never reached.
        for board in self.boards:
            if board.board_id not in {l["board"] for l in self.board_logs}:
                self.board_logs.append({"board": board.board_id, "fetched": 0,
                                        "parse_problems": 0, "new": 0, "kept": 0,
                                        "drops": {}, "status": "not reached",
                                        "detail": self.stopped})
        gone_check = self._check_gone()

        # ADR-0003's row of 2026-12-25: one posting, one record. A posting a
        # source lists once per place (Workable, once per city) is merged
        # here, before it is judged or stored, its places kept, so the chain
        # keeps it if any place is open to him, as it did city by city. The
        # run of 2026-12-23T19:35Z stored 5,075 Workable records for 1,682
        # postings. Repeats that differ in more than their place stay apart
        # and are named in the run log, his to settle.
        fetched_records = len(all_rows)
        merged, differ = storage.merge_repeats([r.as_record() for r in all_rows])
        all_rows = [Row(**r) for r in merged]
        self.repeats = {"records": fetched_records,
                        "postings": len({r.identity for r in all_rows}),
                        "kept_apart_by_field": differ}

        new_rows, _ = split_new(all_rows, seen.identities)

        # Raw first: everything fetched is stored before anything is judged.
        by_source, source_class = {}, {}
        for row in new_rows:
            by_source.setdefault(row.source, []).append(row)
        for board in self.boards:
            source_class[board.source] = board.source_class
        raw_written = {}
        for source, rows in sorted(by_source.items()):
            raw_written[source] = storage.append_delta(
                storage.raw_path(source, self.test_mode,
                                 source_class.get(source, "ats")),
                [r.as_record() for r in rows])
        self.source_class = source_class

        kept, drops = apply_chain(all_rows, iso(self.now), matcher=self.matcher)
        kept_rows = [row for row, _ in kept]
        new_kept, _ = split_new(kept_rows, seen.identities)
        # ADR-0020 governs every store, so the filtered layer splits the same
        # way the raw layer does: an aggregator's kept rows are rows.
        filtered_local = storage.append_delta(
            self.paths["local_filtered"],
            [r.as_record() for r in new_kept if not is_publishable(r.source)])
        filtered_written = storage.append_delta(
            self.paths["filtered"],
            [r.as_record() for r in new_kept if is_publishable(r.source)]) + filtered_local

        # ADR-0030: the filtered layer must track the rules in force, and the
        # only place that can be guaranteed is inside the run that writes it.
        # A rule change otherwise needs someone to remember, and forgetting is
        # invisible: no later run offers those postings again.
        #
        # It runs after the normal write, so at the end of every run the
        # layer matches the rules. It appends nothing when there is no gap,
        # which is the usual case, and costs one pass over the raw layer.
        #
        # **Counted separately, and that separation is the point.** If the
        # normal write path broke, this would quietly write the same rows and
        # the run would look healthy. A run whose `written_filtered` is 0
        # while `backfilled` is 8 is a defect wearing a working run's clothes,
        # and only two numbers make it visible.
        #
        # `self.paths` already carries the run's mode, so a test run backfills
        # data/test/ and can never heal production. That is asserted by a test,
        # because inheriting it silently is exactly how it would stop being true.
        backfilled = backfill(self.paths, iso(self.now), matcher=self.matcher)

        for row in all_rows:
            seen.record(row)
            seen.mark_seen(row.identity, iso(self.now))
        # D11: every posting fetched whose full record the private branch does
        # not hold yet. An ATS board returns every listed posting each run, so
        # one whose save failed is saved by the next run that still sees it.
        self.full_pending = [self.full[i] for i in sorted(self.full)
                             if not seen.full_saved(i)]
        public_seen, local_seen = seen.partition(is_publishable)
        public_seen.save(self.paths["seen"])
        local_seen.save(self.paths["local_seen"])

        per_board_drops = {}
        for d in drops:
            per_board_drops.setdefault(d["board_id"], {})
            per_board_drops[d["board_id"]][d["rule"]] = \
                per_board_drops[d["board_id"]].get(d["rule"], 0) + 1
        for log in self.board_logs:
            log["drops"] = per_board_drops.get(log["board"], {})
            # Postings, not records (ADR-0003's row of 2026-12-25).
            log["new"] = len({r.identity for r in new_rows if r.board_id == log["board"]})
            log["kept"] = len({r.identity for r in kept_rows if r.board_id == log["board"]})

        run_log = {
            "run_at": iso(self.now),
            # ADR-0063: the code that ran, so a drop can be recomputed under
            # the rules of its day.
            "commit": storage.code_commit(),
            "test_mode": self.test_mode,
            # The scheduled slot that started this run, or the dispatch's: what
            # src/health.py checks every slot against (his answer of 2026-12-23
            # on "every scheduled run happens"). Until then no run log said.
            "slot": self.slot,
            # Records fetched against postings stored, and repeats kept apart
            # for differing in more than their place, by the field that differs.
            "repeats": self.repeats,
            "boards": sorted(self.board_logs, key=lambda l: l["board"]),
            "totals": {
                "fetched": sum(l["fetched"] for l in self.board_logs),
                "new": len({r.identity for r in new_rows}),
                "kept": len({r.identity for r in kept_rows}),
                # Brief 13: admitted with no description, so no description
                # rule could judge them; the display flags each one.
                "kept_without_description": sum(1 for r in kept_rows if r.described is False),
                "written_raw": raw_written,
                "written_filtered": filtered_written,
                "backfilled": backfilled["written_public"] + backfilled["written_local"],
                "backfilled_public": backfilled["written_public"],
                "backfilled_local": backfilled["written_local"],
                "written_filtered_local": filtered_local,
                "drops": drop_counts(drops),
                "dedupe": dedupe_counts(group(all_rows)),
            },
            "requests": self.client.counters(),
            "stopped": self.stopped,
            "source_class": dict(self.source_class),
        }
        if gone_check is not None:
            run_log["gone_check"] = gone_check
        return run_log

    def exit_code(self):
        return EXIT_STOPPED_RESUMABLE if self.stopped else EXIT_OK


def summarise(run_log):
    """One line per board, including zeros, then the totals."""
    lines = ["run at %s%s" % (run_log["run_at"],
                              "  TEST MODE" if run_log["test_mode"] else "")]
    for b in run_log["boards"]:
        drops = ", ".join("%s=%d" % (k, v) for k, v in sorted(b["drops"].items()))
        agree = b.get("agreement")
        if agree:
            drops += ("  [agreement (ADR-0053): %s]" % agree["failure"] if agree.get("failure")
                      else "  [agreement (ADR-0053): of %d browse postings, %d returned by the "
                      "search, %d the location rule excludes too, %d newly waiting for a "
                      "later walk; %d waiting returned since, %d disagreements, %d still "
                      "waiting%s]"
                      % (agree["browse_read"], agree["returned_by_search"],
                         agree["rule_excludes"], agree["newly_waiting"],
                         agree["returned_since"], agree["disagreements"],
                         agree["still_waiting"],
                         ", %d given up past the age limit" % agree["gave_up"]
                         if agree.get("gave_up") else ""))
        lines.append("  %-34s %-12s fetched %4d  new %4d  kept %3d  %s%s"
                     % (b["board"], b["status"], b["fetched"], b["new"], b["kept"],
                        drops or "no drops",
                        "  [%s]" % b["detail"] if b["detail"] else ""))
    t = run_log["totals"]
    lines.append("  totals: fetched %d, new %d, kept %d (%d with no description), raw %s, "
                 "filtered %d (%d of them local only)"
                 % (t["fetched"], t["new"], t["kept"], t.get("kept_without_description", 0),
                    t["written_raw"], t["written_filtered"], t["written_filtered_local"]))
    # Its own line, never folded into the filtered count. A run writing 0 of
    # its own while the backfill writes 8 is a broken write path, and one
    # combined number would read as a healthy run.
    lines.append("  backfilled: %d (%d publishable, %d local only). ADR-0030"
                 % (t.get("backfilled", 0), t.get("backfilled_public", 0),
                    t.get("backfilled_local", 0)))
    lines.append("  drops by rule: %s" % t["drops"])
    lines.append("  dedupe: %s" % t["dedupe"])
    r = run_log["requests"]
    lines.append("  requests: %d of %d, by source %s, retries %d, failures %d"
                 % (r["requests_used"], r["budget"], r["by_source"],
                    r["retries"], r["failures"]))
    if run_log["stopped"]:
        lines.append("  STOPPED: %s. Unreached boards resume next run." % run_log["stopped"])
    p = run_log.get("projection")
    if p is not None:
        # Each stage on the line, because the display, the chain and the store
        # differ in count by design and only the stages show where.
        lines.append("  projection: read %s, admitted %s, groups %s, skipped by a store %s, "
                     "to send %s%s%s"
                     % (p.get("rows_read", "-"), p.get("rows_admitted", "-"),
                        p.get("groups", "-"), p.get("groups_skipped_by_store", "-"),
                        p.get("rows_to_send", "-"),
                        # The read-back: what `Jobs` already showed, and what it
                        # lacked or showed otherwise, so a field compared wrongly,
                        # which would re-send every row every run, shows at once.
                        "; Jobs held %s, unchanged %s, new %s, changed %s"
                        % (p["rows_in_base"], p.get("rows_unchanged"), p.get("rows_new"),
                           p.get("rows_changed")) if "rows_in_base" in p else "",
                        "  [%s]" % p["mode"] if p.get("mode") else ""))
    h = run_log.get(HEALTH_LOG_KEY)
    if h is not None and "pending" in h:
        lines.append("  health: %d row(s) pending, %s%s"
                     % (h["pending"], "%d sent" % len(h.get("sent") or [])
                        if not h.get("skipped") else h["skipped"],
                        "  FAILED: %s" % h["failure"] if h.get("failure") else ""))
    c = run_log.get("clearing")
    if c is not None:
        # What would surprise him, said on the line he reads: the copies that
        # leave with their rows, rows newer than the dry run that stay, and
        # where the aggregator rows he cannot see here are listed.
        extra = []
        if c.get("leaving_without_the_tool"):
            extra.append("%d of them already on their way out without it"
                         % c["leaving_without_the_tool"])
        if c.get("classified"):
            extra.append("classified among them %s, a rejection copy leaving with its row"
                         % c["classified"])
        if c.get("not_in_the_dry_run"):
            extra.append("%d past the threshold since the dry run, left"
                         % c["not_in_the_dry_run"])
        if c.get("aggregator_listed_privately") is not None:
            extra.append("%d aggregator row(s) listed in the private store's %s"
                         % (c["aggregator_listed_privately"], clearing.DRY_RUN_PATH))
        if c.get("aggregator_not_listed"):
            extra.append("%d aggregator row(s) not listed, the private store being "
                         "unavailable, so a confirm leaves them" % c["aggregator_not_listed"])
        written_before = sum((c.get("stored_written") or {}).values())
        if c.get("failure") and written_before:
            extra.append("%d row(s) stored before it failed, which the next sweep removes; "
                         "confirm again to finish the rest" % written_before)
        lines.append("  clearing (ADR-0055): %s older than %s days on its %s, %s%s%s%s" % (
            c.get("table"), c.get("older_than_days"), c.get("measured_on", "date"),
            "confirmed" if c.get("confirmed") else "dry run",
            ": would remove %s (%s unreviewed), published %s to %s; written %s, Delete set on %s"
            % (c.get("would_remove", "-"), c.get("unreviewed", "-"),
               c.get("oldest_published") or "-", c.get("newest_published") or "-",
               c.get("written", 0), c.get("marked_delete", 0))
            if c.get("would_remove") is not None else "",
            "; " + "; ".join(extra) if extra else "",
            "  FAILED: %s" % c["failure"] if c.get("failure") else ""))
    sw = run_log.get("sweep")
    if sw is not None:
        lines.append("  sweep: %s%s" % (
            sw.get("mode") or "%s, %d call(s), copied %s, deleted from Jobs %s, Closed marked %s, "
            "waiting for the store %s" % ("daily" if sw.get("daily") else "copy only",
                                          sw.get("calls_used", 0), sw.get("copied", {}),
                                          sw.get("deleted_from_jobs", 0),
                                          sw.get("closed_marked", 0),
                                          sw.get("waiting_for_the_store", 0)),
            "  FAILED: %s" % sw["failure"] if sw.get("failure") else ""))
    b = run_log.get("budget")
    if b is not None and b.get("failure"):
        lines.append("  airtable month to date: could not be counted: %s" % b["failure"])
    elif b is not None:
        lines.append("  airtable month to date: %d of %d%s" % (
            b["month_to_date"], b["allowance"],
            "  WARNING: %s" % b["warning"] if b.get("warning") else ""))
    a = run_log.get(RUN_LOG_KEY)
    if a is not None:
        lines.append("  airtable: %d call(s), %d row(s) sent%s"
                     % (a.get("calls_used", 0), a.get("rows_sent", 0),
                        "  FAILED: %s" % a["failure"] if a.get("failure") else ""))
    ps = run_log.get("private_store")
    if ps is not None:
        lines.append("  private store (%s): %d file(s) restored, %s%s"
                     % (ps.get("branch"), ps.get("restored", 0),
                        {True: "pushed", False: "nothing changed"}.get(ps.get("pushed"),
                                                                       "not pushed"),
                        "  FAILED: %s" % ps["failure"] if ps.get("failure") else ""))
    at = run_log.get("attention") or {}
    if at.get("failed_in_a_row"):
        lines.append("  attention: failed %d run(s) in a row%s"
                     % (at["failed_in_a_row"], ", the run will be marked failed"
                        if at.get("escalate") else ""))
    return "\n".join(lines)


def files_to_commit(run_log, paths, log_path, test_mode):
    """What goes to the data branch.

    **An aggregator's raw file never does.** ADR-0020: two feeds prohibit
    redistribution and a branch inherits its repository's visibility, so those
    rows stay in a local directory, which ADR-0047 pushes to a private
    repository instead. This is the last gate before a push, and
    it selects by source class rather than by filename, because a filename
    convention is one rename away from leaking.

    **Nor does any record of theirs inside a shared file.** Selecting files was
    not enough: until 2026-09-17 the filtered layer and seen store were single
    files holding every source, offered here unconditionally. The first GitHub
    run kept 18 Himalayas rows and saw 500 Himalayas postings, and only its
    failure to commit kept them off the public branch; a local simulation of
    the same workflow steps, given an identity, pushed them. So every record
    file offered is read and refused if it holds a record whose source may not
    be published. The run writes them split; this is the check that the split
    held, including for files written before it existed."""
    files = {}
    for source in sorted(run_log["totals"]["written_raw"]):
        if not is_publishable(source):
            continue
        path = storage.raw_path(source, test_mode, "ats")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                files[storage.branch_path(path, test_mode)] = f.read()
    for path in (paths["filtered"], paths["seen"], paths["facts"], log_path):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                files[storage.branch_path(path, test_mode)] = f.read()
    # ADR-0050: the sweep's public outcome stores. The guard below reads each
    # record's source, so an aggregator's outcome can no more reach the
    # branch than its row can.
    if os.path.isdir(paths["outcomes_dir"]):
        for name in sorted(os.listdir(paths["outcomes_dir"])):
            if name.endswith(".json"):
                path = "%s/%s" % (paths["outcomes_dir"], name)
                with open(path, encoding="utf-8") as f:
                    files[storage.branch_path(path, test_mode)] = f.read()
    for committed_path, text in sorted(files.items()):
        if committed_path.startswith(storage.RUNLOG_DIR + "/"):
            continue
        records = loads(text)
        # The facts overlay holds its records under a key beside the
        # fingerprint they were read under (src/facts.py).
        if isinstance(records, dict) and isinstance(records.get("records"), list):
            records = records["records"]
        entries = records.values() if isinstance(records, dict) else records
        refused = sorted({str(e.get("source")) for e in entries
                          if not is_publishable(e.get("source"))})
        if refused:
            raise storage.StorageError(
                "refusing to commit %s: it holds records from %s, which ADR-0020 "
                "keeps off the data branch" % (committed_path, ", ".join(refused)))
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description="One fetch run.")
    parser.add_argument("--test-mode", action="store_true",
                        help="write to alternate files, leaving production data alone")
    parser.add_argument("--budget", type=int, default=None,
                        help="override the per-run request ceiling (ADR-0028)")
    parser.add_argument("--no-commit", action="store_true",
                        help="write files but do not commit to the data branch")
    args = parser.parse_args(argv)

    # Local runs read their secrets from .env; anything already set wins, so
    # a runner is unaffected. Names are counted, never printed with values.
    loaded = envfile.load()
    if loaded:
        print("environment: %d name(s) loaded from .env" % len(loaded))

    test_mode = args.test_mode or os.environ.get("TEST_MODE") == "1"

    # ADR-0055's tool, asked for by a dispatch's inputs and by nothing else.
    # Read now, so a malformed request is known before anything is fetched;
    # it is refused by name in the run log and the fetch goes on.
    try:
        clear_request = clearing.request_from(os.environ.get("CLEAR_TABLE"),
                                              os.environ.get("CLEAR_DAYS"),
                                              os.environ.get("CLEAR_CONFIRM") == "1")
        clear_refused = None
    except clearing.ClearingError as e:
        clear_request, clear_refused = None, str(e)

    try:
        boards = load_boards()
        matcher = TitleMatcher()
        sweep_config = load_sweep_config()
    except (ConfigError, FilterError) as e:
        print("could not start: %s" % e, file=sys.stderr)
        return EXIT_CANNOT_START

    # A run that commits starts from the branch, so that it appends to what is
    # stored rather than to whatever this machine happens to hold. A no-commit
    # run is exploratory and chains from the local files, as it always has.
    branch = storage.data_branch(test_mode)
    if not args.no_commit:
        try:
            restored = storage.restore_from_branch(test_mode)
        except Exception as e:
            print("could not start: reading state from the %s branch failed: %s"
                  % (branch, e), file=sys.stderr)
            return EXIT_CANNOT_START
        print("state: %s" % ("%d file(s) restored from the %s branch" % (len(restored), branch)
                             if restored else "no %s branch, starting from local files" % branch))

    # ADR-0047. After the public restore, which can stop the run, and before
    # any fetch. A failure here does not stop the run: D6 keeps the public
    # fetch and exits 2.
    store, private_block = (None, None)
    if not args.no_commit:
        store, private_block = open_private_store(storage.layout(test_mode), test_mode)

    client = HttpClient(**({"budget": args.budget} if args.budget else {}))
    # The workflow names the slot from the cron that fired it. Anything else,
    # a dispatch or a local run, is not a slot and polls every board.
    slot = os.environ.get("RUN_SLOT") or None
    # A failed restore and a failed push differ: only the first leaves the
    # private outcome stores unknown, so only the first stops the projection.
    restore_failure = private_block and private_block["failure"]
    # The re-read needs the private store, where the saved postings are, and
    # comes before anything is judged.
    facts_block = None
    if store is not None and not restore_failure:
        facts_block = reread_facts(store, storage.layout(test_mode), boards)
    run = Run(boards, client, test_mode=test_mode, matcher=matcher, slot=slot,
              private_unavailable=restore_failure)
    try:
        run_log = run.execute()
        if facts_block is not None:
            run_log["facts"] = facts_block
    except Exception:
        if store is not None:
            store.close()
        traceback.print_exc()
        print("could not complete the run: the exception above was raised before "
              "anything was committed", file=sys.stderr)
        return EXIT_CANNOT_START

    # The data first: the aggregator files go to the private store before
    # anything is sent to the display. Never raises. The full postings (D11)
    # go before them, so both seen stores record what was saved.
    if private_block is not None:
        save_full_postings(run, store, private_block, run_log["run_at"])
        save_private_store(store, private_block, run.paths, run_log["run_at"])
        run_log["private_store"] = private_block
    private_failure = private_block and private_block["failure"]

    # After the files are written, before the run log is: the log records the
    # outcome. Never raises; a failure is recorded and the run still commits.
    try:
        closure = closure_for(run, boards, test_mode, args.no_commit, run_log, sweep_config)
        retired = retired_by(closure, sweep_config, run.now)
    except Exception as e:
        closure, retired = None, None
        run_log["closure_failure"] = redact_secrets("%s: %s" % (type(e).__name__, e))
    run_log["projection"], run_log[RUN_LOG_KEY], projection_failure, jobs_written = \
        project_display(run, args.no_commit, test_mode, restore_failure, retired=retired,
                        slot=slot)

    # ADR-0050's sweep, after the projection, on `Jobs` as the projection
    # read and then wrote it, so a row it just sent is swept with the rest.
    # Its aggregator outcomes need the private store to have been restored
    # and written this run.
    #
    # The month's calls: the projection's count when it reached the base,
    # read again otherwise. A count that cannot be read must never cost the
    # fetch, so it is caught here like every other display failure (the
    # audit of 2026-09-25, F3); the sweep is then skipped, since its budget
    # guard would be blind, and the run says why.
    by_branch, count_failure = {}, None
    if not args.no_commit:
        by_branch = (run_log[RUN_LOG_KEY] or {}).get("month_to_date_by_branch")
        if by_branch is None:
            try:
                by_branch = month_so_far(iso(run.now), test_mode)
            except Exception as e:
                by_branch = {}
                count_failure = redact_secrets("%s: %s" % (type(e).__name__, e))
    if count_failure is not None:
        run_log["sweep"] = {"calls_used": 0, "failure": "the month's Airtable calls could not "
                            "be counted, so the sweep did not run: %s" % count_failure}
    else:
        run_log["sweep"] = sweep_display(
            run, args.no_commit, test_mode, slot,
            private_ok=bool(store is not None and not (private_block and private_block["failure"])),
            closure=closure, config=sweep_config,
            used_before=sum(by_branch.values())
            + int((run_log[RUN_LOG_KEY] or {}).get("calls_used") or 0),
            closure_failure=run_log.get("closure_failure") if closure is None else None,
            jobs=jobs_written)
    sweep_failure = run_log["sweep"].get("failure")
    if clear_refused is not None:
        run_log["clearing"] = {"failure": "refused: %s" % clear_refused}
    elif clear_request is not None and count_failure is not None:
        run_log["clearing"] = {"table": clear_request[0], "failure": "the month's Airtable calls "
                               "could not be counted, so nothing was cleared"}
    elif clear_request is not None:
        run_log["clearing"] = clear_display(
            run, args.no_commit, test_mode, clear_request,
            private_ok=bool(store is not None and not (private_block and private_block["failure"])),
            used_before=sum(by_branch.values())
            + int((run_log[RUN_LOG_KEY] or {}).get("calls_used") or 0)
            + int(run_log["sweep"].get("calls_used") or 0),
            config=sweep_config)
    clearing_failure = (run_log.get("clearing") or {}).get("failure")
    if private_block is not None and store is not None and not private_block["failure"]:
        # The second push: the aggregator outcomes the sweep just wrote.
        save_private_store(store, private_block, run.paths, run_log["run_at"],
                           key="outcomes_pushed")
        private_failure = private_block["failure"]
    if store is not None:
        store.close()
    # D3: the base's records, counted before the health rows are written so
    # a warning goes out with them.
    if not args.no_commit and count_failure is None:
        run_log["records"] = count_records(run_log, test_mode, sweep_config)
    # Last of the writes to Airtable, so every failure of this run is known.
    if count_failure is None:
        run_log[HEALTH_LOG_KEY] = write_health(
            run_log, args.no_commit, test_mode, run.now,
            used_before=sum(by_branch.values())
            + sum(int((run_log.get(k) or {}).get("calls_used") or 0)
                  for k in CALL_LOG_KEYS if k != HEALTH_LOG_KEY))
    if "records" in run_log:
        add_sent_health_rows(run_log["records"], run_log.get(HEALTH_LOG_KEY))
        if run_log["records"].get("warning"):
            print("::warning::%s" % run_log["records"]["warning"])
    if not args.no_commit and count_failure is not None:
        run_log["budget"] = {"month_to_date": None, "warning": None, "failure": count_failure}
    elif not args.no_commit:
        run_log["budget"] = budget_line(run_log, by_branch, sweep_config, run.now)
        if run_log["budget"]["warning"]:
            # A workflow annotation, and it stays in the committed log.
            print("::warning::%s" % run_log["budget"]["warning"])
    run_log["attention"] = attention(run_log, test_mode, args.no_commit)

    print(summarise(run_log))

    stage = "writing the run log"
    try:
        stamp = run_log["run_at"].replace(":", "").replace("-", "")
        log_path = "%s/%s.json" % (run.paths["runlog_dir"], stamp)
        storage.write_atomic(log_path, dumps(run_log))

        if not args.no_commit:
            stage = "committing to the %s branch" % branch
            files = files_to_commit(run_log, run.paths, log_path, test_mode)
            sha = storage.commit_files(files, "run %s" % run_log["run_at"], branch=branch)
            print("  %s branch: %s" % (branch, sha or "nothing changed, no commit"))
    except Exception:
        traceback.print_exc()
        print("the fetch completed and its files are written locally, but %s "
              "failed, so nothing was committed" % stage, file=sys.stderr)
        return EXIT_CANNOT_START

    if run_log["attention"]["escalate"]:
        # Only after the commit: the workflow pushes, then fails the run.
        tell_the_workflow("escalate", "true")
        why = ("the private store failed" if private_store_failed(run_log) else
               "the display has failed on %d runs in a row"
               % run_log["attention"]["failed_in_a_row"])
        print("%s; this run is committed and the workflow will mark it failed after "
              "pushing, so it can be fixed" % why, file=sys.stderr)
    if private_failure:
        print("the private store could not be restored or written, or the full postings "
              "could not be saved; the public fetch is stored and the next run tries "
              "again: %s" % private_failure,
              file=sys.stderr)
    if projection_failure:
        print("the projection to Airtable failed; the fetch is stored and the next run "
              "re-projects: %s" % projection_failure, file=sys.stderr)
    if sweep_failure:
        print("the sweep failed; nothing it had not verified was deleted, and the next "
              "run sweeps again: %s" % sweep_failure, file=sys.stderr)
    if clearing_failure:
        print("the clearing tool did not clear: %s" % clearing_failure, file=sys.stderr)
    if private_failure or projection_failure or sweep_failure or clearing_failure:
        return EXIT_STOPPED_RESUMABLE
    return run.exit_code()


if __name__ == "__main__":
    sys.exit(main())
