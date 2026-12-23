"""JazzHR, through each company's public XML job feed. Brief 22, item 9,
research 0007's table B: JazzHR the unbuilt platform with the most postings he
could take, Karachi employers on it (10Pearls, Enterprise64, VentureDive,
Digital Auxilius). The operator's yes of 2026-12-23 to build the sources the
seat proposed.

**Endpoint:** app.jazz.co/feeds/export/jobs/<company>, one request a run, XML,
the company's open postings, the feed JazzHR offers for job-board
syndication. Its robots rules disallow only `/cb` for every crawler. JazzHR's
own terms page did not resolve when read on 2026-12-23, and the career pages
carry no terms, so under the operator's access rule of 2026-12-22 (a source
whose terms and robots forbid nothing is allowed) it is allowed; recorded as
unread, not as read and silent.

**XML, not JSON,** fetched as text through the shared client and decoded
here, as Python.org's and We Work Remotely's are.

**The feed carries no publication date.** Each posting's `id` begins with a
timestamp, `job_YYYYMMDDhhmmss_...`, read here as the date; the posting pages
show no date to check it against, so its meaning is unconfirmed, as Lever's
`createdAt` is (`UNCONFIRMED_PUBLISHED` in `src/normalise.py`), and its time
zone is taken as UTC.

Fields, measured over 10Pearls' 33 postings of 2026-12-23:

  identity     `id`, unique, "job_<timestamp>_<code>"
  title        `title`
  employer     the feed's own `company`, else the board's alias
  link         `url`, the posting's page on applytojob.com
  publication  the timestamp in `id`, meaning unconfirmed
  place        `city`, `state` and `country` joined, as written
  description  `description`, HTML
  status       `status`; a posting not "Open" is left out and counted
"""

import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from .base import AdapterError, ParseResult, Posting, require_absolute

PLATFORM = "jazzhr"
BASE = "https://app.jazz.co/feeds/export/jobs/%s"
PUBLISHED_FIELD = "id"
PUBLISHED_MEANING_UNCONFIRMED = True
FIELDS = ("id", "status", "title", "url", "city", "state", "country", "description")

# ADR-0018: what parse() reads, and nothing else, of the decoded payload.
CONSUMED_RESPONSE = ("jobs", "company")
POSTINGS_AT = "jobs"
CONSUMED = ("id", "status", "title", "url", "city", "state", "country", "description")

_STAMP = re.compile(r"^job_(\d{14})_")


def url_for(board):
    return BASE % board.slug


def decode(text):
    """The feed's open and closed postings as objects, each field its text,
    with the feed's own company name; or raise."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise AdapterError("JazzHR's feed is not XML: %s" % e)
    if root.tag != "jobs":
        raise AdapterError("JazzHR's feed has no jobs element")
    return {"company": (root.findtext("company") or "").strip() or None,
            "jobs": [{name: job.findtext(name) for name in FIELDS} for job in root.findall("job")]}


def _text(value):
    return " ".join(html.unescape(str(value or "")).split())


def published(external_id):
    """The timestamp the id begins with, as UTC, or None."""
    m = _STAMP.match(str(external_id or ""))
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def parse(payload, board):
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise AdapterError("%s: expected the decoded feed's 'jobs', got %s"
                           % (board.board_id, type(payload).__name__))
    result = ParseResult()
    company = payload.get("company") or board.employer_alias
    for entry in payload["jobs"]:
        if not isinstance(entry, dict):
            result.problem(None, "job is %s, not an object" % type(entry).__name__)
            continue
        external_id = _text(entry.get("id"))
        if not external_id:
            result.problem(None, "no id")
            continue
        if _text(entry.get("status")).lower() != "open":
            result.problem(external_id, "status %r, not open" % (entry.get("status"),))
            continue
        url = _text(entry.get("url"))
        if not require_absolute(url):
            result.problem(external_id, "url missing or not absolute: %r" % (url,))
            continue
        title = _text(entry.get("title"))
        if not title:
            result.problem(external_id, "no title")
            continue
        when = published(external_id)
        if when is None:
            result.problem(external_id, "id carries no timestamp: %r" % (external_id,))
            continue
        parts = (_text(entry.get("city")), _text(entry.get("state")), _text(entry.get("country")))
        place = ", ".join(p for p in parts if p)
        description = entry.get("description")
        result.postings.append(Posting(
            external_id=external_id,
            title=title,
            url=url,
            published_at=when,
            published_field=PUBLISHED_FIELD,
            published_raw=external_id,
            source=PLATFORM,
            board_id=board.board_id,
            employer=company,
            employer_provenance=("payload" if payload.get("company") else
                                 "slug" if company else None),
            url_provenance="payload",
            location=place or None,
            description=(description,) if isinstance(description, str) and description.strip()
            else (),
            raw=entry,
        ))
    return result
