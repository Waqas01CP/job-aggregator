"""The pipeline's health, as rows the operator opens in Airtable's `Health`.

ADR-0036 deferred a contract finding's Airtable row until a writer existed,
and ADR-0059 requires it before version 1 is done, with every failure
reaching Airtable. The operator chose on 2026-10-07 one table for both,
"general health", "only if the cost is not a lot". So a row is written only
when something is wrong or new, never for a healthy run:

- **from the contract check:** each changed field, each change of ours it
  re-baselined, a board it could not reach, a platform whose check failed,
  and a platform's first baseline;
- **from a fetch run:** a board that failed, errored, could not be parsed or
  was not reached, a run stopped early, and a projection, sweep, private
  store, clearing tool, closure test or health write that failed; ADR-0053's
  agreement check finding a disagreement, or failing; and, once a month for
  a board, a walk the page cap stopped.

**The fetch run writes them all**, the contract check's included, from the
logs on the data branch. The contract workflow so holds no Airtable secret,
and every call is counted where the month's count already looks: a finding
reaches `Health` at the next fetch run, a few hours after its check.

**Each event is sent once.** Its key goes into the run log as sent, and a
later run sends only the events of the last week that no run has recorded:
one that failed to send, Airtable being the thing that failed, is sent by
the next run that reaches it. A row the operator deletes is not sent again.

**Nothing from a posting.** A row carries a platform, a board, a field name,
shapes and the failure text the run log already holds, which is public.
"""

from datetime import datetime, timedelta, timezone

from .projection import airtable_datetime

HEALTH_FIELDS = ("Key", "When", "Source", "Subject", "Status", "Detail")
KEY_FIELD = "Key"
# Where a run log keeps this step's counters and what it sent. The month's
# Airtable count sums its calls with the projection's and the sweep's.
LOG_KEY = "health"
# How far back an unsent event is still sent. A week of scheduled runs is
# fourteen chances.
WINDOW_DAYS = 7

CONTRACT = "contract check"
FETCH = "fetch run"
# A contract status that is a row. "unchanged" is the healthy case, and "no
# board configured" says nothing has gone wrong.
CONTRACT_ROWS = ("changed", "re-baselined", "unreachable", "check failed", "baseline")
# A board status that is a row; "ok" and "skipped" are not.
BOARD_ROWS = ("failed", "error", "unparseable", "not reached")
# The parts of a run whose failure is a row, as each run log names it.
RUN_PARTS = (("projection", lambda log: (log.get("airtable") or {}).get("failure")),
             ("sweep", lambda log: (log.get("sweep") or {}).get("failure")),
             ("private store", lambda log: (log.get("private_store") or {}).get("failure")),
             ("clearing tool", lambda log: (log.get("clearing") or {}).get("failure")),
             ("closure test", lambda log: log.get("closure_failure")),
             ("health", lambda log: (log.get(LOG_KEY) or {}).get("failure")))


def row(when, source, subject, status, detail, key):
    return {"Key": key, "When": airtable_datetime(when), "Source": source,
            "Subject": subject, "Status": status, "Detail": detail or None}


def shape(value):
    if isinstance(value, dict):
        return ", ".join("%s %s" % (k, value[k]) for k in sorted(value))
    return str(value)


def contract_events(log):
    """The rows one contract check's log holds."""
    when = log.get("run_at")
    out = []
    for platform, entry in sorted((log.get("platforms") or {}).items()):
        status = entry.get("status")
        if status not in CONTRACT_ROWS:
            continue
        changes = entry.get("changes") or []
        if status in ("changed", "re-baselined") and changes:
            for c in changes:
                field = "%s.%s" % (c.get("in"), c.get("field"))
                detail = "%s field %s: was %s; now %s" % (c.get("in"), c.get("field"),
                                                          shape(c.get("was")), shape(c.get("now")))
                if c.get("ours"):
                    detail += "; ours, %s" % c["ours"]
                out.append(row(when, CONTRACT, platform,
                               "re-baselined" if c.get("ours") else "changed", detail,
                               "contract %s %s %s" % (when, platform, field)))
        else:
            out.append(row(when, CONTRACT, platform, status,
                           entry.get("detail") or entry.get("board"),
                           "contract %s %s" % (when, platform)))
    return out


