"""ADR-0065's measure: how a mark is read against the rules it is measured
by, and that the measure only reads.

The limits are read from `config/eligibility.json`, so the rows sit just
over and just within whatever the operator's line is today."""
import copy
import dataclasses
import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timezone

from src.adapters.base import Posting
from src.config import Board, load_sweep_config
from src.filters import ELIGIBILITY, TitleMatcher
from src.measure import DUPLICATE, EXPERIENCE, judge, measure, read_marks, read_shown
from src.normalise import normalise

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
BOARD = Board(platform="greenhouse", slug="careem")
MATCHER = TitleMatcher()
LIMIT = ELIGIBILITY.max_years_experience
TECHNICAL = ELIGIBILITY.max_years_experience_technical
READER = ELIGIBILITY.technical_readers[0]


def row(identity, title="AI Engineer", years=None, who_reads=None):
    p = Posting(external_id=identity, title=title, url="https://x.test/%s" % identity,
                published_at=NOW, published_field="first_published", published_raw="x",
                source="greenhouse", board_id="greenhouse:careem", employer="Careem",
                employer_provenance="payload", location="Karachi", expires_at=None)
    r = normalise([p], BOARD, NOW)[0]
    return dataclasses.replace(r, identity=identity, stated_experience=years,
                               who_reads=who_reads)


class TestAMarkUnderTheRules(unittest.TestCase):
    """ADR-0065's first Confirmation, on the record's four made-up rows and
    the experience line's two sides for each reader."""

    def cls(self, r, table, reason):
        return judge(r, table, reason, matcher=MATCHER)

    def test_a_posting_past_its_readers_limit_is_poor_filtering_one_within_it_is_not(self):
        """Mutation: "a rule's drop keeps the finer mark"."""
        self.assertEqual(self.cls(row("over", years=[LIMIT + 1]), "rejected_not_a_fit", "stack"),
                         ("poor_filtering", "experience"))
        self.assertEqual(self.cls(row("within", years=[LIMIT]), "rejected_not_a_fit", "stack"),
                         ("not_a_fit", None))
        self.assertEqual(self.cls(row("founder", years=[TECHNICAL], who_reads=READER),
                                  "rejected_not_a_fit", "stack"), ("not_a_fit", None))
        self.assertEqual(self.cls(row("founder over", years=[TECHNICAL + 1], who_reads=READER),
                                  "rejected_not_a_fit", "stack"), ("poor_filtering", "experience"))

    def test_an_experience_mark_within_the_line_of_the_day_leaves_the_measure(self):
        """His mark of poor filtering for experience on a posting within
        today's line for its reader was made under an older line: it is not
        counted as poor filtering. With no figure read, the rule missed it,
        and the mark stands. Mutation: "an experience mark within the line
        counts as poor filtering"."""
        self.assertEqual(self.cls(row("loosened", years=[TECHNICAL], who_reads=READER),
                                  "rejected_poor_filtering", EXPERIENCE), ("left", None))
        self.assertEqual(self.cls(row("missed"), "rejected_poor_filtering", EXPERIENCE),
                         ("poor_filtering", None))

    def test_outside_his_field_and_a_sub_domain_keep_his_marks(self):
        """No rule classes a field (ADR-0065: until a field is a rule, such
        rows stay as he marked them)."""
        self.assertEqual(self.cls(row("outside"), "rejected_poor_filtering", "wrong title match"),
                         ("poor_filtering", None))
        self.assertEqual(self.cls(row("sub-domain", title="Computer Vision AI Engineer"),
                                  "rejected_not_a_fit", "stack"), ("not_a_fit", None))

    def test_a_duplicate_is_a_line_of_its_own(self):
        self.assertEqual(self.cls(row("dup"), "rejected_poor_filtering", DUPLICATE),
                         ("duplicate", None))

    def test_the_reasons_it_reads_are_his_poor_filtering_choices(self):
        """A reason renamed in `config/sweep.json` would silently stop the
        measure reading it."""
        choices = load_sweep_config().reason_choices["rejected-poor-filtering"]
        self.assertIn(DUPLICATE, choices)
        self.assertIn(EXPERIENCE, choices)


class TestTheReport(unittest.TestCase):
    """His principle: how many were shown and accepted, beside the shares,
    and every accepted posting a rule drops."""

    def test_counts_shares_and_the_accepted_a_rule_drops(self):
        """Mutation: "the report leaves out the accepted postings a rule drops"."""
        shown = [row("over", years=[LIMIT + 1]), row("within", years=[LIMIT]),
                 row("outside"), row("dup"), row("taken"), row("lost", years=[LIMIT + 1]),
                 row("open")]
        marks = {"over": ("rejected_not_a_fit", "stack"),
                 "within": ("rejected_not_a_fit", "stack"),
                 "outside": ("rejected_poor_filtering", "wrong title match"),
                 "dup": ("rejected_poor_filtering", DUPLICATE),
                 "taken": ("accepted", "applied"), "lost": ("accepted", "applied")}
        report = measure(shown, marks, matcher=MATCHER)
        self.assertEqual((report["shown"], report["accepted"], report["measured"]), (7, 2, 5))
        self.assertEqual(report["counts"], {"poor_filtering": 2, "not_a_fit": 1, "accepted": 2,
                                            "duplicate": 1, "unclassified": 1})
        self.assertEqual(report["shares_of_measured"],
                         {"accepted": 0.4, "not_a_fit": 0.2, "poor_filtering": 0.4})
        self.assertEqual(report["poor_filtering_by_rule"], {"experience": 1})
        self.assertEqual([d["identity"] for d in report["accepted_the_rules_drop"]], ["lost"])


class TestTheMeasureOnlyReads(unittest.TestCase):
    """ADR-0065's second Confirmation: it reads the stores and writes only
    its own report, which its caller writes."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        os.makedirs(os.path.join(self.root, "outcomes"))
        rows = [row("over", years=[LIMIT + 1]), row("within", years=[LIMIT])]
        self.write("filtered.json", [dataclasses.asdict(r) for r in rows])
        self.write("outcomes/rejected_not_a_fit.json",
                   [{"identity": "over", "reason": "stack", "classified_at": "2026-12-21T00:00:00Z"},
                    {"identity": "within", "reason": "stack",
                     "classified_at": "2026-12-21T00:00:00Z"}])

    def write(self, name, doc):
        with open(os.path.join(self.root, name), "w", encoding="utf-8") as f:
            json.dump(doc, f)

    def snapshot(self):
        out = {}
        for folder, _, files in os.walk(self.root):
            for name in files:
                path = os.path.join(folder, name)
                with open(path, "rb") as f:
                    out[path] = (f.read(), os.stat(path).st_mtime_ns)
        return out

    def test_it_reads_the_stores_and_rewrites_no_mark(self):
        """Mutation: "the measure writes its class over his mark"."""
        before = self.snapshot()
        marks = read_marks([self.root])
        held = copy.deepcopy(marks)
        shown = read_shown([self.root], "2026-12-01T00:00Z", "2027-01-01T00:00Z")
        report = measure(shown, marks, matcher=MATCHER)
        self.assertEqual(report["counts"], {"poor_filtering": 1, "not_a_fit": 1})
        self.assertEqual(marks, held)
        self.assertEqual(self.snapshot(), before)

    def test_a_window_reads_times_not_text(self):
        """"2026-12-20T12:00:00Z" sorts before "2026-12-20T12:00Z" as text."""
        self.assertEqual(len(read_shown([self.root], "2026-12-20T12:00Z", "2026-12-20T12:01Z")), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
