"""The filter chain, tested from the brief.

The brief's minimum case set is here in full: "Karachi, Sindh", "Karachi,
Punjab, Pakistan", a worldwide-remote posting, "Storage Engineer" which must
not match `rag`, and "Agentic Systems Engineer" which must match.
"""

import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.adapters.base import Posting
from src.config import Board
from src.filters import (ANNOTATION_VENDORS, FilterError, TitleMatcher,
                         apply_chain, compile_terms, drop_counts,
                         load_annotation_vendors, load_seniority_words,
                         load_title_pool, rule_annotation_vendor,
                         rule_expiry, rule_seniority)
from src.normalise import normalise

NOW = datetime(2026, 9, 16, 12, 0, tzinfo=timezone.utc)
NOW_ISO = "2026-09-16T12:00:00Z"
BOARD = Board(platform="greenhouse", slug="careem")
MATCHER = TitleMatcher()


def row(title="AI Engineer", employer="Careem", location="Karachi",
        expires_at=None, stated_experience=None):
    p = Posting(external_id="1", title=title, url="https://x.test/1",
                published_at=datetime(2026, 9, 10, tzinfo=timezone.utc),
                published_field="first_published", published_raw="x",
                source="greenhouse", board_id="greenhouse:careem",
                employer=employer, employer_provenance="payload",
                location=location, expires_at=expires_at)
    r = normalise([p], BOARD, NOW)[0]
    r.stated_experience = stated_experience
    return r


def keep(**kw):
    kept, drops = apply_chain([row(**kw)], NOW_ISO, matcher=MATCHER)
    return bool(kept), (drops[0] if drops else None)


class TestTitlePool(unittest.TestCase):
    def test_pool_has_a_hundred_and_sixteen_terms(self):
        """Version 5, 2026-12-26: the 79 of version 4 plus 37 DevOps and
        cloud terms. The measurement section after Known behaviour quotes 39
        terms in backticks, and none may be read as pool terms."""
        terms, exempt = load_title_pool()
        self.assertEqual(len(terms), 116, "the pool file says 116 terms")
        self.assertEqual(len(set(terms)), 116, "a term is listed twice")

    def test_devops_and_cloud_titles_are_admitted_as_software_engineering(self):
        """His "show as cost is small", 2026-12-26. Each family's word admits
        on its own or beside a role word; the pair must be adjacent, as every
        term is (ADR-0021), and an earlier term keeps its credit. Mutation:
        "DevOps titles are not admitted"."""
        for title, term in (("DevOps Engineer", "devops"), ("DevSecOps Engineer", "devsecops"),
                            ("Site Reliability Engineer", "site reliability"),
                            ("Sr. and Mid SRE", "sre"), ("Junior Platform Engineer", "platform engineer"),
                            ("Azure Cloud Architect", "cloud architect"),
                            ("Infrastructure Engineer", "infrastructure engineer"),
                            ("Python/DevOps Engineer", "devops")):
            with self.subTest(title=title):
                self.assertEqual(MATCHER.match(title), term)
                self.assertEqual(MATCHER.term_families.get(term), "Software engineering")
        for title in ("Security Engineer, Infrastructure", "Platform Marketing Manager",
                      "Cloud Sales Executive"):
            with self.subTest(title=title):
                self.assertIsNone(MATCHER.match(title))

    def test_forward_deployment_closes_the_gap_the_plural_rule_leaves(self):
        """On 2026-09-16 "Forward Deployment Engineer" was dropped while
        "Senior Forward Deployed Engineer" was kept: the plural suffix reaches
        only a term's final word, so `forward deployed` cannot produce it."""
        self.assertEqual(MATCHER.match("Forward Deployment Engineer"), "forward deployment")
        self.assertEqual(MATCHER.match("Senior Forward Deployed Engineer"), "forward deployed")
        self.assertIsNone(MATCHER.match("Deployment Engineer"))

    def test_exempt_single_tokens_are_read_from_the_file(self):
        _, exempt = load_title_pool()
        self.assertIn("agentic", exempt)
        self.assertIn("llm", exempt)
        self.assertNotIn("ai", exempt, "ADR-0021: `ai` never stands alone")
        self.assertNotIn("rag", exempt, "ADR-0021: `rag` never stands alone")

    def test_a_bare_single_token_term_is_refused(self):
        """A pool edit adding a bare token would silently widen the filter."""
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("## Terms\n\n`rag`\n\n## Known behaviour\n")
        try:
            with self.assertRaises(FilterError):
                load_title_pool(path)
        finally:
            os.unlink(path)


class TestTitleMatching(unittest.TestCase):
    def test_storage_engineer_does_not_match_rag(self):
        """The brief's case, and the reason ADR-0021 forbids raw substring
        matching: `rag` inside 'sto-rag-e'."""
        self.assertIsNone(MATCHER.match("Storage Engineer"))
        kept, drop = keep(title="Storage Engineer")
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "title")

    def test_word_boundaries_are_what_stop_rag_matching_storage(self):
        """The pool has no bare `rag`, so the case above passes even under
        substring matching. This tests the mechanism the brief is protecting:
        compile the term `rag` as the pool would if anyone added it, and
        confirm the boundary is what refuses "Storage Engineer"."""
        [(term, pattern)] = compile_terms(["rag"])
        self.assertIsNone(pattern.search("storage engineer"),
                          "substring matching would turn a Storage Engineer "
                          "into a RAG role")
        self.assertIsNotNone(pattern.search("rag engineer"))
        self.assertIsNotNone(pattern.search("rags engineer"))

    def test_boundaries_hold_for_every_term_in_the_real_pool(self):
        """No term may match inside a longer word."""
        for term, pattern in TitleMatcher().patterns:
            self.assertIsNone(pattern.search("x%sx" % term.replace(" ", "x")),
                              "term %r matched inside a word" % term)

    def test_agentic_systems_engineer_matches(self):
        """The brief's case. `agentic` is an exempt single token."""
        self.assertEqual(MATCHER.match("Agentic Systems Engineer"), "agentic")
        self.assertTrue(keep(title="Agentic Systems Engineer")[0])

    def test_plural_suffix_reaches_the_final_word(self):
        self.assertIsNotNone(MATCHER.match("Multi Agents Engineer"))

    def test_hyphens_and_slashes_normalise_before_matching(self):
        self.assertIsNotNone(MATCHER.match("AI-Agent Developer"))
        self.assertIsNotNone(MATCHER.match("AI/ML Specialist"))

    def test_an_unmatched_title_is_dropped_with_its_title_recorded(self):
        """The drop log is the only feedback signal for a missing term, so the
        title has to be in it."""
        kept, drop = keep(title="Chief Happiness Officer")
        self.assertFalse(kept)
        self.assertIn("Chief Happiness Officer", drop["title"])

    def test_a_match_names_the_term_that_admitted_it(self):
        kept, _ = apply_chain([row(title="Machine Learning Engineer")],
                              NOW_ISO, matcher=MATCHER)
        self.assertIn("machine learning", kept[0][1])


