"""Two jobs that are easy to confuse, kept apart here.

**Delta detection.** Which rows the raw layer has never recorded, by identity.
ADR-0003 appends only records not previously seen and never rewrites one, so
this is what decides an append.

**Collapsing duplicates.** One job posted to several cities arrives as several
postings with different identities. ADR-0001's key is employer plus title plus
publication date, with the title normalised first per ADR-0027. Twenty to
thirty percent of harvested rows are this, and on Speechify it is ninety-nine:
1086 postings are 8 roles.

The raw layer keeps every posting, because ADR-0001 stores everything fetched
and a collapse is an interpretation. Only the display side sees groups.

Group membership is deterministic. The representative is the earliest by
publication date, then the lowest identity, so two runs over the same data
choose the same row and a diff of the filtered layer means a change.
"""

from dataclasses import dataclass, field
from datetime import date

from .normalise import dedupe_key, fold

# ADR-0037's display groups, widened by his "yes measure" of 2026-12-29: the
# same role served by two sources a day or two apart (G2i's postings on
# Startup.jobs, then on Himalayas two days later) is one display row. Groups of
# different sources join when they share the folded employer and normalised
# title and their publication dates are at most this many days apart, and a
# joined group holds at most one group a source, so a re-post on one source
# stays its own row (his rule of 2026-10-27: a re-post is a new opportunity).
# Measured 2026-12-30 over 773 kept rows: 1 day joins 1 pair, 3 days 18 and
# 7 days 20, none joining postings he judged differently, nor two roles.
TWIN_DAYS = 3


@dataclass
class Group:
    key: str
    representative: object
    members: list = field(default_factory=list)

    @property
    def locations(self):
        """Every location the role was posted to, sorted so the value is
        stable across runs."""
        return sorted({m.location for m in self.members if m.location})

    @property
    def size(self):
        return len(self.members)


def split_new(rows, seen_identities):
    """(new, already_seen). ADR-0003: only the new ones are appended."""
    seen = set(seen_identities or ())
    new, existing = [], []
    for row in rows:
        (existing if row.identity in seen else new).append(row)
    return new, existing


def _rank(row):
    # Earliest publication first, then identity, so the choice never depends
    # on the order boards happened to answer in.
    return (row.published_at or "", row.identity)


def group(rows):
    """Collapse rows sharing a deduplication key."""
    buckets = {}
    for row in rows:
        buckets.setdefault(dedupe_key(row), []).append(row)

    groups = []
    for key in sorted(buckets):
        members = sorted(buckets[key], key=_rank)
        groups.append(Group(key=key, representative=members[0], members=members))
    return sorted(join_twins(groups), key=lambda g: g.key)


def _sources(groups):
    return {m.source for g in groups for m in g.members}


def _day(row):
    return date.fromisoformat(row.published_at[:10])


def join_twins(groups, days=TWIN_DAYS):
    """Join groups of different sources that are one role: same folded
    employer and normalised title, published at most `days` apart. A group
    with no employer or no publication date is never joined, and a joined
    group holds one group a source. Deterministic: groups are taken in
    publication order, then by key."""
    out, by_role = [], {}
    for g in groups:
        rep = g.representative
        if not rep.employer or not rep.published_at:
            out.append(g)
            continue
        by_role.setdefault((fold(rep.employer), fold(rep.title_normalised)), []).append(g)
    for gs in by_role.values():
        clusters = []
        for g in sorted(gs, key=lambda g: (g.representative.published_at, g.key)):
            home = next((c for c in clusters
                         if not (_sources(c) & _sources([g]))
                         and any(abs((_day(h.representative) - _day(g.representative)).days) <= days
                                 for h in c)), None)
            if home is None:
                clusters.append([g])
            else:
                home.append(g)
        for c in clusters:
            if len(c) == 1:
                out.append(c[0])
                continue
            members = sorted((m for g in c for m in g.members), key=_rank)
            out.append(Group(key=c[0].key, representative=members[0], members=members))
    return out


def counts(groups):
    """For the run log: how much the collapse actually did."""
    postings = sum(g.size for g in groups)
    return {
        "postings": postings,
        "groups": len(groups),
        "collapsed": postings - len(groups),
        "largest_group": max((g.size for g in groups), default=0),
    }
