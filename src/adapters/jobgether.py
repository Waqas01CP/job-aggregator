"""Jobgether, through its documented job-search endpoint. Brief 22, item 9,
research 0007's table C: the one aggregator the seat found worth a build,
measured 2026-12-23 (Pakistan, 30 days: 247 postings, 24 kept read fresh);
the operator's yes of 2026-12-23 to build the sources the seat proposed.

**Endpoint:** jobgether.com/astroapi/ai/jobs.json, the path its robots rules
allow by name ("Allow: /astroapi/ai/jobs.json"). Its docs say it is
"Intended for AI agents/assistants answering user job-search queries"; no
terms page was found on 2026-12-23, so under the operator's access rule of
2026-12-22 it is allowed, recorded as no terms found.

**One request a run:** the 25 newest offers for the board's location, posted
within the last 7 days (the age rule's week), newest first. About 8 a day were
posted for Pakistan in the 30 days measured, so a run twice a day reads well
inside its page; a burst past 25 in half a day would leave the rest unread,
and the run log's count shows it.

**No description:** its offers carry none, so the description's rules see
nothing and the display marks the row `No description`. Each row links to the
offer's page on Jobgether and names Jobgether as its board. An aggregator, so
its rows keep to the private store.

Fields, measured over the 247 offers for Pakistan of 2026-11-23 to 12-23:

  identity     `id`
  title        `title`
  employer     `company`
  link         `url`, the offer's page on Jobgether
  publication  `postedAt`, ISO 8601, UTC, "the date shown on the offer page"
  place        `location`, regions and countries joined, as written
"""

from datetime import datetime

from .base import AdapterError, ParseResult, Posting, require_absolute

PLATFORM = "jobgether"
BASE = "https://jobgether.com/astroapi/ai/jobs.json?locations=%s&postedWithin=7&sort=date&limit=25"
PUBLISHED_FIELD = "postedAt"

# ADR-0018: what parse() reads, and nothing else.
CONSUMED_RESPONSE = ("jobs",)
POSTINGS_AT = "jobs"
CONSUMED = ("id", "title", "company", "url", "location", PUBLISHED_FIELD)


def url_for(board):
    return BASE % board.slug


def _when(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def served(payload):
    """The items the feed sent, for the window check (Brief 25, item 3)."""
    jobs = payload.get("jobs") if isinstance(payload, dict) else None
    return len(jobs) if isinstance(jobs, list) else 0


def parse(payload, board):
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise AdapterError("%s: expected 'jobs', got %s" % (board.board_id, type(payload).__name__))
    result = ParseResult()
    for entry in payload["jobs"]:
        if not isinstance(entry, dict):
            result.problem(None, "job is %s, not an object" % type(entry).__name__)
            continue
        external_id = str(entry.get("id") or "").strip()
        if not external_id:
            result.problem(None, "no id")
            continue
        url = entry.get("url")
        if not require_absolute(url):
            result.problem(external_id, "url missing or not absolute: %r" % (url,))
            continue
        title = " ".join(str(entry.get("title") or "").split())
        if not title:
            result.problem(external_id, "no title")
            continue
        when = _when(entry.get(PUBLISHED_FIELD))
        if when is None or when.tzinfo is None:
            result.problem(external_id, "%s missing or not a dated time: %r"
                           % (PUBLISHED_FIELD, entry.get(PUBLISHED_FIELD)))
            continue
        employer = " ".join(str(entry.get("company") or "").split()) or None
        result.postings.append(Posting(
            external_id=external_id,
            title=title,
            url=url,
            published_at=when,
            published_field=PUBLISHED_FIELD,
            published_raw=entry.get(PUBLISHED_FIELD),
            source=PLATFORM,
            board_id=board.board_id,
            employer=employer,
            employer_provenance="payload" if employer else None,
            url_provenance="payload",
            location=" ".join(str(entry.get("location") or "").split()) or None,
            description=(),
            raw=entry,
        ))
    return result