class TestTheHeaderPlace(unittest.TestCase):
    """ADR-0057's row of 2026-10-18, his "1. a.": on Hacker News, whose place
    is free text in a post's first line, the line's parts no place rule can
    name are left out, and a post on site or hybrid with no remote option in
    a place the rule cannot name is closed. For that source alone."""

    def hn(self, header):
        from src.adapters import hackernews
        from tests.test_adapters import HN_BOARD, cassette, hn_post
        thread = dict(cassette("hackernews-whoishiring.json"), children=[hn_post(header)])
        [p] = hackernews.parse(thread, HN_BOARD).postings
        kept, drops = apply_chain(normalise([p], HN_BOARD, NOW), NOW_ISO, matcher=MATCHER)
        return bool(kept), (drops[0] if drops else None)

    def test_on_site_in_a_place_it_cannot_name_drops_and_the_same_remote_is_kept(self):
        """ADR-0057's Confirmation, both ways. Mutations: "the header place
        rule keeps an unnamed place on site", "the header place rule reads
        the line's every part"."""
        for workplace, want in (("ONSITE", False), ("Hybrid", False), ("REMOTE", True),
                                ("ONSITE or REMOTE", True)):
            with self.subTest(workplace=workplace):
                kept, drop = self.hn("Acme | AI Engineer | San Francisco, CA | %s" % workplace)
                self.assertEqual(kept, want)
                if not kept:
                    self.assertEqual(drop["rule"], "location")

    def test_a_post_saying_nothing_of_where_it_is_worked_is_kept(self):
        self.assertEqual(self.hn("Acme | AI Engineer | San Francisco, CA")[0], True)

    def test_a_pakistani_place_is_judged_as_before(self):
        self.assertTrue(self.hn("Acme | AI Engineer | Karachi | ONSITE")[0])
        self.assertFalse(self.hn("Acme | AI Engineer | Lahore | ONSITE")[0])

    def test_a_job_storys_title_is_the_line_its_place_is_read_from(self):
        """Brief 20, decision 6, on the fifth audit's F6: a job story states
        no place, so its title is read as the thread's first line is. A title
        naming only closed places drops; one naming none, or a place open to
        him, keeps it; a thread post is read from its own line as before.
        Mutation: "a job story's title is never read for a place"."""
        from src.filters import ELIGIBILITY, rule_location
        from dataclasses import replace

        def story(title, source="hnjobs", location=None):
            return replace(row(title=title, location=location), source=source)
        self.assertFalse(rule_location(story("Dalus (YC W25) Is Hiring a Software Engineer in Germany"),
                                       ELIGIBILITY).keep)
        self.assertFalse(rule_location(story("Jiga (YC W21) Is Hiring Product Engineer (Remote/US)"),
                                       ELIGIBILITY).keep)
        self.assertTrue(rule_location(story("Coris (YC S22) Is Hiring Back End Engineer"),
                                      ELIGIBILITY).keep)
        self.assertTrue(rule_location(story("Acme Is Hiring Engineers, Remote Worldwide"),
                                      ELIGIBILITY).keep)
        self.assertTrue(rule_location(story("Acme Is Hiring in Germany", source="greenhouse"),
                                      ELIGIBILITY).keep)

    def test_title_place_sources_must_be_header_sources(self):
        """Mutation: "any source may read its title for a place"."""
        import json
        import tempfile
        from src.filters import FilterError, load_eligibility
        from src.filters import ELIGIBILITY_PATH
        raw = json.load(open(ELIGIBILITY_PATH, encoding="utf-8"))
        raw["title_place_sources"] = ["greenhouse"]
        path = os.path.join(tempfile.mkdtemp(), "e.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(raw, f)
        with self.assertRaises(FilterError):
            load_eligibility(path)

    def test_the_four_places_of_the_fifth_audit_are_closed(self):
        """His decision of 2026-11-23 on F3: the agreement check's four
        disagreements named places the closed list lacked. Mutation: "the four
        places are not closed"."""
        from src.filters import ELIGIBILITY, rule_location
        for location in ("Syrian Arab Republic", "Lao People's Democratic Republic", "Jersey",
                         "Cayman Islands"):
            with self.subTest(location=location):
                self.assertFalse(rule_location(row(location=location), ELIGIBILITY).keep)

    def test_aruba_is_closed(self):
        """His yes of 2026-11-23, Brief 21 item 6: F3's count found Aruba
        missing as the four were. Mutation: "aruba is not closed"."""
        from src.filters import ELIGIBILITY, rule_location
        self.assertFalse(rule_location(row(location="Aruba"), ELIGIBILITY).keep)
        self.assertTrue(rule_location(row(location="Aruba; Pakistan"), ELIGIBILITY).keep)

    def test_a_named_place_closed_to_him_drops_whatever_the_line_also_says(self):
        """A region-limited remote is a named place, closed, which the
        company, role and pay beside it can no longer keep."""
        kept, drop = self.hn("Acme | AI Engineer | Remote (US only) | $200k")
        self.assertEqual((kept, drop["rule"]), (False, "location"))
        self.assertTrue(self.hn("Acme | AI Engineer | REMOTE (Worldwide)")[0])

    def test_the_exception_is_hacker_news_alone(self):
        """The same place and workplace from a board with a structured
        country keeps the place it cannot name, as D13 always has. Mutation:
        "the header place rule applies to every source"."""
        from src.filters import ELIGIBILITY, rule_location
        r = row(location="San Francisco, CA")
        r.workplace = "on site"
        self.assertTrue(rule_location(r, ELIGIBILITY).keep)
        r.source = "hackernews"
        self.assertFalse(rule_location(r, ELIGIBILITY).keep)

    def test_the_configuration_names_the_sources_and_refuses_anything_else(self):
        from src.filters import ELIGIBILITY, load_eligibility
        self.assertEqual(ELIGIBILITY.header_place_sources, ("hackernews", "hnjobs"))
        for value in ("hackernews", [""], [3]):
            with self.subTest(value=value), self.assertRaises(FilterError):
                load_eligibility(_config_with(header_place_sources=value))


class TestTheLocationRule(unittest.TestCase):
    """D13, the operator's decision of 2026-09-26: no posting he is not
    eligible for, and none missed that he is. The brief's named cases of the
    days before any location rule still hold."""

    def test_karachi_sindh_is_not_dropped(self):
        self.assertTrue(keep(location="Karachi, Sindh")[0])

    def test_karachi_punjab_pakistan_is_not_dropped(self):
        """The geocoder's known bad spelling. Karachi is in Sindh, and a
        location filter would have dropped this row for being wrong."""
        self.assertTrue(keep(location="Karachi, Punjab, Pakistan")[0])

    def test_a_worldwide_remote_posting_is_not_dropped(self):
        self.assertTrue(keep(location="Worldwide")[0])
        self.assertTrue(keep(location="Remote")[0])

    def test_an_absent_location_is_not_dropped(self):
        self.assertTrue(keep(location=None)[0])

    def test_a_posting_only_for_another_country_is_dropped(self):
        """"if there is an ai engineer post from usa and it says only us
        people then i am out"."""
        for location in ("United States", "Remote, United States", "United States - Remote",
                         "San Jose, CA, USA", "Bangalore, India", "Latin America",
                         "Remote (Europe)", "Lisbon, Portugal\nPrague, Czechia\nWarsaw, Poland"):
            with self.subTest(location=location):
                kept, drop = keep(location=location)
                self.assertFalse(kept)
                self.assertEqual(drop["rule"], "location")

    def test_pakistan_anywhere_in_the_list_keeps_it(self):
        for location in ("Pakistan", "Lahore, Punjab, Pakistan", "India, Pakistan",
                         "United States, Pakistan", "Cairo; Islamabad; Karachi; Lahore"):
            with self.subTest(location=location):
                self.assertTrue(keep(location=location)[0])

    def test_one_eligible_place_in_a_list_keeps_it(self):
        """Dropped only when every place listed is closed: a list naming a
        US city and a Pakistan one, or a European city and "Remote", stays."""
        for location in ("San Jose, CA, USA; Lahore, Pakistan", "Lisbon, Portugal\nRemote",
                         "Albuquerque, NM, USA\nIslamabad, Pakistan\nParis, France"):
            with self.subTest(location=location):
                self.assertTrue(keep(location=location)[0])

    def test_on_site_in_pakistan_is_only_karachi(self):
        """"any onsite post besides karachi, pakistan are automatically out".
        A Pakistan location that does not say on site is kept: that it is on
        site cannot be read from it."""
        self.assertFalse(keep(location="Hybrid - Lahore, Pakistan")[0])
        self.assertFalse(keep(location="On-site, Islamabad, Pakistan")[0])
        self.assertTrue(keep(location="On-site, Karachi, Pakistan")[0])
        self.assertTrue(keep(location="Lahore, Pakistan")[0])

    def test_anything_unclear_is_kept(self):
        """An unrecognised place, or one saying "except", can only let a
        posting through, never lose one."""
        for location in ("Manila", "Kingswinford", "Hybrid - Vancouver",
                         "Remote, anywhere except US", "EMEA", "Asia Pacific"):
            with self.subTest(location=location):
                self.assertTrue(keep(location=location)[0])

    def test_places_he_can_take_are_kept(self):
        """Fitness function for ADR-0041, "Time zones never exclude": the
        fourth audit's probe G, every string of which the first build dropped.
        A region that can include Pakistan beside closed countries, a time
        zone, a preference, a remote option beside an on-site word, an
        optional office, and on site in Pakistan with no city named. Mutation:
        "a time zone reads as a country"."""
        for location in ("US, Canada, Asia", "Europe, Middle East", "Remote (US time zones)",
                         "Anywhere (US preferred)", "Remote/Hybrid - Lahore",
                         "Pakistan (On-site)", "Remote, Pakistan (office optional)",
                         "Remote - EST hours", "Remote, US preferred", "Remote - UTC+5 hours"):
            with self.subTest(location=location):
                self.assertTrue(keep(location=location)[0])

    def test_what_restricts_still_restricts(self):
        """The other side of the fix, so it cannot open too much: "only", a
        scoped "anywhere", a country's remote, a city on site, and a time zone
        removed from a country that still restricts. Mutation: "a closed
        country beside only reads as open"."""
        for location in ("Global (US only)", "Remote (Anywhere in the US)", "Remote, Germany",
                         "Hybrid - Lahore", "Canada - remote, Eastern time zones",
                         "Remote - United States, United Kingdom, Canada"):
            with self.subTest(location=location):
                kept, drop = keep(location=location)
                self.assertFalse(kept)
                self.assertIn("location field", drop["reason"])

    def test_a_drop_names_the_field_and_the_home_country_from_configuration(self):
        """ADR-0041's Confirmation asks every drop to name the field and the
        absence of the home country; ADR-0031 forbids a module naming a
        country. The reason takes the country from the configuration, which
        satisfies both: the fourth audit's F9."""
        from src.filters import ELIGIBILITY
        _, drop = keep(location="Remote, Germany")
        self.assertIn("location field", drop["reason"])
        for name in ELIGIBILITY.home_country_names:
            self.assertIn(name, drop["reason"])

    def test_a_word_is_never_matched_inside_another(self):
        """"India" must not close "Indiana", nor "Oman" close "Romania"'s
        neighbour: whole words only. Indiana is not listed, so it is unclear
        and kept."""
        self.assertTrue(keep(location="Indianapolis, Indiana")[0])


class TestTheAgeRule(unittest.TestCase):
    """D14, the operator's decision of 2026-09-26: "i do not want a job post
    more than a week old", judged once, at first sight, and never again: "i
    might not see the table for a few days then it would mean some posts will
    be out without my knowledge which i do not want"."""

    def row_dated(self, published, first_seen, source="greenhouse"):
        r = row()
        r.published_at = r.ordering_date = published
        r.first_seen = first_seen
        r.published_meaning_unconfirmed = source == "lever"
        return r

    def judged(self, r, now_iso=NOW_ISO):
        kept, drops = apply_chain([r], now_iso, matcher=MATCHER)
        return bool(kept), (drops[0]["rule"] if drops else None)

    def test_seven_days_old_at_first_sight_is_kept_and_a_minute_more_is_not(self):
        self.assertEqual(self.judged(self.row_dated("2026-09-02T12:00:00Z",
                                                    "2026-09-09T12:00:00Z")), (True, None))
        self.assertEqual(self.judged(self.row_dated("2026-09-02T11:59:00Z",
                                                    "2026-09-09T12:00:00Z")), (False, "age"))

    def test_an_age_drop_names_both_dates(self):
        """ADR-0052's Confirmation: "Every age drop names the rule, the
        publication date and the first-seen date, so the judgement can be
        re-derived from the log alone." The rule's name was tested and the
        dates were not. Mutation: "an age drop does not say when it was
        first seen"."""
        r = self.row_dated("2026-09-02T11:59:00Z", "2026-09-09T12:00:00Z")
        _, drops = apply_chain([r], NOW_ISO, matcher=MATCHER)
        self.assertEqual(drops[0]["rule"], "age")
        self.assertIn("published 2026-09-02T11:59:00Z", drops[0]["reason"])
        self.assertIn("first seen at 2026-09-09T12:00:00Z", drops[0]["reason"])

    def test_the_boundary_to_the_second_and_a_week_later(self):
        """Fitness function for ADR-0052, "A posting exactly seven days old at
        first sight must be admitted, and one a second older must be
        dropped.": the boundary to the second, and the admitted posting still
        admitted with the clock a week on. The mutation that must fail it is
        the seat's own first build of 2026-09-26, judging against the run's
        clock rather than first sight. Mutation: "the age rule is judged
        against the run's clock"."""
        exact = self.row_dated("2026-09-02T12:00:00Z", "2026-09-09T12:00:00Z")
        self.assertEqual(self.judged(exact), (True, None))
        self.assertEqual(self.judged(self.row_dated("2026-09-02T11:59:59Z",
                                                    "2026-09-09T12:00:00Z")), (False, "age"))
        self.assertEqual(self.judged(exact, "2026-09-16T12:00:00Z"), (True, None))

    def test_admitted_once_it_stays_however_long_it_waits(self):
        """His example: fresh when first seen, and still in the table days,
        or months, later. Every later projection and sweep re-judges it, and
        each must keep it."""
        r = self.row_dated("2026-09-10T00:00:00Z", "2026-09-11T00:00:00Z")
        for now in ("2026-09-16T12:00:00Z", "2026-09-30T00:00:00Z", "2026-12-30T00:00:00Z"):
            with self.subTest(now=now):
                self.assertEqual(self.judged(r, now), (True, None))

    def test_a_repost_carrying_its_original_date_never_enters(self):
        """Old requisitions reposted under a new ID keep their original
        `first_published`: first seen today, published months ago."""
        self.assertEqual(self.judged(self.row_dated("2026-07-15T00:00:00Z",
                                                    "2026-09-16T00:00:00Z")), (False, "age"))

    def test_a_lever_posting_is_never_dropped_for_age(self):
        """Lever's createdAt is not proven to mean publication; a fresh
        posting must not be lost to it. A Greenhouse date is trusted."""
        lever = self.row_dated("2026-08-01T00:00:00Z", "2026-09-15T00:00:00Z", source="lever")
        greenhouse = self.row_dated("2026-08-01T00:00:00Z", "2026-09-15T00:00:00Z")
        self.assertEqual(self.judged(lever), (True, None))
        self.assertEqual(self.judged(greenhouse), (False, "age"))

    def test_a_posting_with_no_date_is_kept(self):
        self.assertEqual(self.judged(self.row_dated(None, "2026-09-15T00:00:00Z")), (True, None))

    def test_the_limit_is_configuration(self):
        from src.filters import ELIGIBILITY
        self.assertEqual(ELIGIBILITY.max_age_days, 7)


class TestExpiry(unittest.TestCase):
    def test_a_past_expiry_drops(self):
        kept, drop = keep(expires_at="2026-09-01")
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "expiry")

    def test_a_future_expiry_keeps(self):
        self.assertTrue(keep(expires_at="2027-01-01")[0])

    def test_no_expiry_keeps(self):
        """Every Greenhouse posting measured had application_deadline null.
        A rule that dropped on absence would empty the display."""
        self.assertTrue(keep(expires_at=None)[0])