def run_events(log):
    """The rows one fetch run's log holds."""
    when = log.get("run_at")
    out = []
    for board in log.get("boards") or []:
        if board.get("status") in BOARD_ROWS:
            out.append(row(when, FETCH, board.get("board"), board["status"], board.get("detail"),
                           "run %s %s" % (when, board.get("board"))))
        # The fifth audit's F3: twelve disagreements from 10-21 to 11-02 were
        # workflow warnings only, while the session logs called those runs
        # clean. ADR-0053's check stands in for ADR-0005's observability, so
        # its findings reach the table he reads. Counts only: the private
        # store names the postings.
        agreement = board.get("agreement")
        if isinstance(agreement, dict) and agreement.get("disagreements"):
            out.append(row(when, FETCH, board.get("board"), "disagreement",
                           "ADR-0053: %d posting(s) the location rule would admit were still not "
                           "returned by the search, a day after browse listed them; the private "
                           "store's agreement file names them" % agreement["disagreements"],
                           "run %s %s agreement" % (when, board.get("board"))))
        elif isinstance(agreement, dict) and agreement.get("failure"):
            out.append(row(when, FETCH, board.get("board"), "agreement check failed",
                           agreement["failure"],
                           "run %s %s agreement" % (when, board.get("board"))))
        # F1: what the cap left is read on from by the next walk, so one row
        # a month says it happened, not one a morning through a week's batch.
        if board.get("capped"):
            out.append(row(when, FETCH, board.get("board"), "capped",
                           "the walk reached its page cap before its stop mark or the age limit; "
                           "the next walk reads on from where it stopped",
                           "capped %s %s" % (board.get("board"), str(when)[:7])))
    if log.get("stopped"):
        out.append(row(when, FETCH, "fetch", "stopped", log["stopped"], "run %s fetch" % when))
    for part, failure in RUN_PARTS:
        text = failure(log)
        if text:
            out.append(row(when, FETCH, part, "failed", text, "run %s %s" % (when, part)))
    # D3: the base near Airtable's 1,000 records. One row a month, keyed by
    # the month, so a count past the line each morning costs one call, once.
    warning = (log.get("records") or {}).get("warning")
    if warning:
        out.append(row(when, FETCH, "records", "warning", warning,
                       "records %s" % str(when)[:7]))
    return out


# The fetch workflow's scheduled slots, `.github/workflows/fetch.yml`'s two
# crons and the RUN_SLOT names it gives them (a test holds the two together).
# Version 1.0.0's "every scheduled run happens", his answer of 2026-12-23:
# GitHub never started 2 of 286 slots from 2026-09-17 to 12-23 and started
# the rest a median 5.4 hours late, the worst 22.6; a slot with no run is
# made seen here.
SLOTS = (("morning", 0, 0), ("evening", 13, 0))
# A run belongs to the slot of its name at most this long before it; a slot
# with none by then never ran. Starts of up to 22.6 hours were measured.
SLOT_GRACE = timedelta(hours=24)
# The feeds that serve a fixed window, newest first, and its size: a run that
# reads a full window whose oldest posting is newer than the board's last
# good run may have missed postings between them. Measured on 196 run logs to
# 2026-12-23: never yet. Boards read whole, or walked to a mark, cannot. The
# size counts items sent, the adapter's `served`: Remote OK's 100 include its
# legal notice. We Work Remotely's feed is the newest ten of each category, so
# its total is a full window only when every category is full.
WINDOWS = {"hnjobs": 100, "remoteok": 100, "weworkremotely": 100, "jobgether": 25}


