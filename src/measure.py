"""ADR-0065's measure of the filter: the part the suite holds.

The two rejection tables measure the filter only when each mark is read
against the rules it is measured by. A posting the rules drop counts as
poor filtering, whatever finer ground he turned it down on; one within every
rule keeps his mark, and a poor-filtering mark made for its experience while
the posting is within today's line for its reader leaves the measure, since
the line has moved and the mark was made under the older one.

**A measure never rewrites a mark** (ADR-0065, ADR-0043, ADR-0003): it reads
the stores and returns its report, and the caller writes only that. His
principle for every measure, 2026-12-25: "having 100 jobs with 30 wrong is
better than having 50 jobs with 10 wrong as you can see where i have more
jobs", so the report gives how many postings were shown and how many he
accepted beside the shares, and names every accepted posting the rules drop.

`tools/filter_measure.py`, local, kept out of git, adds the runs, the
sources and the old commit's rules around this.
"""
import collections
import dataclasses
import json
import os
from datetime import datetime, timezone

from src.filters import apply_chain
from src.normalise import Row

# The stores' tables, as ADR-0043 names them, and the class each mark counts in.
MARKED = collections.OrderedDict([("accepted", "accepted"),
                                  ("rejected_not_a_fit", "not_a_fit"),
                                  ("rejected_poor_filtering", "poor_filtering")])
OTHER_TABLES = ("gone", "removed_unreviewed")
# Poor filtering's reasons read by the measure, as `config/sweep.json` offers
# them. A duplicate is counted on a line of its own (ADR-0065); an experience
# mark on a posting within the line of the day leaves the measure.
DUPLICATE = "duplicate"
EXPERIENCE = "experience level"


def judge(row, table, reason, **chain):
    """One classified posting under the rules `chain` gives apply_chain:
    (class, rule). Judged as of its first sight, as the run judged it, since
    expiry and age read the date. A rule dropping what he accepted is a loss,
    named by the report, and his acceptance stands."""
    fresh = dataclasses.replace(row, ordering_date=row.first_seen)
    _, drops = apply_chain([fresh], row.first_seen, **chain)
    rule = drops[0]["rule"] if drops else None
    if table == "accepted":
        return "accepted", rule
    if table == "rejected_poor_filtering" and reason == DUPLICATE:
        return "duplicate", rule
    if rule:
        return "poor_filtering", rule
    if table == "rejected_poor_filtering" and reason == EXPERIENCE and row.stated_experience:
        return "left", None
    return MARKED[table], None


def measure(shown, marks, **chain):
    """The report over `shown` (Rows the display showed) and `marks`
    ({identity: (table, reason)}): counts, shares of the classified, the
    rules that drop marked rows, and the accepted postings they drop. Reads
    both and changes neither."""
    counts = collections.Counter()
    by_rule = collections.Counter()
    accepted_dropped = []
    for row in shown:
        table, reason = marks.get(row.identity, (None, None))
        if table not in MARKED:
            counts["unclassified" if table is None else table] += 1
            continue
        cls, rule = judge(row, table, reason, **chain)
        counts[cls] += 1
        if rule and cls == "poor_filtering":
            by_rule[rule] += 1
        if rule and cls == "accepted":
            accepted_dropped.append({"identity": row.identity, "title": row.title,
                                     "employer": row.employer, "rule": rule})
    measured = sum(counts[c] for c in MARKED.values())
    share = lambda c: round(counts[c] / measured, 3) if measured else None
    return collections.OrderedDict([
        ("shown", len(shown)),
        ("accepted", counts["accepted"]),
        ("measured", measured),
        ("counts", dict(counts)),
        ("shares_of_measured", {c: share(c) for c in MARKED.values()}),
        ("poor_filtering_by_rule", dict(by_rule)),
        ("accepted_the_rules_drop", accepted_dropped),
    ])


def _load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_marks(stores):
    """{identity: (table, reason)} from each store's outcomes, the latest
    record of an identity winning. Opens files for reading only."""
    out, when = {}, {}
    for base in stores:
        for table in tuple(MARKED) + OTHER_TABLES:
            for r in _load(os.path.join(base, "outcomes", "%s.json" % table)):
                at = r.get("classified_at") or r.get("swept_at") or ""
                if r["identity"] not in when or at >= when[r["identity"]]:
                    out[r["identity"]] = (table, r.get("reason") or r.get("stage"))
                    when[r["identity"]] = at
    return out


def utc(text):
    """An ISO time as a UTC datetime; "Z" and minutes-only forms included."""
    return datetime.fromisoformat(str(text).replace("Z", "+00:00")).astimezone(timezone.utc)


def read_shown(stores, start, end):
    """The filtered layers' rows first seen in [start, end), one per
    identity. Compared as times, since "00:00:00Z" sorts before "00:00Z"
    as text."""
    lo, hi = utc(start), utc(end)
    rows = {}
    for base in stores:
        for r in _load(os.path.join(base, "filtered.json")):
            if r.get("first_seen") and lo <= utc(r["first_seen"]) < hi:
                rows.setdefault(r["identity"], Row(**r))
    return list(rows.values())