def _config_with(**changes):
    """The operator's eligibility file with some keys changed or removed
    (None removes), written to a temporary path."""
    import json
    import tempfile
    from src.filters import ELIGIBILITY_PATH
    with open(ELIGIBILITY_PATH, encoding="utf-8") as f:
        config = json.load(f)
    for key, value in changes.items():
        if value is None:
            config.pop(key, None)
        else:
            config[key] = value
    path = os.path.join(tempfile.mkdtemp(), "e.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f)
    return path


class TestTheExperienceRule(unittest.TestCase):
    """The operator's decisions of 2026-10-02: "3 or 3+ is the max accepted
    years", and a preferred figure over it is out as a required one is. The
    limit comes from configuration, so the tests follow what he decided."""

    def setUp(self):
        from src.filters import ELIGIBILITY
        self.limit = ELIGIBILITY.max_years_experience

    def judged(self, years, title="AI Engineer"):
        kept, drops = apply_chain([row(title=title, stated_experience=years)], NOW_ISO,
                                  matcher=MATCHER)
        return bool(kept), (drops[0] if drops else None)

    def test_the_configured_limit_is_his(self):
        """"the most it can say is 3+ and not 4+ years"."""
        self.assertEqual(self.limit, 3)

    def test_a_figure_over_the_limit_drops_and_says_so(self):
        """Mutation: "the experience rule keeps every posting"."""
        kept, drop = self.judged([self.limit + 2])
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "experience")
        self.assertIn("%d or more years" % (self.limit + 2), drop["reason"])
        self.assertIn("at most %d" % self.limit, drop["reason"])

    def test_the_limit_itself_is_kept(self):
        """"3 or 3+ is the max accepted". Mutation: "the limit itself drops"."""
        self.assertEqual(self.judged([self.limit]), (True, None))
        self.assertEqual(self.judged([0, 1, self.limit]), (True, None))

    def test_any_figure_over_drops_not_only_the_first(self):
        """"5+ years preferred is already out": a description asking 2 years
        of one thing and 5 of another asks 5. Mutation: "only the first
        figure is judged"."""
        self.assertFalse(self.judged([2, self.limit + 2])[0])

    def test_a_description_stating_no_figure_keeps(self):
        """Rows stored before descriptions were read, and the two thirds of
        descriptions that state none. Mutation: "no figure drops"."""
        self.assertEqual(self.judged(None), (True, None))
        self.assertEqual(self.judged([]), (True, None))

    def test_a_value_that_is_not_a_whole_number_decides_nothing(self):
        self.assertTrue(self.judged(["12"])[0])
        self.assertTrue(self.judged([True, None])[0])

    def test_the_title_rule_still_runs_first(self):
        """The title drop log is the pool's whole feedback signal, so a title
        the pool never admits stays a title drop. Mutation: "experience runs
        before the title rule"."""
        kept, drop = self.judged([12], title="Storage Engineer")
        self.assertEqual(drop["rule"], "title")

    def test_the_configuration_refuses_a_missing_or_malformed_limit(self):
        from src.filters import load_eligibility
        for value in (None, -1, True, "3", 3.5):
            with self.subTest(value=value), self.assertRaises(FilterError):
                load_eligibility(_config_with(max_years_experience=value))

    def read_by(self, who, years):
        r = row(stated_experience=years)
        r.who_reads = who
        kept, drops = apply_chain([r], NOW_ISO, matcher=MATCHER)
        return bool(kept), (drops[0] if drops else None)

    def test_a_founder_or_engineer_reading_admits_up_to_five_years(self):
        """His decision of 2026-12-23 (his 24th): "where technical people are
        present and reviewing then it can even go up to 5years"; 3 for every
        other reader. Mutations: "a technical reader's limit is the base
        limit"; "an agency counts as a technical reader"."""
        from src.filters import ELIGIBILITY
        top = ELIGIBILITY.max_years_experience_technical
        self.assertEqual((self.limit, top), (3, 5))
        for who in ("founder", "engineer"):
            with self.subTest(who=who):
                self.assertEqual(self.read_by(who, [top]), (True, None))
                kept, drop = self.read_by(who, [top + 1])
                self.assertFalse(kept)
                self.assertIn("where a founder or engineer reads", drop["reason"])
        for who in (None, "agency", "recruiter", "a named person"):
            with self.subTest(who=who):
                self.assertEqual(self.read_by(who, [self.limit]), (True, None))
                kept, drop = self.read_by(who, [self.limit + 1])
                self.assertFalse(kept)
                self.assertEqual(drop["rule"], "experience")

    def test_the_configuration_refuses_a_technical_limit_below_the_base(self):
        from src.filters import load_eligibility
        for value in (None, 2, True, "5"):
            with self.subTest(value=value), self.assertRaises(FilterError):
                load_eligibility(_config_with(max_years_experience_technical=value))
        with self.assertRaises(FilterError):
            load_eligibility(_config_with(technical_readers=[]))