def _at(when):
    try:
        return datetime.fromisoformat(str(when).replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def slot_events(run_logs, now):
    """A row for each scheduled slot of the last week no run was started
    for, counted only from the first run that recorded its slot, so the logs
    of before cannot read as missed slots."""
    recorded = [(_at(log.get("run_at")), log.get("slot")) for log in run_logs
                if isinstance(log, dict) and "slot" in log and _at(log.get("run_at"))]
    if not recorded:
        return []
    since = max(min(at for at, _ in recorded), now - timedelta(days=WINDOW_DAYS))
    out = []
    day = since.replace(hour=0, minute=0, second=0, microsecond=0)
    while day <= now:
        for name, hour, minute in SLOTS:
            slot = day.replace(hour=hour, minute=minute)
            if slot < since or slot + SLOT_GRACE > now:
                continue
            if not any(s == name and slot <= at < slot + SLOT_GRACE for at, s in recorded):
                stamp = slot.strftime("%Y-%m-%dT%H:%MZ")
                out.append(row(stamp, FETCH, "schedule", "missed slot",
                               "no %s run was started for the slot of %s within %d hours; GitHub "
                               "starts scheduled runs best-effort, and the next run read on from "
                               "where the last left off" % (name, stamp,
                                                            SLOT_GRACE.total_seconds() // 3600),
                               "slot %s %s" % (stamp, name)))
        day += timedelta(days=1)
    return out


def window_events(run_logs):
    """A row for each run that read a fixed-window feed's whole window and
    found its oldest posting newer than the board's last good run: postings
    published between may never have been read."""
    out, last = [], {}
    logs = sorted((log for log in run_logs if isinstance(log, dict) and _at(log.get("run_at"))),
                  key=lambda log: _at(log["run_at"]))
    for log in logs:
        for board in log.get("boards") or []:
            if board.get("status") != "ok":
                continue
            name = board.get("board") or ""
            size = WINDOWS.get(name.split(":")[0])
            previous, oldest = last.get(name), _at(board.get("oldest_published"))
            # The items the feed sent (`served`, logged from 2026-12-26), not
            # the postings parsed: Remote OK's legal notice made a full window
            # parse to 99, so on 79 of 133 runs the check could not fire. A
            # log from before has only `fetched`.
            sent = board.get("served", board.get("fetched")) or 0
            if (size and previous and oldest and sent >= size
                    and oldest > previous):
                out.append(row(log["run_at"], FETCH, name, "window gap",
                               "the feed's whole window of %d items reached back only to %s, "
                               "after the board's last good run at %s: postings published "
                               "between may not have been read"
                               % (size, board.get("oldest_published"), previous.isoformat()),
                               "window %s %s" % (log["run_at"], name)))
            last[name] = _at(log["run_at"])
    return out


def sent_keys(run_logs):
    sent = set()
    for log in run_logs:
        sent.update((log.get(LOG_KEY) or {}).get("sent") or [])
    return sent


def pending(run_logs, contract_logs, now):
    """The rows of the last week that no run has recorded as sent, oldest
    first. `run_logs` include the current run's own."""
    since = now - timedelta(days=WINDOW_DAYS)
    sent = sent_keys(run_logs)
    rows, seen = [], set()
    for log, events in ([(log, run_events) for log in run_logs]
                        + [(log, contract_events) for log in contract_logs]):
        if not isinstance(log, dict) or not recent(log.get("run_at"), since):
            continue
        for r in events(log):
            if r[KEY_FIELD] not in sent and r[KEY_FIELD] not in seen:
                seen.add(r[KEY_FIELD])
                rows.append(r)
    # Across runs, not of one: a slot no run was started for, and a feed's
    # window that did not reach back to the run before.
    for r in slot_events(run_logs, now) + window_events(run_logs):
        if (r[KEY_FIELD] not in sent and r[KEY_FIELD] not in seen
                and recent(r["When"], since)):
            seen.add(r[KEY_FIELD])
            rows.append(r)
    rows.sort(key=lambda r: (r["When"] or "", r[KEY_FIELD]))
    return rows


def recent(when, since):
    try:
        at = datetime.fromisoformat(str(when).replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return False
    return at >= since