class TestTheAuthorisationRule(unittest.TestCase):
    """The operator, 2026-10-02: "work permit of us required" stops him, and
    "if the job is remote but is us only then it should not be shown". The
    places come from configuration, as for a location."""

    def judged(self, required, location="Remote", title="AI Engineer"):
        r = row(title=title, location=location)
        r.required_places = required
        kept, drops = apply_chain([r], NOW_ISO, matcher=MATCHER)
        return bool(kept), (drops[0] if drops else None)

    def test_a_requirement_naming_only_closed_places_drops(self):
        """Mutation: "the authorisation rule keeps every posting"."""
        for required in (["united states"], ["us, canada"], ["eu"], ["africa", "uk"]):
            with self.subTest(required=required):
                kept, drop = self.judged(required)
                self.assertFalse(kept)
                self.assertEqual(drop["rule"], "authorisation")
                self.assertIn(required[0], drop["reason"])

    def test_a_requirement_naming_home_or_an_open_region_keeps(self):
        """A home place, or a region that can include it, in any requirement
        keeps the posting, as D13 keeps a location. Mutation: "one closed
        requirement drops"."""
        for required in (["pakistan"], ["us, pakistan"], ["asia"], ["united states", "pakistan"]):
            with self.subTest(required=required):
                self.assertEqual(self.judged(required), (True, None))

    def test_no_requirement_keeps(self):
        self.assertEqual(self.judged(None), (True, None))
        self.assertEqual(self.judged([]), (True, None))

    def test_the_title_rule_still_runs_first(self):
        self.assertEqual(self.judged(["us"], title="Storage Engineer")[1]["rule"], "title")


class TestTheDescribedWorkplace(unittest.TestCase):
    """A description saying the role is worked on site is read as a stated
    workplace is, where the source states none: measured 2026-10-02 on Lahore
    postings whose description gives their location as an on-site office."""

    def judged(self, location, described="on site", workplace=None):
        r = row(location=location)
        r.described_workplace, r.workplace = described, workplace
        kept, drops = apply_chain([r], NOW_ISO, matcher=MATCHER)
        return bool(kept), (drops[0] if drops else None)

    def test_it_makes_a_city_outside_karachi_on_site(self):
        """D13. Mutation: "the described workplace is ignored"."""
        kept, drop = self.judged("Lahore, Punjab, Pakistan")
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "location")
        self.assertIn("the description says the role is worked on site", drop["reason"])

    def test_karachi_and_the_country_alone_stay(self):
        self.assertTrue(self.judged("Karachi, Sindh, Pakistan")[0])
        self.assertTrue(self.judged("Pakistan")[0])

    def test_the_sources_own_workplace_is_never_overridden(self):
        """Mutation: "the description overrides the source's workplace"."""
        self.assertTrue(self.judged("Lahore, Pakistan", workplace="Remote")[0])

    def test_text_that_says_remote_wins(self):
        self.assertTrue(self.judged("Remote - Lahore")[0])

    def test_no_described_workplace_changes_nothing(self):
        self.assertTrue(self.judged("Lahore, Pakistan", described=None)[0])


class TestAnnotationVendors(unittest.TestCase):
    def test_named_vendors_are_dropped(self):
        for vendor in ("Welo Data", "Welocalize", "Innodata"):
            kept, drop = keep(employer=vendor, title="AI Trainer")
            self.assertFalse(kept, vendor)
            self.assertEqual(drop["rule"], "annotation_vendor")

    def test_the_match_is_case_and_spacing_insensitive(self):
        self.assertFalse(rule_annotation_vendor(row(employer="WELO  DATA"), ANNOTATION_VENDORS).keep)

    def test_an_ordinary_employer_is_kept(self):
        self.assertTrue(rule_annotation_vendor(row(employer="Careem"), ANNOTATION_VENDORS).keep)

    def test_an_unresolved_employer_is_not_dropped(self):
        """A Lever board with no alias has no employer. Dropping those would
        remove a whole board on a rule about three vendors."""
        self.assertTrue(rule_annotation_vendor(row(employer=None), ANNOTATION_VENDORS).keep)


class TestTheSourcesOwnPlace(unittest.TestCase):
    """The operator's go of 2026-10-02: where the location text names nothing
    the rule knows, the source's structured place decides, and only to
    close; the workplace the source states feeds D13's on-site rule."""

    def judged(self, location, places=None, workplace=None):
        r = row(location=location)
        r.places, r.workplace = places, workplace
        kept, drops = apply_chain([r], NOW_ISO, matcher=MATCHER)
        return bool(kept), (drops[0] if drops else None)

    def test_a_city_the_rule_cannot_place_is_closed_by_the_sources_country(self):
        """Lever's "Dallas, TX" in the United States, a Saudi city from a
        Greenhouse office. Mutation: "the source's place is never read"."""
        for location, places in (("Dallas, TX", ["US"]), ("Manila", ["PH"]),
                                 ("Riyadh", ["Riyadh, Riyadh, Saudi Arabia"])):
            with self.subTest(location=location):
                kept, drop = self.judged(location, places)
                self.assertFalse(kept)
                self.assertEqual(drop["rule"], "location")
                self.assertIn("the source places the posting outside", drop["reason"])

    def test_the_home_country_there_keeps_it(self):
        """Text the rule cannot place, which the source places in Pakistan.
        "Lahore" alone would not test this: the text admits it before the
        source's place is asked, so the first version of this test passed
        with the code reading Pakistan's as closed. Mutation: "the home
        country's code reads as closed"."""
        self.assertTrue(self.judged("Thokar Niaz Baig", ["PK"])[0])
        self.assertTrue(self.judged("Thokar Niaz Baig", ["Karachi, Sindh, Pakistan"])[0])

    def test_a_source_that_says_nothing_leaves_the_text_to_decide(self):
        self.assertTrue(self.judged("Dallas, TX")[0])

    def test_text_naming_an_eligible_place_is_never_overridden(self):
        """A "Remote - India, Pakistan" posting lists offices in India and
        Mexico only. Mutation: "the source's place overrides the text"."""
        self.assertTrue(self.judged("Remote - India, Pakistan",
                                    ["Mumbai, India", "Mexico City, Mexico"])[0])
        self.assertTrue(self.judged("Remote", ["US"])[0])

    def test_a_posting_the_text_drops_is_never_kept_by_the_sources_place(self):
        """ADR-0057: the structured place "decides only to close, never to
        keep a posting the text would drop". A source listing a Pakistani
        office cannot rescue text naming only the United States. Mutation:
        "the source's place keeps a posting the text drops"."""
        kept, drop = self.judged("New York, United States", ["PK"])
        self.assertFalse(kept)
        self.assertIn("the location field names only places closed", drop["reason"])

    def test_one_place_in_pakistan_keeps_it(self):
        """Only to close: every place the source gives must be elsewhere."""
        self.assertTrue(self.judged("Cairo; Somewhere", ["Cairo, Egypt", "Lahore, Pakistan"])[0])

    def test_the_stated_workplace_makes_a_city_outside_karachi_on_site(self):
        """D13: "any onsite post besides karachi, pakistan are automatically
        out". The location field did not say on site; the source's field
        does. Mutation: "the stated workplace is ignored"."""
        self.assertFalse(self.judged("Lahore, Pakistan", workplace="Office Based")[0])
        self.assertFalse(self.judged("Islamabad, Pakistan", workplace="onsite")[0])
        self.assertTrue(self.judged("Karachi, Pakistan", workplace="Office Based")[0])
        self.assertTrue(self.judged("Lahore, Pakistan", workplace="Remote")[0])
        self.assertTrue(self.judged("Pakistan", workplace="onsite")[0])

    def test_a_stated_remote_workplace_never_opens_a_city_elsewhere(self):
        """Lever's remote Manila role is in the Philippines. Beside the city,
        "remote" read as open to anyone, and the country was never asked.
        Mutation: "a stated remote workplace opens an unknown city"."""
        kept, drop = self.judged("Manila", ["PH"], workplace="remote")
        self.assertFalse(kept)
        self.assertIn("PH", drop["reason"])
        self.assertTrue(self.judged("Karachi", ["PK"], workplace="remote")[0])

    def test_text_that_says_how_the_role_is_worked_wins(self):
        """"Remote - Lahore" stays remote whatever a field says."""
        self.assertTrue(self.judged("Remote - Lahore", workplace="Hybrid")[0])

    def test_a_value_that_names_no_workplace_changes_nothing(self):
        self.assertTrue(self.judged("Lahore, Pakistan", workplace="Full-time")[0])
        self.assertTrue(self.judged("Lahore, Pakistan", workplace="unspecified")[0])


class TestTheLevelRule(unittest.TestCase):
    """The operator's decision of 2026-10-02, option A, and his rule of
    2026-10-10 for every source: every level from the start of a career up
    to mid is kept, whatever a source calls it, and only the levels above
    drop. The levels that drop come from configuration, never from this
    file's literals, so the test cannot drift from what he decided."""

    def setUp(self):
        from src.filters import ELIGIBILITY
        self.dropping = list(ELIGIBILITY.level_names)
        self.assertTrue(self.dropping, "no dropping levels configured")

    def stated(self, *levels):
        r = row()
        r.stated_levels = list(levels) if levels else None
        kept, drops = apply_chain([r], NOW_ISO, matcher=MATCHER)
        return bool(kept), (drops[0] if drops else None)

    def test_every_level_up_to_mid_is_kept_whatever_the_source_calls_it(self):
        """Himalayas' two, Workable's three and SmartRecruiters' internship,
        as each source spells them."""
        for level in ("Entry-level", "Mid-level", "Entry level", "Associate",
                      "Mid-Senior level", "Internship"):
            with self.subTest(level=level):
                self.assertEqual(self.stated(level), (True, None))

    def test_a_level_above_is_dropped_and_named(self):
        """Mutation: "the level rule keeps every posting"."""
        for level in self.dropping:
            with self.subTest(level=level):
                kept, drop = self.stated(level)
                self.assertFalse(kept)
                self.assertEqual(drop["rule"], "level")
                self.assertIn(level, drop["reason"])

    def test_a_posting_open_to_a_level_he_takes_is_kept_whatever_else_it_states(self):
        """Option A: "Mid-level/Senior" is open to a mid-level candidate.
        Mutation: "a posting is dropped when any level it states drops"."""
        self.assertEqual(self.stated("Mid-level", self.dropping[0]), (True, None))
        self.assertFalse(self.stated(*self.dropping[:2])[0])

    def test_a_stated_senior_is_kept_and_a_lower_level_keeps_any_stated_level(self):
        """2026-12-24: a stated Senior is kept again. The first run on its
        drop lost six Featherless AI postings by stated level alone, the
        earlier copies of which he had accepted; his decision was of titles.
        A title naming a lower level keeps a posting whatever level is stated,
        his exception of 2026-12-23. Mutations: "a stated Senior level drops";
        "a stated level drops though the title names a lower level"."""
        self.assertEqual(self.stated("Senior"), (True, None))
        kept, drop = self.stated(self.dropping[0])
        self.assertFalse(kept)
        r = row(title="AI Engineer, Junior to Lead")
        r.stated_levels = [self.dropping[0]]
        self.assertEqual(MATCHER.excluded_word(r.title), None)
        self.assertTrue(apply_chain([r], NOW_ISO, matcher=MATCHER)[0])

    def test_a_value_naming_no_level_is_kept(self):
        """Workable's "Not Applicable", or a level a source adds later: the
        rule names the levels above, so a value it does not know can only
        let a posting through. Mutation: "only the levels named up to mid are
        kept"."""
        for value in ("Not Applicable", "Graduate"):
            with self.subTest(value=value):
                self.assertEqual(self.stated(value), (True, None))

    def test_a_posting_that_states_no_level_is_kept(self):
        """Every employer board but Workable, and every row stored before the
        rule. Mutation: "a posting with no stated level is dropped"."""
        self.assertEqual(self.stated(), (True, None))

    def test_the_comparison_ignores_case_and_spacing(self):
        self.assertFalse(self.stated(" %s " % self.dropping[0].upper())[0])

    def test_the_title_rule_still_runs_first(self):
        r = row(title="Staff AI Engineer")
        r.stated_levels = ["Mid-level"]
        _, drops = apply_chain([r], NOW_ISO, matcher=MATCHER)
        self.assertEqual(drops[0]["rule"], "seniority")

    def test_the_configuration_refuses_an_empty_list(self):
        import json
        import tempfile
        from src.filters import ELIGIBILITY_PATH, load_eligibility
        with open(ELIGIBILITY_PATH, encoding="utf-8") as f:
            config = json.load(f)
        config["stated_levels_dropped"] = []
        path = os.path.join(tempfile.mkdtemp(), "e.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f)
        with self.assertRaises(FilterError):
            load_eligibility(path)


class TestChainOrder(unittest.TestCase):
    def test_the_cheapest_disqualifier_runs_first(self):
        """An expired annotation-vendor posting is dropped by expiry, not by
        the later rule, so the drop log attributes it correctly."""
        kept, drop = keep(employer="Welo Data", expires_at="2026-01-01",
                          title="Chief Happiness Officer")
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "expiry")

    def test_each_drop_names_exactly_one_rule(self):
        rows = [row(title="Storage Engineer"), row(employer="Innodata"),
                row(expires_at="2020-01-01"), row(title="AI Engineer")]
        kept, drops = apply_chain(rows, NOW_ISO, matcher=MATCHER)
        self.assertEqual(len(kept), 1)
        self.assertEqual(len(drops), 3)
        self.assertEqual({d["rule"] for d in drops},
                         {"title", "annotation_vendor", "expiry"})

    def test_drop_counts_cover_every_rule_including_zeros(self):
        """ADR-0005. A rule reporting nothing must be visibly zero, not
        missing, or a rule that stopped firing looks the same as one that
        never fires."""
        _, drops = apply_chain([row(title="Storage Engineer")], NOW_ISO, matcher=MATCHER)
        counts = drop_counts(drops)
        self.assertEqual(counts["title"], 1)
        self.assertEqual(counts["expiry"], 0)
        self.assertEqual(counts["annotation_vendor"], 0)
        self.assertEqual(counts["experience"], 0)
        self.assertEqual(counts["authorisation"], 0)


class TestRoleFamilies(unittest.TestCase):
    """The operator's order, 2026-09-17: agentic AI, then LLM and applied AI,
    then traditional AI and ML, then software engineering. Order decides only
    which term a title is credited to; ADR-0010 still orders the display by
    date."""

    def test_the_families_come_in_the_operators_order(self):
        terms = MATCHER.terms
        first = {name: terms.index(name) for name in
                 ("agentic", "ai engineer", "machine learning", "software engineer i")}
        self.assertLess(first["agentic"], first["ai engineer"])
        self.assertLess(first["ai engineer"], first["machine learning"])
        self.assertLess(first["machine learning"], first["software engineer i"])
        self.assertEqual(terms[:5], ["agentic", "ai agent", "agent engineer",
                                     "multi agent", "agentops"])

    def test_a_title_in_two_families_is_credited_to_the_higher(self):
        self.assertEqual(MATCHER.match("Senior Agentic AI Engineer"), "agentic")
        self.assertEqual(MATCHER.match("Software Engineer, Machine Learning"), "machine learning")
        self.assertEqual(MATCHER.match("Backend Engineer, AI Platform"), "ai platform")

    def test_entry_level_software_terms_keep_their_credit(self):
        self.assertEqual(MATCHER.match("Software Engineer I"), "software engineer i")
        self.assertEqual(MATCHER.match("Junior Software Engineer"), "junior software engineer")
        self.assertEqual(MATCHER.match("Software Engineer"), "software engineer")

    def test_the_software_terms_the_operator_chose_admit_their_titles(self):
        for title, term in (("Python Backend Engineer", "backend engineer"),
                            ("Backend Developer", "backend developer"),
                            ("Back-End Developer", "back end developer"),
                            ("Full Stack Python and React Engineer", "full stack"),
                            ("FullStack Developer", "fullstack developer"),
                            ("Fullstack Engineer", "fullstack engineer"),
                            ("Mobile Developer (Flutter)", "mobile developer"),
                            ("Data Engineer", "data engineer"),
                            ("QA Automation Engineer", "automation engineer"),
                            ("Software Developer in Test (Python)", "software developer"),
                            ("Software Engineer, Platform", "software engineer")):
            self.assertEqual(MATCHER.match(title), term, title)


class TestAITermsVersionFour(unittest.TestCase):
    """The eighteen terms the operator added on 2026-09-18, before the boards
    that carry such roles exist. Only one matched anything on the 804 postings
    stored then, which is why they are in place early."""

    def test_the_gerund_forms_the_plural_rule_cannot_produce(self):
        """`ai engineer` cannot produce "AI Engineering": the suffix is
        "(?:e?s)?" on the last word. The same gap as `forward deployment`."""
        self.assertEqual(MATCHER.match("AI Engineering Intern"), "ai engineering")
        self.assertEqual(MATCHER.match("Prompt Engineering Specialist"), "prompt engineering")
        self.assertEqual(MATCHER.match("Context Engineering Analyst"), "context engineering")

    def test_the_real_posting_that_proved_the_gap(self):
        """Veeam's "Platform, Security & AI Engineering Intern - Summer 2027",
        on the data branch at 91f7518, was dropped by version 3 and is the
        only posting version 4 admits."""
        kept, drop = keep(title="Platform, Security & AI Engineering Intern - Summer 2027")
        self.assertTrue(kept, drop and drop["rule"])

    def test_the_other_new_terms_admit_their_titles(self):
        for title, term in (("Agent Developer", "agent developer"),
                            ("Autonomous Agents Engineer", "autonomous agent"),
                            ("ML Engineer", "ml engineer"),
                            ("ML Ops Engineer", "ml ops"),
                            ("Computer Vision Engineer", "computer vision"),
                            ("Data Science Intern", "data science"),
                            ("AI Researcher", "ai researcher"),
                            ("AI Research Scientist", "ai research"),
                            ("Applied Scientist", "applied scientist"),
                            ("AI Specialist", "ai specialist"),
                            ("AI Architect", "ai architect"),
                            ("AI Integration Engineer", "ai integration"),
                            ("AI Consultant", "ai consultant"),
                            ("AI Infrastructure Engineer", "ai infrastructure")):
            self.assertEqual(MATCHER.match(title), term, title)

    def test_bare_research_engineer_is_not_a_term(self):
        """Rejected under ADR-0021's `ai red team` precedent: the bare term
        pulls research engineering of every other kind."""
        self.assertIsNone(MATCHER.match("Research Engineer"))
        self.assertIsNone(MATCHER.match("Senior Research Engineer, Materials"))
        self.assertEqual(MATCHER.match("AI Research Engineer"), "ai research")

    def test_gen_ai_spelled_apart_is_admitted(self):
        """`genai` is an exempt single token and cannot match "Gen AI". The
        title has to be one no earlier term also matches, or the test passes
        with `gen ai` gone: "Gen AI Engineer" is credited to `ai engineer`."""
        self.assertEqual(MATCHER.match("Gen AI Specialist"), "gen ai")
        self.assertEqual(MATCHER.match("GenAI Engineer"), "genai")


class TestSeniority(unittest.TestCase):
    """docs/reference/seniority-exclusions.md, version 1, decided by the
    operator on 2026-09-17: open to intern, junior, associate, mid-level and
    untitled roles; II and III excluded after checking; architect kept."""

    def test_senior_level_titles_are_dropped_by_the_seniority_rule(self):
        for title in ("Staff AI Engineer",
                      "Lead AI Engineer", "Machine Learning Team Lead", "Principal AI Engineer",
                      "Head of Machine Learning", "Machine Learning Manager",
                      "Director, Machine Learning", "VP, AI Platform",
                      "Vice President, Applied AI", "Chief Machine Learning Scientist",
                      "AI Engineer II", "Software Engineer III - Backend",
                      "Machine Learning Engineer IV", "Senior AI Engineer", "Sr. AI Engineer"):
            kept, drop = keep(title=title)
            self.assertFalse(kept, title)
            self.assertEqual(drop["rule"], "seniority", title)

    def test_the_levels_the_operator_can_reach_are_kept(self):
        for title in ("AI Engineer", "AI/ML Intern Summer 2027", "Junior AI Engineer",
                      "Associate Machine Learning Engineer", "AI Engineer (Mid-Level)",
                      "Graduate AI Engineer", "Software Engineer I",
                      "AI Solutions Architect", "AI Automation Engineer, Management Trainee"):
            kept, drop = keep(title=title)
            self.assertTrue(kept, "%s dropped by %s" % (title, drop and drop["rule"]))

    def test_an_accented_senior_word_is_dropped_too(self):
        """Production's first projection put "Fullstack Developer | Sênior
        (13593)" in Jobs on 2026-09-24. The operator decided accents are
        stripped before matching. The word is one that stays listed after
        2026-11-01; Sênior itself is in the test that follows the list."""
        kept, drop = keep(title="Fullstack Developer | Stâff (13593)")
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "seniority")

    def test_senior_with_level_one_is_still_dropped(self):
        """Careem's "Senior Software Engineer I": the operator accepted that a
        listed word drops it whatever level follows. The word is one that
        stays listed after 2026-11-01; Careem's title is in the test that
        follows the list."""
        kept, drop = keep(title="Staff Software Engineer I")
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "seniority")

    def test_senior_and_sr_follow_the_word_list(self):
        """ADR-0032: `senior` and `sr` left the list on 2026-11-05 (his
        decision of 2026-10-16) and returned on 2026-12-23 (his decision of
        that day). So these titles drop by this rule exactly while the list
        names their word, tested on either side of a switch. A title naming a
        lower level is the next test's."""
        words = load_seniority_words()
        self.assertIn("senior", words)
        for title, word in (("Senior AI Engineer", "senior"), ("Sr. AI Engineer", "sr"),
                            ("Fullstack Developer | Sênior (13593)", "senior"),
                            ("Senior Software Engineer I", "senior")):
            kept, drop = keep(title=title)
            if word in words:
                self.assertFalse(kept, title)
                self.assertEqual(drop["rule"], "seniority", title)
            else:
                self.assertNotEqual(drop and drop["rule"], "seniority", title)

    def test_a_title_naming_a_lower_level_is_kept_beside_a_senior_word(self):
        """His decision of 2026-12-23 (his 24th): "anything senior plus
        anything junior then it is to be kept", mid-level counting. The one
        accepted posting a Senior title had was SerpApi's "Junior to Senior
        Fullstack Engineer". `associate` is left off on purpose: "Associate
        Director" is senior. Mutation: "a lower level does not keep a senior
        title"."""
        for title in ("Junior to Senior Full Stack Engineer", "AI Engineer, Mid/Senior",
                      "AI Engineer - Mid/Staff", "Senior AI Engineer (Entry Level)",
                      "Jr/Sr Machine Learning Engineer", "Senior or Mid-Level Data Engineer"):
            with self.subTest(title=title):
                self.assertTrue(MATCHER.match(title), "the pool must admit the case")
                kept, drop = keep(title=title)
                self.assertTrue(kept, "%s dropped by %s" % (title, drop and drop["rule"]))
        for title in ("Associate Director, Machine Learning", "Senior AI Engineer"):
            with self.subTest(title=title):
                kept, drop = keep(title=title)
                self.assertFalse(kept, title)
                self.assertEqual(drop["rule"], "seniority", title)

    def test_the_lower_levels_are_read_from_their_own_section(self):
        """Only the listing line of its section: the prose names `associate`
        as left off, and must not put it on."""
        from src.filters import load_lower_levels
        words = load_lower_levels()
        for word in ("junior", "mid", "intern", "graduate", "entry level"):
            self.assertIn(word, words)
        self.assertNotIn("associate", words)
        self.assertNotIn("senior", words)

    def test_a_listed_word_in_a_title_the_pool_never_admits_is_a_title_drop(self):
        """ADR-0032's Confirmation, the case built to defeat the order: the
        pool runs first, so a title it never admits is a title drop even when
        it carries a listed word. "Principal Red Team Operator" replaces
        "Senior Red Team Operator", which tests nothing once `senior` leaves
        the list (Brief 12, 2026-10-16). Mutation: "chain: seniority runs
        before the title rule"."""
        title = "Principal Red Team Operator"
        self.assertIsNone(MATCHER.match(title), "the pool admits the case, so it tests nothing")
        self.assertEqual(MATCHER.excluded_word(title), "principal",
                         "the case carries no listed word, so it tests nothing")
        kept, drop = keep(title=title)
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "title")

    def test_words_match_whole_never_inside_another_word(self):
        for title in ("Staffing AI Engineer", "Headless AI Engineer",
                      "AI Engineer, Leadership Programme", "AI Engineer, Directory Services",
                      "AI Engineer, Seniority Models", "AI Engineer, Chiefly Remote"):
            self.assertIsNone(MATCHER.excluded_word(title), title)
        self.assertEqual(MATCHER.excluded_word("AI Team Leads"), "lead")

    def test_uk_and_i_is_not_a_level(self):
        """A naive level match read "UK&I" as level I in the evidence check."""
        self.assertIsNone(MATCHER.excluded_word("AI Engineer, UK&I"))

    def test_an_unadmitted_senior_title_is_a_title_drop(self):
        """Seniority runs after the title rule, so the drop log keeps recording
        every title the pool is missing, senior or not."""
        kept, drop = keep(title="Senior Account Executive")
        self.assertFalse(kept)
        self.assertEqual(drop["rule"], "title")

    def test_a_kept_row_still_names_the_term_that_admitted_it(self):
        kept, _ = apply_chain([row(title="Junior Data Engineer")], NOW_ISO, matcher=MATCHER)
        self.assertEqual(kept[0][1], "matched 'data engineer'")

    def test_the_run_log_counts_seniority_drops_separately(self):
        _, drops = apply_chain([row(title="Staff AI Engineer"),
                                row(title="Chief Happiness Officer")],
                               NOW_ISO, matcher=MATCHER)
        counts = drop_counts(drops)
        self.assertEqual((counts["seniority"], counts["title"]), (1, 1))

    def test_the_rule_names_the_word(self):
        verdict = rule_seniority(row(title="Principal AI Engineer"), matcher=MATCHER)
        self.assertEqual(verdict.reason, "senior-level word 'principal' in title")

    def test_the_word_list_is_read_from_its_section_only(self):
        """The file quotes the words it deliberately keeps elsewhere; reading
        them would exclude architects and interns."""
        words = load_seniority_words()
        self.assertEqual(words, ["senior", "sr", "staff", "lead", "principal", "head",
                                 "manager", "director", "vp", "vice president", "chief",
                                 "ii", "iii", "iv"])
        for kept_word in ("architect", "intern", "junior", "associate", "i"):
            self.assertNotIn(kept_word, words)

    def test_a_missing_or_empty_word_list_stops_the_run_starting(self):
        import tempfile
        with self.assertRaises(FilterError):
            load_seniority_words(os.path.join(tempfile.gettempdir(), "no-such-file.md"))
        for text in ("# nothing here\n", "## Excluded words\n\nnone listed\n\n## Next\n`senior`\n"):
            fd, path = tempfile.mkstemp(suffix=".md")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            try:
                with self.assertRaises(FilterError):
                    load_seniority_words(path)
            finally:
                os.unlink(path)


class TestTermFamilies(unittest.TestCase):
    """ADR-0038's label. The pool's four headings were read and discarded by
    load_title_pool, so no family reached a row until 2026-09-18."""

    def test_every_shipped_term_belongs_to_exactly_one_family(self):
        """The check that protects the real pool. A term added outside a
        heading, or a heading renamed, shows up here."""
        from src.filters import load_term_families
        terms, _ = load_title_pool()
        families = load_term_families()
        self.assertEqual(len(families), len(terms))
        self.assertEqual(sorted(families), sorted(set(terms)))
        self.assertEqual(sorted(set(families.values())),
                         ["Agentic AI", "LLM and applied AI",
                          "Software engineering", "Traditional AI and ML"])

    def test_the_family_is_the_heading_the_term_sits_under(self):
        from src.filters import load_term_families
        families = load_term_families()
        self.assertEqual(families["agentic"], "Agentic AI")
        self.assertEqual(families["software engineer"], "Software engineering")
        self.assertEqual(families["mlops"], "Traditional AI and ML")

    def test_a_pool_without_headings_has_no_families_rather_than_failing(self):
        """A candidate pool previewed against real postings is a smaller
        document with no headings. That is not a defect."""
        from src.filters import load_term_families
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("## Terms\n\n`ai engineer`\n\n## Known behaviour\n")
        try:
            self.assertEqual(load_term_families(path), {})
        finally:
            os.unlink(path)

    def test_a_term_outside_a_heading_is_a_defect_and_raises(self):
        """Headings present and a term above them means a term nobody can
        name a family for, which is different from a pool with no families."""
        from src.filters import load_term_families
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("## Terms\n\n`orphan term`\n\n### 1. Agentic AI\n\n"
                    "`ai agent`\n\n## Known behaviour\n")
        try:
            with self.assertRaises(FilterError):
                load_term_families(path)
        finally:
            os.unlink(path)

    def test_the_matcher_reports_a_family_for_a_matched_title(self):
        self.assertEqual(MATCHER.family_of(MATCHER.match("Agentic Systems Engineer")),
                         "Agentic AI")
        self.assertIsNone(MATCHER.family_of(None))
        self.assertIsNone(MATCHER.family_of("not a pool term"))


class TestAnnotationVendorFile(unittest.TestCase):
    """ADR-0031: the vendor list is configuration, not a constant. It was a
    tuple in src/filters.py until 2026-09-17."""

    def test_the_names_are_read_from_their_section_only(self):
        """The file quotes `src/filters.py`, `ANNOTATION_VENDORS` and a tool
        path in backticks outside the Vendors section. Reading the whole
        document would turn each of those into a vendor name."""
        names = load_annotation_vendors()
        self.assertEqual(names, ["welo data", "welocalize", "innodata", "aptura",
                                 "welo global", "imerit", "mercor"])
        for not_a_vendor in ("src filters py", "annotation vendors",
                             "tools title pool report py dropped"):
            self.assertNotIn(not_a_vendor, names)

    def test_the_loaded_list_is_what_the_chain_uses(self):
        self.assertEqual(tuple(load_annotation_vendors()), ANNOTATION_VENDORS)
        self.assertFalse(rule_annotation_vendor(row(employer="Welocalize"),
                                                ANNOTATION_VENDORS).keep)

    def test_aptura_is_dropped_by_employer_whatever_its_title(self):
        """The operator's decision of 2026-10-21: Aptura's "... AI Research
        Contributor" postings are AI evaluation task work, kept by the pool's
        `ai research`, so the employer is what drops them. Another employer
        is kept."""
        aptura = row(employer="Aptura", title="Accounting AI Research Contributor")
        verdict = rule_annotation_vendor(aptura, ANNOTATION_VENDORS)
        self.assertFalse(verdict.keep)
        self.assertEqual(verdict.rule, "annotation_vendor")
        self.assertTrue(rule_annotation_vendor(row(employer="ElevenLabs"),
                                               ANNOTATION_VENDORS).keep)

    def test_invisible_technologies_drops_by_title_not_by_employer(self):
        """On the vendor list from 2026-11-09 to 2026-12-25 (ADR-0066, his "3.
        yes."): its coding AI-trainer roles are kept now, its language ones
        drop by the employer-title list. Mutation: "Invisible Technologies is
        dropped by employer"."""
        coding = row(employer="Invisible Technologies",
                     title="Python Coding Specialist - AI Trainer")
        self.assertTrue(rule_annotation_vendor(coding, ANNOTATION_VENDORS).keep)
        self.assertTrue(apply_chain([coding], NOW_ISO, matcher=MATCHER)[0])
        language = row(employer="Invisible Technologies", title="Welsh Language Specialist - AI Trainer")
        _, drops = apply_chain([language], NOW_ISO, matcher=MATCHER)
        self.assertEqual(drops[0]["rule"], "employer_title")

    def test_the_three_of_his_standing_rule_are_dropped_and_their_neighbours_kept(self):
        """His standing rule of 2026-11-09: any employer of AI-training or
        annotation gig work. A talent pool posting engineering roles is not one.
        Mutations: "Welo Global is kept"; "iMerit is kept"; "Mercor is kept"
        (off the list on 2026-12-25 for his two accepted postings, back on
        2026-12-26 as his exception, ADR-0066)."""
        for employer in ("Welo Global", "iMerit Technology", "Mercor"):
            with self.subTest(employer=employer):
                self.assertFalse(rule_annotation_vendor(row(employer=employer, title="AI Trainer"),
                                                        ANNOTATION_VENDORS).keep)
        for employer in ("G2i", "Toptal", "Xperteez Technology"):
            with self.subTest(employer=employer):
                self.assertTrue(rule_annotation_vendor(row(employer=employer), ANNOTATION_VENDORS).keep)

    def test_volga_partners_is_not_dropped_by_employer(self):
        """Added 2026-12-23, removed 2026-12-24: he accepted its "Professional
        & Technical SME | AI Evaluator" on 2026-12-05, and his principle of
        2026-12-24 drops an employer only where none of its postings is good
        for his career. Mutation: "Volga Partners is dropped by employer"."""
        posting = row(employer="Volga Partners", title="Professional & Technical SME | AI Evaluator")
        self.assertTrue(rule_annotation_vendor(posting, ANNOTATION_VENDORS).keep)

    def test_a_missing_or_empty_vendor_list_stops_the_run_starting(self):
        import tempfile
        with self.assertRaises(FilterError):
            load_annotation_vendors(os.path.join(tempfile.gettempdir(), "no-such-file.md"))
        for text in ("# nothing here\n", "## Vendors\n\nnone listed\n\n## Next\n`innodata`\n"):
            fd, path = tempfile.mkstemp(suffix=".md")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            try:
                with self.assertRaises(FilterError):
                    load_annotation_vendors(path)
            finally:
                os.unlink(path)


class TestATitlesWorkplace(unittest.TestCase):
    """Brief 26, item 3: a title saying on site or hybrid is read as the
    stated workplace on every source, only ever to close."""

    def verdict(self, title, location, workplace=None):
        import dataclasses
        from src.filters import ELIGIBILITY, rule_location
        r = dataclasses.replace(row(title=title, location=location), workplace=workplace)
        return rule_location(r, eligibility=ELIGIBILITY)

    def test_an_onsite_title_outside_karachi_is_closed_and_in_karachi_kept(self):
        """HR Ways' No. 987. Mutation: "a title's on-site word is not read"."""
        title = "Full stack developer (React + Django) - Onsite | l Lahore | PKR Salary"
        v = self.verdict(title, "Lahore, Pakistan")
        self.assertFalse(v.keep)
        self.assertIn("title says", v.reason)
        self.assertTrue(self.verdict(title.replace("Lahore", "Karachi"), "Karachi, Pakistan").keep)
        self.assertFalse(self.verdict("Backend Engineer (Hybrid)", "Islamabad, Pakistan").keep)

    def test_a_title_or_a_source_saying_remote_keeps_its_remote_option(self):
        """Mutation: "a title saying remote is closed too"."""
        self.assertTrue(self.verdict("Backend Engineer - Hybrid or Remote", "Lahore, Pakistan").keep)
        self.assertTrue(self.verdict("Backend Engineer - Onsite", "Lahore, Pakistan", workplace="remote").keep)

    def test_office_in_a_title_is_not_a_workplace(self):
        self.assertTrue(self.verdict("Back Office Developer", "Lahore, Pakistan").keep)

    def test_an_empty_list_switches_the_reading_off(self):
        import dataclasses
        from src.filters import ELIGIBILITY, rule_location
        off = dataclasses.replace(ELIGIBILITY, title_onsite_markers=())
        r = row(title="Full stack developer - Onsite", location="Lahore, Pakistan")
        self.assertTrue(rule_location(r, eligibility=off).keep)


class TestTheEmployerLists(unittest.TestCase):
    """ADR-0066: an employer drops whole only where none of its postings is
    good for him; otherwise by employer and title together. Three lists, each
    naming its own rule."""

    def test_a_listed_employer_has_no_posting_among_his_accepted_or_applied_rows(self):
        """ADR-0066's first Confirmation, on made-up stores: a vendor or an
        excluded employer among his taken rows is a hit; a kept employer is
        not, nor one whose name merely contains a listed one. Mutation:
        "the check finds no listed employer among his taken rows"."""
        from src.filters import listed_employers_taken
        taken = [{"identity": "a", "employer": "Welo Global", "title": "AI Trainer"},
                 {"identity": "b", "employer": "EWOR GmbH", "title": "Founding AI Engineer"},
                 {"identity": "c", "employer": "ElevenLabs", "title": "Data Engineer"},
                 {"identity": "d", "employer": "Nodeworthy", "title": "Full Stack Developer"}]
        hits = listed_employers_taken(taken)
        self.assertEqual(sorted((h["list"], h["identity"]) for h in hits),
                         [("annotation_vendor", "a"), ("excluded_employer", "b")])
        self.assertEqual(listed_employers_taken(taken[2:]), [])

    def test_a_recorded_exception_passes_only_the_postings_before_him(self):
        """ADR-0066's first Confirmation, reworded 2026-12-26: Mercor is listed
        with two of its postings among his accepted rows, his decision with
        them before him. Those two pass; a third Mercor posting he takes is a
        hit, and so is a hit no exception names. Mutation: "an exception
        passes every posting of its employer"."""
        from src.filters import listed_employers_taken
        before = [{"identity": "a", "employer": "Mercor", "title": "AI Safety Expert - Red Team - AI Trainer"},
                  {"identity": "b", "employer": "Mercor",
                   "title": "Adversarial AI Specialist - Fully Remote | Upto $22/hr"}]
        self.assertEqual(listed_employers_taken(before), [])
        third = {"identity": "c", "employer": "Mercor", "title": "Machine Learning Engineer"}
        other = {"identity": "d", "employer": "Welo Global", "title": "AI Safety Expert - Red Team - AI Trainer"}
        self.assertEqual(sorted(h["identity"] for h in listed_employers_taken(before + [third, other])),
                         ["c", "d"])

    def test_an_exception_needs_its_titles_words_and_date(self):
        """Mutation: "an exception without its evidence is read"."""
        import json
        import tempfile
        from src.filters import EXCEPTIONS_PATH, load_listed_exceptions
        with open(EXCEPTIONS_PATH, encoding="utf-8") as f:
            doc = json.load(f)
        self.assertIn(("annotation_vendor", "mercor"), load_listed_exceptions())
        for field in ("titles", "words", "decided"):
            bad_doc = json.loads(json.dumps(doc))
            bad_doc["exceptions"][0].pop(field)
            fd, bad = tempfile.mkstemp(suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(bad_doc, f)
            try:
                with self.subTest(field=field), self.assertRaises(FilterError):
                    load_listed_exceptions(bad)
            finally:
                os.unlink(bad)

    def test_a_title_level_drop_matches_only_its_own_employer(self):
        """ADR-0066's second Confirmation: the same title from another
        employer is kept. Mutation: "the employer-title list judges every
        employer's titles"."""
        title = "Welsh Language Specialist - AI Trainer"
        _, drops = apply_chain([row(employer="Invisible Technologies", title=title)], NOW_ISO,
                               matcher=MATCHER)
        self.assertEqual(drops[0]["rule"], "employer_title")
        self.assertIn("employer-title list", drops[0]["reason"])
        kept, _ = apply_chain([row(employer="Acme Labs", title=title)], NOW_ISO, matcher=MATCHER)
        self.assertTrue(kept)

    def test_a_keep_word_keeps_a_listed_employers_title(self):
        """The kinds he took stay: "AI Training Specialist - Python Developer",
        "C# AI Trainer and Data Specialist" and "Professional & Technical SME |
        AI Evaluator | T2". Mutation: "a keep word does not keep a title"."""
        for employer, title in (("Rise Data Labs", "AI Training Specialist - Python Developer"),
                                ("Rise Data Labs", "C# AI Trainer and Data Specialist"),
                                ("Rise Data Labs", "Entry-Level Remote Job - Generative AI Content Reviewer"),
                                ("Volga Partners", "Professional & Technical SME | AI Evaluator | T2"),
                                ("Rise Data Labs", "Python Coding Specialist (Fluent in German) - AI Trainer")):
            with self.subTest(title=title):
                self.assertTrue(apply_chain([row(employer=employer, title=title)], NOW_ISO,
                                            matcher=MATCHER)[0])

    def test_g2i_keeps_its_engineering_roles_and_talent_pools_and_drops_its_gigs(self):
        """His decision of 2026-12-30: no employer dropped whole where it posts
        engineering roles or talent pools. G2i's gig names an engineering title
        too, so its marker wins over the keep word; both its names match.
        Mutations: "a gig marker yields to a keep word"; "G2i is not on the
        employer-title list"."""
        for employer, title in (("G2i Inc.", "Software Engineer, Physics (AI Task Creation)"),
                                ("G2i", "Physics Expert - AI Research Project"),
                                ("G2i Inc.", "Software Engineer, AI Training")):
            with self.subTest(title=title):
                _, drops = apply_chain([row(employer=employer, title=title)], NOW_ISO, matcher=MATCHER)
                self.assertEqual(drops[0]["rule"], "employer_title")
                self.assertIn("a gig", drops[0]["reason"])
        for title in ("DevOps Engineer", "Backend Developer - G2i Talent Pool"):
            with self.subTest(title=title):
                self.assertTrue(apply_chain([row(employer="G2i Inc.", title=title)], NOW_ISO,
                                            matcher=MATCHER)[0])
        self.assertTrue(apply_chain([row(employer="Acme Labs",
                                         title="Software Engineer, Physics (AI Task Creation)")],
                                    NOW_ISO, matcher=MATCHER)[0])

    def test_his_working_languages_are_urdu_and_english(self):
        """His answer of 2026-12-29: "only urdu and english." A Pashto or
        Sindhi trainer role at a listed employer drops by the language set; an
        Urdu one keeps showing. Mutation: "his other languages keep a title"."""
        for title in ("Pashto Language Expert - AI Trainer", "Sindhi Language Specialist - AI Trainer"):
            with self.subTest(title=title):
                _, drops = apply_chain([row(employer="Invisible Technologies", title=title)], NOW_ISO,
                                       matcher=MATCHER)
                self.assertEqual(drops[0]["rule"], "employer_title")
        self.assertTrue(apply_chain([row(employer="Invisible Technologies",
                                         title="Urdu Language Specialist - AI Trainer")],
                                    NOW_ISO, matcher=MATCHER)[0])

    def test_an_employers_other_name_is_matched_as_the_employer(self):
        """ADR-0066's Changes of 2026-12-29: Jobs No. 1007, at "Meridial
        Marketplace, by Invisible". Another employer with the same title is
        kept. Mutation: "an employer's other name is not read"."""
        title = "Mathematics Specialist (Fluent in Spanish - Latin America) - Freelance AI Trainer Project"
        _, drops = apply_chain([row(employer="Meridial Marketplace, by Invisible", title=title)],
                               NOW_ISO, matcher=MATCHER)
        self.assertEqual(drops[0]["rule"], "employer_title")
        self.assertTrue(apply_chain([row(employer="Meridial Labs", title=title)], NOW_ISO,
                                    matcher=MATCHER)[0])

    def test_ewor_is_excluded_by_its_own_list_and_nodeworthy_is_not(self):
        """Mutation: "EWOR is not on the excluded-employer list"."""
        _, drops = apply_chain([row(employer="EWOR GmbH", title="Founding AI Engineer")], NOW_ISO,
                               matcher=MATCHER)
        self.assertEqual(drops[0]["rule"], "excluded_employer")
        self.assertIn("excluded-employer list", drops[0]["reason"])
        self.assertTrue(apply_chain([row(employer="Nodeworthy", title="Full Stack Developer")],
                                    NOW_ISO, matcher=MATCHER)[0])

    def test_each_list_keeps_its_evidence_and_change_log(self):
        """ADR-0031 and ADR-0066: a list without its change log, or an entry
        without its evidence, stops the run starting."""
        import json
        import tempfile
        from src.filters import (EXCLUDED_EMPLOYERS_PATH, TITLE_DROPS_PATH, load_excluded_employers,
                                 load_title_drops)
        for path, loader, change in ((TITLE_DROPS_PATH, load_title_drops, ("changes", [])),
                                     (EXCLUDED_EMPLOYERS_PATH, load_excluded_employers, None)):
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
            if change:
                doc[change[0]] = change[1]
            else:
                doc["employers"][0].pop("evidence")
            fd, bad = tempfile.mkstemp(suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(doc, f)
            try:
                with self.assertRaises(FilterError):
                    loader(bad)
            finally:
                os.unlink(bad)


class TestADR0021CaseSet(unittest.TestCase):
    """ADR-0021's Confirmation, through the whole chain. The first two must be
    admitted, the next five must not, and the last is the one to watch.

    Pool version 3 adds `software engineer`, so "Software Engineer II" now
    matches the pool; the seniority rule is what keeps it out. That departs
    from the record's wording and is raised with the architecture chat."""

    def test_the_two_that_must_be_admitted(self):
        for title in ("AI-Agent Engineer", "Agentic Systems Engineer"):
            self.assertTrue(keep(title=title)[0], title)

    def test_the_five_that_must_not(self):
        for title, rule in (("Storage Engineer", "title"),
                            ("Senior Red Team Operator", "title"),
                            ("Accounts Officer", "title"),
                            ("Sales Executive – Healthcare IT", "title"),
                            ("Software Engineer II", "seniority")):
            kept, drop = keep(title=title)
            self.assertFalse(kept, title)
            self.assertEqual(drop["rule"], rule, title)
        self.assertEqual(MATCHER.match("Software Engineer II"), "software engineer")

    def test_the_one_to_watch(self):
        """"Non-AI Systems Analyst" normalises to contain "ai systems", so
        `ai system` admits it. A false admission, recorded as current
        behaviour so that any change to it is noticed."""
        self.assertEqual(MATCHER.match("Non-AI Systems Analyst"), "ai system")
        self.assertTrue(keep(title="Non-AI Systems Analyst")[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
