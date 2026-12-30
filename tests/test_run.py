"""The fetch run, tested from the brief.

The brief requires three exit codes, a run log carrying every board every run
including zeros, and a TEST_MODE run that leaves production data alone.

No test here touches the network or the real repository.
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import projection as projection_module
from src import run as run_module
from src import storage
from src.airtable import AirtableClient, AirtableConfigError
from src.config import Board, ConfigError
from src.normalise import dumps, iso
from src.filters import TitleMatcher
from src.http_client import HttpClient
from src.private_store import PrivateStore
from src.airtable_sweep import CLASSIFICATION_TABLES, JOBS, SweepClient
from tests.fake_airtable import FakeBase, Response
from src.run import EXIT_OK, EXIT_STOPPED_RESUMABLE, Run, summarise

def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


NOW = datetime(2026, 9, 16, 12, 0, tzinfo=timezone.utc)
# The fetch fixtures' publication date: a day before the moment the suite
# runs, since main() runs on the real clock and the operator's D14 drops a
# posting more than a week old.
RECENT = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(days=1)
MATCHER = TitleMatcher()

GH = Board(platform="greenhouse", slug="careem")
GH2 = Board(platform="greenhouse", slug="globalli")
LV = Board(platform="lever", slug="spreetail", employer_alias="Spreetail")
HIM = Board(platform="himalayas", slug="browse")
HIM_MORNING = Board(platform="himalayas", slug="browse", poll_slots=("morning",))


def him_payload(guids):
    return {"jobs": [{"guid": "https://x.test/%s" % g, "title": "AI Engineer",
                      "applicationLink": "https://x.test/%s" % g, "pubDate": int(RECENT.timestamp())}
                     for g in guids], "nextCursor": None}


def file_url(path):
    return "file:///" + path.replace(os.sep, "/").lstrip("/")


def gh_payload(titles, start=0):
    return {"jobs": [{"id": 1000 + start + i, "title": t,
                      "absolute_url": "https://boards.test/%d" % (1000 + start + i),
                      "first_published": RECENT.isoformat(),
                      "company_name": "Careem",
                      "location": {"name": "Karachi"}}
                     for i, t in enumerate(titles)]}


class FakeResponse:
    def __init__(self, payload, status=200):
        self.status_code = status
        self._payload = payload
        self.headers = {}

    def json(self):
        if isinstance(self._payload, str):
            raise ValueError("not JSON")
        return self._payload

    @property
    def text(self):
        return self._payload if isinstance(self._payload, str) else json.dumps(self._payload)


class FakeSession:
    """Maps a URL fragment to a payload, or to an Exception to raise."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []
        # Each call's headers, beside `calls`: a keyed source's key.
        self.headers = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append(url)
        self.headers.append(headers or {})
        for fragment, value in self.routes.items():
            if fragment in url:
                if isinstance(value, Exception):
                    raise value
                return FakeResponse(value)
        return FakeResponse({"jobs": []})


class FakeAirtable:
    """Stands in for AirtableClient in the run's tests. Records what it is
    given and sends nothing, so no test reaches a live base."""

    CALLS = 3

    def __init__(self):
        self.sent = []
        self.rows_sent = 0
        self.calls_used = self.CALLS

    def upsert(self, records):
        self.sent.extend(records)
        self.rows_sent += len(records)
        return {"created": [], "updated": []}

    def counters(self):
        return {"calls_used": self.CALLS, "rows_sent": self.rows_sent}

    def redact(self, text):
        return text


class MemoryStore:
    """Stands in for PrivateStore in the run's tests that do not look at it:
    reachable, holding nothing, and recording what it is asked to push. Real
    git on every run nearly tripled this file's time on Windows. The tests of
    the private store itself, in TestMain and test_private_store.py, use a
    real bare repository."""

    def __init__(self):
        self.pushed = []
        self.full = []

    def open(self):
        return self

    def save_full(self, path, text, message):
        self.full.append((path, text))
        return "blob"

    def restore(self, paths):
        return []

    def commit_and_push(self, files, message):
        self.pushed.append(files)
        return "commit"

    def close(self):
        pass


def client_for(routes, **kw):
    kw.setdefault("min_interval", 0)
    return HttpClient(session=FakeSession(routes), sleep=lambda s: None, **kw)


class RunHarness(unittest.TestCase):
    """Each test runs in its own directory, so nothing shares state."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cwd = os.getcwd()
        os.chdir(self.dir)

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.dir, ignore_errors=True)


class TestPollSlots(RunHarness):
    """ADR-0048: a source polled no faster than its feed refreshes. Himalayas
    is asked on the morning run only; the evening run skips it and says so."""

    HIM = Board(platform="himalayas", slug="browse", poll_slots=("morning",))

    def run_in(self, slot):
        client = client_for({"careem": gh_payload(["AI Engineer"])})
        log = Run([GH, self.HIM], client, now=NOW, matcher=MATCHER, slot=slot).execute()
        asked = [u for u in client._session.calls if "himalayas" in u]
        entry = next(b for b in log["boards"] if b["board"] == "himalayas:browse")
        return entry, asked, log

    def test_the_evening_run_skips_it_and_says_so(self):
        entry, asked, log = self.run_in("evening")
        self.assertEqual(asked, [], "the evening run asked Himalayas")
        self.assertEqual(entry["status"], "skipped")
        self.assertIn("morning run only", entry["detail"])
        self.assertEqual(log["totals"]["fetched"], 1, "the other board was still polled")

    def test_the_morning_run_asks_it(self):
        entry, asked, _ = self.run_in("morning")
        self.assertTrue(asked)
        self.assertNotEqual(entry["status"], "skipped")

    def test_a_dispatch_or_local_run_asks_every_board(self):
        for slot in (None, "manual"):
            with self.subTest(slot=slot):
                entry, asked, _ = self.run_in(slot)
                self.assertTrue(asked)
                self.assertNotEqual(entry["status"], "skipped")

    def test_the_real_config_polls_himalayas_on_both_runs(self):
        """The operator's yes of 2026-10-03, on the seat's measurement: on the
        morning run alone a Himalayas posting waited a median of 10.2 hours
        to be seen, against Greenhouse's 4.6 twice a day. The skip itself is
        still configuration, tested above with a morning-only board.
        Mutation: "Himalayas goes back to the morning run only"."""
        from src.config import load_boards
        [him] = [b for b in load_boards() if b.platform == "himalayas"]
        self.assertTrue(him.polled_on("morning") and him.polled_on("evening"))
        others = [b for b in load_boards() if b.platform != "himalayas"]
        self.assertTrue(all(b.polled_on("evening") for b in others))


class TestManatalWalk(RunHarness):
    """ADR-0059's first platform: a feed with no dates, read to its end."""

    MN = Board(platform="manatal", slug="premiernx", employer_alias="Premier NX")

    def routes(self):
        from tests.test_adapters import cassette
        return {"premiernx/jobs/?page=1": cassette("manatal-premiernx-page1.json"),
                "premiernx/jobs/?page=2": cassette("manatal-premiernx-page2.json")}

    def test_every_page_is_read_and_the_walk_reaches_the_end(self):
        """The closure test counts a walk that reached the end as having read
        every posting, dated or not."""
        client = client_for(self.routes())
        log = Run([self.MN], client, now=NOW, matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual((entry["status"], entry["fetched"], entry["pages"]), ("ok", 32, 2))
        self.assertEqual(entry["walk"]["stopped_by"], "end")
        self.assertIsNone(entry["oldest_published"])
        self.assertEqual(len(client._session.calls), 2)

    def test_a_posting_repeated_on_a_later_page_is_one_posting(self):
        """ITC Worldwide's pages shift between requests: 477 reads of 338
        distinct postings on 2026-10-04."""
        routes = self.routes()
        page2 = dict(routes["premiernx/jobs/?page=2"])
        page2["results"] = list(page2["results"]) + [routes["premiernx/jobs/?page=1"]["results"][0]]
        routes["premiernx/jobs/?page=2"] = page2
        log = Run([self.MN], client_for(routes), now=NOW, matcher=MATCHER).execute()
        self.assertEqual(log["boards"][0]["fetched"], 32)
        self.assertEqual(log["totals"]["new"], 32)


class TestSmartRecruitersDetails(RunHarness):
    """ADR-0028: a posting's detail is asked for once, ever, when the run
    first sees it."""

    SR = Board(platform="smartrecruiters", slug="OneScreen", employer_alias="OneScreen")

    def routes(self, detail=None):
        from tests.test_adapters import cassette
        listing = cassette("smartrecruiters-onescreen.json")
        listing["content"] = listing["content"][:2]
        listing["totalFound"] = 2
        detail = detail if detail is not None else cassette(
            "smartrecruiters-onescreen-detail.json")
        return {"OneScreen/postings?limit": listing, "OneScreen/postings/": detail}

    def details_asked(self, client):
        return [u for u in client._session.calls if "/postings/" in u]

    def test_each_new_posting_is_asked_for_once_and_never_again(self):
        """ADR-0028's Confirmation: run twice against a board with no new
        postings, and the second run issues no detail request. The first
        stores each posting with its description read, and saves the detail
        with it for the full branch. Mutation: "a posting's detail is asked
        on every run"."""
        first = client_for(self.routes())
        run = Run([self.SR], first, now=NOW, matcher=MATCHER)
        log = run.execute()
        self.assertEqual(len(self.details_asked(first)), 2)
        self.assertEqual((log["boards"][0]["details"], log["boards"][0]["details_failed"]), (2, 0))
        with open(storage.raw_path("smartrecruiters", False, "ats"), encoding="utf-8") as f:
            rows = json.load(f)
        self.assertEqual([r["described"] for r in rows], [True, True])
        self.assertTrue(all("jobAd" in e["posting"] for e in run.full.values()))
        second = client_for(self.routes())
        log = Run([self.SR], second, now=NOW, matcher=MATCHER).execute()
        self.assertEqual(self.details_asked(second), [])
        self.assertEqual(log["boards"][0]["details"], 0)
        self.assertEqual(log["boards"][0]["fetched"], 2)

    def test_a_failed_detail_costs_the_posting_its_description_never_the_board(self):
        """Mutations: "a failed detail fails the board", "the detail is
        never merged into the posting"."""
        import requests
        client = client_for(self.routes(detail=requests.ConnectionError("down")),
                            max_attempts=1)
        log = Run([self.SR], client, now=NOW, matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual((entry["status"], entry["fetched"], entry["details_failed"]),
                         ("ok", 2, 2))
        with open(storage.raw_path("smartrecruiters", False, "ats"), encoding="utf-8") as f:
            rows = json.load(f)
        self.assertEqual([r["described"] for r in rows], [None, None])
        self.assertEqual(rows[0]["url_provenance"], "constructed")


class TestHackerNewsInTheRun(RunHarness):
    """ADR-0063's second wave, first: the month's thread found by a first
    request and read by a second, its posts judged at first sight and stored
    in the private layer, an aggregator's."""

    HN = Board(platform="hackernews", slug="whoishiring")

    def routes(self):
        from tests.test_adapters import cassette
        return {"search_by_date?tags=story,author_whoishiring":
                cassette("hackernews-whoishiring-stories.json"),
                "items/49922569": cassette("hackernews-whoishiring.json")}

    def test_the_thread_is_found_then_read_and_stored_privately(self):
        """Mutations: "the run never follows to the thread", "Hacker News'
        rows reach the public branch"."""
        client = client_for(self.routes())
        log = Run([self.HN], client, now=NOW, matcher=MATCHER).execute()
        self.assertEqual(len(client._session.calls), 2)
        self.assertIn("items/49922569", client._session.calls[1])
        [entry] = log["boards"]
        self.assertEqual((entry["status"], entry["fetched"], entry["parse_problems"]),
                         ("ok", 40, 0))
        self.assertEqual(log["source_class"], {"hackernews": "aggregator"})
        self.assertTrue(os.path.exists(storage.raw_path("hackernews", False, "aggregator")))
        self.assertFalse(os.path.exists(storage.raw_path("hackernews", False, "ats")))

    def test_no_thread_found_fails_the_board_and_no_other(self):
        routes = self.routes()
        stories = routes["search_by_date?tags=story,author_whoishiring"]
        routes["search_by_date?tags=story,author_whoishiring"] = dict(
            stories, hits=[h for h in stories["hits"] if "hired" in h["title"]])
        routes["careem"] = gh_payload(["AI Engineer"])
        log = Run([self.HN, GH], client_for(routes), now=NOW, matcher=MATCHER).execute()
        status = {b["board"]: b["status"] for b in log["boards"]}
        self.assertEqual(status, {"hackernews:whoishiring": "unparseable",
                                  "greenhouse:careem": "ok"})


class TestOnePostingOneRecord(RunHarness):
    """ADR-0003's row of 2026-12-25: Workable lists a posting once per city,
    under one shortcode. The run stores one record, every city kept, counts
    one posting, and keeps it when any city is open to him, as it did city by
    city. Mutation: "the run judges and stores each city's record"."""

    WK = Board(platform="workable", slug="igate-technologies", employer_alias="iGATE Technology")

    def test_one_posting_listed_for_three_cities_is_one_record_and_kept(self):
        import json as _json
        # From this file, not the working directory: run after a module that
        # leaves the working directory in a temporary folder, the path failed.
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "cassettes", "workable-igate-technologies.json"),
                  encoding="utf-8") as f:
            payload = _json.load(f)
        job = dict(payload["jobs"][0], title="AI Engineer",
                   published_on=NOW.strftime("%Y-%m-%d"), telecommuting=False, experience="")
        cities = [("Stockholm", "Stockholm County", "Sweden", "SE"), ("Oslo", "Oslo", "Norway", "NO"),
                  ("Karachi", "Sindh", "Pakistan", "PK")]
        payload = dict(payload, jobs=[dict(job, city=c, state=s, country=n,
                                           locations=[{"city": c, "country": n, "countryCode": code}])
                                      for c, s, n, code in cities])
        log = Run([self.WK], client_for({"workable.com/api/accounts": payload}),
                  now=NOW, matcher=MATCHER).execute()
        self.assertEqual(log["repeats"]["records"], 3)
        self.assertEqual(log["repeats"]["postings"], 1)
        self.assertEqual((log["totals"]["new"], log["totals"]["written_raw"]["workable"]), (1, 1))
        [stored] = storage.read_records(storage.raw_path("workable", False, "ats"))
        self.assertEqual(stored["places"], ["SE", "NO", "PK"])
        self.assertIn("Karachi", stored["location"])
        self.assertEqual(log["totals"]["kept"], 1)
        # The merged posting is what was judged and admitted, every city on it.
        [admitted] = storage.read_records(storage.layout(False)["filtered"])
        self.assertEqual(admitted["places"], ["SE", "NO", "PK"])


class TestJobicyInTheRun(RunHarness):
    """Jobicy, after Hacker News: its feed walked newest first by its
    cursor, page after page, its rows in the private layer."""

    JB = Board(platform="jobicy", slug="jobicy-remote")

    def test_the_walk_follows_the_cursor_to_the_end_and_stores_privately(self):
        """Mutation: "Jobicy's rows reach the public branch"."""
        from tests.test_adapters import cassette
        first = cassette("jobicy-remote.json")
        second = dict(first, jobs=first["jobs"][:5], hasMore=False, nextCursor=None)
        first = dict(first, jobs=first["jobs"][5:])
        routes = {"cursor=": second, "remote-jobs?count=200": first}
        client = client_for(routes)
        log = Run([self.JB], client, now=NOW, matcher=MATCHER).execute()
        self.assertEqual(len(client._session.calls), 2)
        [entry] = log["boards"]
        self.assertEqual((entry["status"], entry["fetched"], entry["pages"]), ("ok", 30, 2))
        self.assertEqual(log["source_class"], {"jobicy": "aggregator"})
        self.assertTrue(os.path.exists(storage.raw_path("jobicy", False, "aggregator")))


class TestRemoteOKInTheRun(RunHarness):
    """RemoteOK, after Jobicy: one request, its notice passed over, its rows
    in the private layer."""

    def test_one_request_and_its_rows_stored_privately(self):
        """Mutation: "RemoteOK's rows reach the public branch"."""
        from tests.test_adapters import cassette
        client = client_for({"remoteok.com/api": cassette("remoteok-feed.json")})
        board = Board(platform="remoteok", slug="remoteok-feed")
        log = Run([board], client, now=NOW, matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual((len(client._session.calls), entry["fetched"], entry["parse_problems"]),
                         (1, 29, 0))
        self.assertEqual(log["source_class"], {"remoteok": "aggregator"})
        self.assertTrue(os.path.exists(storage.raw_path("remoteok", False, "aggregator")))

    def test_the_run_logs_what_the_feed_sent_beside_what_parsed(self):
        """Brief 25, item 3: the window check compares the items a feed sent,
        its legal notice among them, with the window. Mutation: "the run does
        not log what a feed sent"."""
        from tests.test_adapters import cassette
        payload = cassette("remoteok-feed.json")
        client = client_for({"remoteok.com/api": payload})
        log = Run([Board(platform="remoteok", slug="remoteok-feed")], client, now=NOW,
                  matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual((entry["served"], entry["fetched"]), (len(payload), len(payload) - 1))


class TestPythonOrgInTheRun(RunHarness):
    """Python.org's job board: its RSS fetched as text, decoded, its rows in
    the private layer, and none dropped for having no date."""

    def test_the_feed_is_fetched_as_text_and_stored_privately_undated(self):
        """Mutation: "Python.org's rows reach the public branch". Mutation:
        "Python.org's boards are configured and not polled"."""
        from tests.test_adapters import PYTHONORG_RSS
        client = client_for({"python.org/jobs/feed": PYTHONORG_RSS})
        board = Board(platform="pythonorg", slug="pythonorg-feed")
        log = Run([board], client, now=NOW, matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual((entry["status"], entry["fetched"]), ("ok", 1))
        self.assertEqual(log["source_class"], {"pythonorg": "aggregator"})
        path = storage.raw_path("pythonorg", False, "aggregator")
        self.assertTrue(os.path.exists(path))


class TestHasjobInTheRun(RunHarness):
    """Hasjob: its Atom feed fetched as text, decoded, its rows in the
    private layer."""

    def test_the_feed_is_fetched_as_text_and_stored_privately(self):
        """Mutation: "Hasjob's rows reach the public branch". Mutation:
        "Hasjob's boards are configured and not polled"."""
        from tests.test_adapters import HASJOB_ATOM
        client = client_for({"hasjob.co/feed": HASJOB_ATOM})
        board = Board(platform="hasjob", slug="hasjob-feed")
        log = Run([board], client, now=NOW, matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual((entry["status"], entry["fetched"]), ("ok", 1))
        self.assertEqual(log["source_class"], {"hasjob": "aggregator"})
        self.assertTrue(os.path.exists(storage.raw_path("hasjob", False, "aggregator")))


class TestStartupJobsInTheRun(RunHarness):
    """Startup.jobs through its keyed API: its key from the environment, in
    its header; without it the board is not polled and says why; its rows
    private."""

    def test_without_its_key_the_board_says_so_and_nothing_is_asked(self):
        """An ended or missing key stops this source alone. Mutation: "a
        keyed source is polled without its key"."""
        from unittest import mock
        from tests.test_adapters import cassette
        client = client_for({"api.startup.jobs": cassette("startupjobs-remote.json")})
        board = Board(platform="startupjobs", slug="sj-workplace-remote")
        with mock.patch.dict(os.environ, {"STARTUP_JOBS_API_KEY": ""}):
            log = Run([board], client, now=NOW, matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual(entry["status"], "failed")
        self.assertIn("STARTUP_JOBS_API_KEY", entry["detail"])
        self.assertEqual(client._session.calls, [])

    def test_with_its_key_it_is_asked_with_it_and_stored_privately(self):
        """Mutation: "Startup.jobs' rows reach the public branch". Mutation:
        "Startup.jobs' boards are configured and not polled"."""
        from unittest import mock
        from tests.test_adapters import cassette
        client = client_for({"api.startup.jobs": cassette("startupjobs-remote.json")})
        board = Board(platform="startupjobs", slug="sj-workplace-remote")
        with mock.patch.dict(os.environ, {"STARTUP_JOBS_API_KEY": "sk_FAKEKEY"}):
            log = Run([board], client, now=NOW, matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual((entry["status"], entry["fetched"] > 0), ("ok", True))
        self.assertEqual(client._session.headers[0]["Authorization"], "Bearer sk_FAKEKEY")
        self.assertNotIn("sk_FAKEKEY", json.dumps(log))
        self.assertEqual(log["source_class"], {"startupjobs": "aggregator"})
        self.assertTrue(os.path.exists(storage.raw_path("startupjobs", False, "aggregator")))


class TestWeWorkRemotelyInTheRun(RunHarness):
    """We Work Remotely, last: its RSS fetched as text through the shared
    client, decoded by its adapter, its rows in the private layer."""

    def test_the_feed_is_fetched_as_text_and_stored_privately(self):
        """Mutations: "We Work Remotely's feed is fetched as JSON", "We Work
        Remotely's rows reach the public branch"."""
        from tests.test_adapters import WWR_RSS
        client = client_for({"remote-jobs.rss": WWR_RSS})
        board = Board(platform="weworkremotely", slug="wwr-feed")
        log = Run([board], client, now=NOW, matcher=MATCHER).execute()
        [entry] = log["boards"]
        self.assertEqual((entry["status"], entry["fetched"]), ("ok", 1))
        self.assertEqual(log["source_class"], {"weworkremotely": "aggregator"})
        self.assertTrue(os.path.exists(storage.raw_path("weworkremotely", False, "aggregator")))


class TestTheRunLogsCommit(RunHarness):
    """ADR-0063: every run log names the commit that ran it, so a dropped
    posting's reason can be recomputed under the rules of its day."""

    def run_log(self):
        client = client_for({"careem": gh_payload(["AI Engineer"])})
        return Run([GH], client, now=NOW, matcher=MATCHER).execute()

    def test_on_the_workflow_it_is_the_workflows_commit(self):
        """Mutations: "the run log names no commit", "GITHUB_SHA is not
        read"."""
        from unittest import mock
        with mock.patch.dict(os.environ, {"GITHUB_SHA": "A" * 40}):
            self.assertEqual(self.run_log()["commit"], "a" * 40)

    def test_elsewhere_it_is_the_checkouts_own(self):
        """A value that is not a commit is not trusted: the checkout's HEAD
        is read instead, here this repository's."""
        from unittest import mock
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=storage.CODE_ROOT,
                              capture_output=True, text=True).stdout.strip()
        for value in ("", "not-a-sha"):
            with self.subTest(value=value), mock.patch.dict(os.environ, {"GITHUB_SHA": value}):
                self.assertEqual(self.run_log()["commit"], head)
                self.assertEqual(len(head), 40)


class TestAshbyRepublish(RunHarness):
    """ADR-0052's row of 2026-10-09: Ashby's `publishedAt` is the last
    publication, so a republish of the same posting moves it, and the first
    value seen must be kept. The run keeps it: only an identity it has not
    seen is stored, and the seen store keeps the first date it recorded."""

    AB = Board(platform="ashby", slug="Overjet", employer_alias="Overjet")

    def board(self, published):
        """Overjet's Egypt posting, retitled into the pool and placed in
        Lahore so the rules keep it when it is fresh."""
        from tests.test_adapters import EGYPT_AND_PAKISTAN, cassette
        [entry] = [j for j in cassette("ashby-overjet.json")["jobs"]
                   if j["id"] == EGYPT_AND_PAKISTAN]
        entry = dict(entry, title="AI Engineer", location="Lahore, Pakistan",
                     secondaryLocations=[], publishedAt=published)
        return {"job-board/Overjet": {"apiVersion": "1", "jobs": [entry]}}

    def stored(self, run):
        with open(storage.raw_path("ashby", False, "ats"), encoding="utf-8") as f:
            raw = json.load(f)
        filtered = []
        # Written only once a posting is kept.
        if os.path.exists(run.paths["filtered"]):
            with open(run.paths["filtered"], encoding="utf-8") as f:
                filtered = json.load(f)
        with open(run.paths["seen"], encoding="utf-8") as f:
            seen = json.load(f)
        return raw, filtered, seen

    def test_a_republished_posting_keeps_its_first_date(self):
        """Mutations: "a posting seen again is stored again", "the seen
        store takes a republished date"."""
        first = iso(NOW - timedelta(days=1))
        run = Run([self.AB], client_for(self.board(first)), now=NOW, matcher=MATCHER)
        log = run.execute()
        self.assertEqual((log["totals"]["new"], log["totals"]["kept"]), (1, 1))
        later = NOW + timedelta(days=3)
        run = Run([self.AB], client_for(self.board(iso(later - timedelta(hours=2)))),
                  now=later, matcher=MATCHER)
        log = run.execute()
        self.assertEqual((log["totals"]["fetched"], log["totals"]["new"]), (1, 0))
        raw, filtered, seen = self.stored(run)
        self.assertEqual([r["published_at"] for r in raw], [first])
        self.assertEqual([r["published_at"] for r in filtered], [first])
        [entry] = seen.values()
        self.assertEqual(entry["published_at"], first)

    def test_a_posting_too_old_at_first_sight_stays_dropped_when_republished(self):
        """ADR-0052: judged once, at first sight. A republish dates it after
        its first sight, which would pass the age rule if it were judged
        again."""
        old = iso(NOW - timedelta(days=30))
        run = Run([self.AB], client_for(self.board(old)), now=NOW, matcher=MATCHER)
        log = run.execute()
        self.assertEqual((log["totals"]["new"], log["totals"]["kept"]), (1, 0))
        later = NOW + timedelta(days=3)
        run = Run([self.AB], client_for(self.board(iso(later - timedelta(hours=2)))),
                  now=later, matcher=MATCHER)
        run.execute()
        raw, filtered, _ = self.stored(run)
        self.assertEqual([r["published_at"] for r in raw], [old])
        self.assertEqual(filtered, [])


class TestNormalRun(RunHarness):
    def test_writes_both_layers_and_logs_every_board(self):
        client = client_for({"careem": gh_payload(["AI Engineer", "Chief Happiness Officer"]),
                             "globalli": gh_payload(["Data Scientist"], start=50)})
        log = Run([GH, GH2], client, now=NOW, matcher=MATCHER).execute()

        self.assertEqual(log["totals"]["fetched"], 3)
        self.assertEqual(log["totals"]["new"], 3)
        self.assertEqual(log["totals"]["kept"], 2, "the happiness officer is dropped")
        self.assertEqual(log["totals"]["written_raw"], {"greenhouse": 3})
        self.assertEqual(log["totals"]["written_filtered"], 2)
        self.assertEqual(len(storage.read_records("data/fetch-all/greenhouse.json")), 3)
        self.assertEqual(len(storage.read_records("data/filtered.json")), 2)

    def test_a_board_returning_zero_still_gets_a_line(self):
        """A board returning nothing for a week is a broken adapter, and
        without a zero logged it looks like a quiet market."""
        client = client_for({"careem": gh_payload(["AI Engineer"]),
                             "globalli": {"jobs": []}})
        log = Run([GH, GH2], client, now=NOW, matcher=MATCHER).execute()
        lines = {b["board"]: b for b in log["boards"]}
        self.assertEqual(set(lines), {"greenhouse:careem", "greenhouse:globalli"})
        self.assertEqual(lines["greenhouse:globalli"]["fetched"], 0)
        self.assertEqual(lines["greenhouse:globalli"]["status"], "ok")

    def test_drops_are_attributed_per_board_and_per_rule(self):
        client = client_for({"careem": gh_payload(["Chief Happiness Officer"]),
                             "globalli": gh_payload(["AI Engineer"], start=50)})
        log = Run([GH, GH2], client, now=NOW, matcher=MATCHER).execute()
        lines = {b["board"]: b for b in log["boards"]}
        self.assertEqual(lines["greenhouse:careem"]["drops"], {"title": 1})
        self.assertEqual(lines["greenhouse:globalli"]["drops"], {})
        self.assertEqual(log["totals"]["drops"]["title"], 1)

    def test_request_counts_are_reported_per_source(self):
        """ADR-0028: this log is what sets the real ceiling later."""
        client = client_for({"careem": gh_payload(["AI Engineer"]),
                             "spreetail": []})
        log = Run([GH, LV], client, now=NOW, matcher=MATCHER).execute()
        self.assertEqual(log["requests"]["by_source"], {"greenhouse": 1, "lever": 1})
        self.assertEqual(log["requests"]["budget"], 400)

    def test_a_second_run_with_no_changes_writes_nothing_new(self):
        """The brief's check, end to end."""
        payload = gh_payload(["AI Engineer"])
        Run([GH], client_for({"careem": payload}), now=NOW, matcher=MATCHER).execute()
        before = read_text("data/fetch-all/greenhouse.json")

        log = Run([GH], client_for({"careem": payload}), now=NOW, matcher=MATCHER).execute()
        after = read_text("data/fetch-all/greenhouse.json")

        self.assertEqual(log["totals"]["new"], 0)
        self.assertEqual(before, after)

    def test_first_seen_survives_the_second_run(self):
        payload = gh_payload(["AI Engineer"])
        Run([GH], client_for({"careem": payload}), now=NOW, matcher=MATCHER).execute()
        seen_first = json.loads(read_text("data/seen.json"))
        later = datetime(2026, 10, 1, tzinfo=timezone.utc)
        Run([GH], client_for({"careem": payload}), now=later, matcher=MATCHER).execute()
        seen_second = json.loads(read_text("data/seen.json"))
        key = list(seen_first)[0]
        self.assertEqual(seen_first[key]["first_seen"], seen_second[key]["first_seen"])
        self.assertNotEqual(seen_second[key]["last_seen"], seen_second[key]["first_seen"])


class TestFailureHandling(RunHarness):
    def test_one_dead_board_does_not_cost_the_others(self):
        client = client_for({"careem": OSError("connection reset"),
                             "globalli": gh_payload(["AI Engineer"], start=50)},
                            max_attempts=1)
        run = Run([GH, GH2], client, now=NOW, matcher=MATCHER)
        log = run.execute()
        lines = {b["board"]: b for b in log["boards"]}
        self.assertEqual(lines["greenhouse:careem"]["status"], "failed",
                         "a transport failure is the board's, not ours")
        self.assertEqual(lines["greenhouse:globalli"]["fetched"], 1)
        self.assertEqual(run.exit_code(), EXIT_OK)

    def test_an_unparseable_payload_stops_that_board_only(self):
        client = client_for({"careem": {"postings": []},
                             "globalli": gh_payload(["AI Engineer"], start=50)})
        log = Run([GH, GH2], client, now=NOW, matcher=MATCHER).execute()
        lines = {b["board"]: b for b in log["boards"]}
        self.assertEqual(lines["greenhouse:careem"]["status"], "unparseable")
        self.assertEqual(lines["greenhouse:globalli"]["fetched"], 1)

    def test_budget_exhaustion_stops_the_run_and_names_what_was_missed(self):
        """Exit 2: stopped deliberately and resumable, not a failure."""
        client = client_for({"careem": gh_payload(["AI Engineer"]),
                             "globalli": gh_payload(["Data Scientist"], start=50)},
                            budget=1)
        run = Run([GH, GH2], client, now=NOW, matcher=MATCHER)
        log = run.execute()
        self.assertEqual(run.exit_code(), EXIT_STOPPED_RESUMABLE)
        self.assertIsNotNone(log["stopped"])
        lines = {b["board"]: b for b in log["boards"]}
        self.assertEqual(lines["greenhouse:globalli"]["status"], "not reached")

    def test_one_platforms_open_breaker_leaves_the_next_platform_read(self):
        """The run of 2026-10-14T03:47Z: five boards of one platform refused
        in a row, and the run's one breaker left every board of the platform
        after them unread. Here two Greenhouse boards fail with the threshold
        at two: Greenhouse's third board is refused unasked, the Lever board
        after it is read, and the run still says it stopped. Mutation: "an
        open breaker ends the run"."""
        gh3 = Board(platform="greenhouse", slug="brkz")
        client = client_for({"careem": OSError("refused"), "globalli": OSError("refused"),
                             "brkz": gh_payload(["AI Engineer"], start=80),
                             "spreetail": [{"id": "lv1", "text": "Machine Learning Engineer",
                                            "hostedUrl": "https://jobs.lever.co/spreetail/lv1",
                                            "createdAt": 1789018446882,
                                            "categories": {"location": "Karachi"}}]},
                            max_attempts=1, breaker_threshold=2)
        run = Run([GH, GH2, gh3, LV], client, now=NOW, matcher=MATCHER)
        log = run.execute()
        lines = {b["board"]: b for b in log["boards"]}
        self.assertEqual(lines["greenhouse:brkz"]["status"], "not reached")
        self.assertNotIn("brkz", " ".join(client._session.calls))
        self.assertEqual((lines["lever:spreetail"]["status"], lines["lever:spreetail"]["fetched"]),
                         ("ok", 1))
        self.assertEqual(log["stopped"], "circuit open for greenhouse after 2 consecutive failures")
        self.assertEqual(run.exit_code(), EXIT_STOPPED_RESUMABLE)

    def test_work_reached_before_the_stop_is_still_written(self):
        """Stopping must not discard what the run already has."""
        client = client_for({"careem": gh_payload(["AI Engineer"]),
                             "globalli": gh_payload(["Data Scientist"], start=50)},
                            budget=1)
        log = Run([GH, GH2], client, now=NOW, matcher=MATCHER).execute()
        self.assertEqual(log["totals"]["written_raw"], {"greenhouse": 1})
        self.assertEqual(len(storage.read_records("data/fetch-all/greenhouse.json")), 1)


class TestSourceRouting(RunHarness):
    def test_each_source_writes_its_own_file(self):
        """ADR-0020: a row's provenance is its filename."""
        client = client_for({
            "careem": gh_payload(["AI Engineer"]),
            "spreetail": [{"id": "lv1", "text": "Machine Learning Engineer",
                           "hostedUrl": "https://jobs.lever.co/spreetail/lv1",
                           "createdAt": 1789018446882,
                           "categories": {"location": "Karachi"}}]})
        log = Run([GH, LV], client, now=NOW, matcher=MATCHER).execute()
        self.assertEqual(log["totals"]["written_raw"], {"greenhouse": 1, "lever": 1})
        gh_rows = storage.read_records("data/fetch-all/greenhouse.json")
        lv_rows = storage.read_records("data/fetch-all/lever.json")
        self.assertEqual({r["source"] for r in gh_rows}, {"greenhouse"})
        self.assertEqual({r["source"] for r in lv_rows}, {"lever"})

    def test_lever_rows_carry_their_derived_employer_and_provenance(self):
        client = client_for({"spreetail": [
            {"id": "lv1", "text": "AI Engineer",
             "hostedUrl": "https://jobs.lever.co/spreetail/lv1",
             "createdAt": 1789018446882, "categories": {"location": "Karachi"}}]})
        Run([LV], client, now=NOW, matcher=MATCHER).execute()
        row = storage.read_records("data/fetch-all/lever.json")[0]
        self.assertEqual(row["employer"], "Spreetail")
        self.assertEqual(row["employer_provenance"], "slug")
        self.assertTrue(row["published_meaning_unconfirmed"])


class TestTheBackfillInsideARun(RunHarness):
    """ADR-0030, wired into the run on 2026-09-18 so the filtered layer tracks
    the rules without anyone remembering after a pool change.

    The audit before wiring it found two ways it could do harm. Both are
    tested here, because both are silent failures."""

    def test_a_run_heals_a_gap_the_normal_write_path_cannot(self):
        """The situation the backfill exists for: the posting is in the raw
        layer and in the seen store, so no run will ever offer it again, and
        the rules now admit it."""
        payload = gh_payload(["AI Engineer"])
        Run([GH], client_for({"careem": payload}), now=NOW, matcher=MATCHER).execute()
        self.assertEqual(len(storage.read_records("data/filtered.json")), 1)

        # Delete the row from the filtered layer, leaving raw and seen intact.
        # That is exactly the shape a widened pool produces.
        storage.write_atomic("data/filtered.json", storage.dumps([]))

        log = Run([GH], client_for({"careem": payload}), now=NOW,
                  matcher=MATCHER).execute()
        self.assertEqual(len(storage.read_records("data/filtered.json")), 1,
                         "the run did not heal the gap")
        self.assertEqual(log["totals"]["backfilled"], 1)
        self.assertEqual(log["totals"]["written_filtered"], 0,
                         "the row came from the backfill, not the normal path")

    def test_the_backfill_count_is_reported_apart_from_the_run_s_own_writes(self):
        """The first audit finding. If these were one number, a broken write
        path would read as a healthy run: the backfill would quietly write the
        same rows and nothing would say so."""
        payload = gh_payload(["AI Engineer"])
        log = Run([GH], client_for({"careem": payload}), now=NOW,
                  matcher=MATCHER).execute()
        totals = log["totals"]
        for key in ("backfilled", "backfilled_public", "backfilled_local"):
            self.assertIn(key, totals)
        # A first run writes through the normal path, so the backfill finds
        # nothing. That is the healthy shape and it must be distinguishable.
        self.assertEqual(totals["written_filtered"], 1)
        self.assertEqual(totals["backfilled"], 0)
        self.assertIn("backfilled:", summarise(log))

    def test_a_test_run_backfills_test_paths_and_never_production(self):
        """The second audit finding, and the more dangerous one. The backfill
        inherits the run's paths; if it ever read the production layout while
        in test mode it would heal, or corrupt, production from a test."""
        payload = gh_payload(["AI Engineer"])
        Run([GH], client_for({"careem": payload}), now=NOW, matcher=MATCHER).execute()
        production = read_text("data/filtered.json")

        # A gap in production that only a backfill could close.
        storage.write_atomic("data/filtered.json", storage.dumps([]))

        Run([GH], client_for({"careem": gh_payload(["AI Engineer"], start=77)}),
            now=NOW, test_mode=True, matcher=MATCHER).execute()

        self.assertEqual(read_text("data/filtered.json"),
                         storage.dumps([]),
                         "a test run's backfill reached production")
        self.assertNotEqual(read_text("data/filtered.json"), production)
        self.assertTrue(os.path.exists("data/test/filtered.json"))

    def test_an_aggregator_row_is_never_backfilled_into_the_public_file(self):
        """ADR-0020 through the run's own backfill, not the tool's."""
        client = client_for({"careem": gh_payload(["AI Engineer"])})
        Run([GH], client, now=NOW, matcher=MATCHER).execute()
        storage.write_atomic("data/filtered.json", storage.dumps([]))
        storage.write_atomic("data/fetch-all-local/himalayas.json", storage.dumps(
            [dict(storage.read_records("data/fetch-all/greenhouse.json")[0],
                  identity="himalayas:1", source="himalayas",
                  board_id="himalayas:browse")]))

        log = Run([GH], client_for({"careem": gh_payload(["AI Engineer"])}),
                  now=NOW, matcher=MATCHER).execute()
        public = [r["source"] for r in storage.read_records("data/filtered.json")]
        self.assertNotIn("himalayas", public)
        self.assertEqual(log["totals"]["backfilled_local"], 1)


class TestTestMode(RunHarness):
    def test_test_mode_leaves_production_files_untouched(self):
        """The brief's check."""
        payload = gh_payload(["AI Engineer"])
        Run([GH], client_for({"careem": payload}), now=NOW, matcher=MATCHER).execute()
        production = read_text("data/fetch-all/greenhouse.json")

        client = client_for({"careem": gh_payload(["Data Scientist"], start=99)})
        Run([GH], client, now=NOW, test_mode=True, matcher=MATCHER).execute()

        self.assertEqual(read_text("data/fetch-all/greenhouse.json"),
                         production)
        self.assertTrue(os.path.exists("data/test/fetch-all/greenhouse.json"))
        self.assertEqual(len(storage.read_records("data/test/fetch-all/greenhouse.json")), 1)

    def test_test_mode_isolates_the_filtered_layer_and_the_seen_store(self):
        """Isolating only the raw file is not isolation: a test run that
        rewrote the production seen store would re-date first_seen for every
        posting, and one that appended to production filtered.json would put
        test rows in front of the operator."""
        payload = gh_payload(["AI Engineer"])
        Run([GH], client_for({"careem": payload}), now=NOW, matcher=MATCHER).execute()
        filtered_before = read_text("data/filtered.json")
        seen_before = read_text("data/seen.json")

        client = client_for({"careem": gh_payload(["Machine Learning Engineer"], start=99)})
        Run([GH], client, now=NOW, test_mode=True, matcher=MATCHER).execute()

        self.assertEqual(read_text("data/filtered.json"), filtered_before)
        self.assertEqual(read_text("data/seen.json"), seen_before)
        self.assertTrue(os.path.exists("data/test/filtered.json"))
        self.assertTrue(os.path.exists("data/test/seen.json"))


class TestMain(unittest.TestCase):
    """The entry point the workflow calls, end to end against a throwaway
    repository and a fake network. Never the real repository, never a board.

    `fresh_machine` is what a GitHub runner starts with: the repository and
    its branches, and no working copies under data/."""

    def setUp(self):
        # main() reads TEST_MODE from the environment. These tests must not
        # inherit it: run 35236457737 set it for the whole job, so the test
        # step saw TEST_MODE=1 and seven of these tests failed on GitHub while
        # passing on every machine without it.
        self.env_test_mode = os.environ.pop("TEST_MODE", None)
        # Inside the workflow's test step GITHUB_OUTPUT is set; a test must
        # never write that step's outputs.
        self.env_output = os.environ.pop("GITHUB_OUTPUT", None)
        # The workflow sets RUN_SLOT on its Fetch step only; a test must not
        # inherit one.
        self.env_slot = os.environ.pop("RUN_SLOT", None)
        self.dir = tempfile.mkdtemp()
        self.cwd = os.getcwd()
        os.chdir(self.dir)
        self.real = (storage.REPO_ROOT, storage.commit_files, storage.restore_from_branch,
                     run_module.load_boards, run_module.HttpClient,
                     run_module.make_airtable_client, run_module.make_private_store,
                     run_module.make_sweep_client, run_module.make_health_client)
        storage.REPO_ROOT = self.dir
        subprocess.run(["git", "init", "-q"], cwd=self.dir)
        self.payload = gh_payload(["AI Engineer"])
        run_module.load_boards = lambda: [GH]
        self.him = him_payload(["h1"])
        self.sessions = []

        def http(**kw):
            client = client_for({"careem": self.payload, "himalayas": self.him})
            self.sessions.append(client._session)
            return client
        run_module.HttpClient = http
        # A committing run now projects. No test may reach a live base, so the
        # client is a fake that records what it is given.
        self.airtable = []
        self.airtable_asked = []

        def fake_client(test_mode, used_this_month):
            self.airtable_asked.append((test_mode, used_this_month))
            client = FakeAirtable()
            self.airtable.append(client)
            return client
        run_module.make_airtable_client = fake_client
        # ADR-0047. Tests that look at the private store switch to a local
        # bare repository reached through a file URL, so git itself is
        # exercised and nothing can reach GitHub; the rest get MemoryStore.
        self.private = os.path.join(self.dir, "private.git")
        subprocess.run(["git", "init", "-q", "--bare", self.private], check=True)
        run_module.make_private_store = lambda test_mode: MemoryStore()
        # ADR-0050's sweep reaches a base with nothing in it. The tests of
        # the sweep itself, in test_sweep.py, seed one.
        self.base = FakeBase(jobs_tables={"tblJOBSFAKE000001"})
        self.swept = []

        def fake_sweep_client(test_mode, used_this_month):
            tables = {JOBS: "tblJOBSFAKE000001"}
            tables.update({t: "tblCOPY%s" % str(i).zfill(10) for i, t in
                           enumerate(CLASSIFICATION_TABLES)})
            client = SweepClient("patFAKE.0000", "appFAKEBASE000001", tables,
                                 used_this_month=used_this_month, session=self.base,
                                 min_interval=0, sleep=lambda s: None)
            self.swept.append((test_mode, used_this_month))
            return client
        run_module.make_sweep_client = fake_sweep_client
        # The health table: none unless a test gives one, so no test can reach
        # a live table through a secret in the machine's environment.
        self.health = None
        self.health_asked = []

        def fake_health_client(test_mode, used_this_month):
            self.health_asked.append((test_mode, used_this_month))
            return self.health
        run_module.make_health_client = fake_health_client

    def tearDown(self):
        (storage.REPO_ROOT, storage.commit_files, storage.restore_from_branch,
         run_module.load_boards, run_module.HttpClient,
         run_module.make_airtable_client, run_module.make_private_store,
         run_module.make_sweep_client, run_module.make_health_client) = self.real
        os.environ.pop("TEST_MODE", None)
        if self.env_test_mode is not None:
            os.environ["TEST_MODE"] = self.env_test_mode
        os.environ.pop("GITHUB_OUTPUT", None)
        if self.env_output is not None:
            os.environ["GITHUB_OUTPUT"] = self.env_output
        os.environ.pop("RUN_SLOT", None)
        if self.env_slot is not None:
            os.environ["RUN_SLOT"] = self.env_slot
        os.chdir(self.cwd)
        shutil.rmtree(self.dir, ignore_errors=True)

    def private_store(self, test_mode, url=None):
        url = url or file_url(self.private)
        return PrivateStore("someone/private-thing", "github_pat_FAKE0123456789",
                            test_mode=test_mode, url_for=lambda repo: url)

    def in_private(self, branch, path):
        p = subprocess.run(["git", "--git-dir", self.private, "show", "%s:%s" % (branch, path)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, "private %s:%s is missing" % (branch, path))
        return json.loads(p.stdout)

    def private_branches(self):
        p = subprocess.run(["git", "--git-dir", self.private, "branch",
                            "--format=%(refname:short)"], capture_output=True, text=True)
        return sorted(p.stdout.split())

    def main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_module.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def git(self, *args):
        p = subprocess.run(["git"] + list(args), cwd=self.dir, capture_output=True,
                           text=True, encoding="utf-8")
        return p.returncode, p.stdout.strip()

    def on_branch(self, branch, path):
        code, text = self.git("show", "%s:%s" % (branch, path))
        self.assertEqual(code, 0, "%s:%s is missing" % (branch, path))
        return text

    def identities(self, branch):
        return [r["identity"] for r in json.loads(self.on_branch(branch, "fetch-all/greenhouse.json"))]

    def last_run_log(self, test_mode=False):
        d = storage.layout(test_mode)["runlog_dir"]
        with open(os.path.join(d, sorted(os.listdir(d))[-1]), encoding="utf-8") as f:
            return json.load(f)

    def fresh_machine(self):
        shutil.rmtree("data", ignore_errors=True)

    # ------------------------------------------------ state across machines
    def test_a_fresh_machine_continues_from_the_branch(self):
        self.assertEqual(self.main()[0], EXIT_OK)
        _, first = self.git("rev-parse", "data")
        raw_before = self.on_branch("data", "fetch-all/greenhouse.json")
        seen_before = json.loads(self.on_branch("data", "seen.json"))

        self.fresh_machine()
        code, out, _ = self.main()
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(self.last_run_log()["totals"]["new"], 0,
                         "the second run did not know what the first stored")
        self.assertEqual(self.on_branch("data", "fetch-all/greenhouse.json"), raw_before)
        seen_after = json.loads(self.on_branch("data", "seen.json"))
        for identity, entry in seen_before.items():
            self.assertEqual(seen_after[identity]["first_seen"], entry["first_seen"],
                             "first_seen was re-dated")
        self.assertEqual(self.git("rev-parse", "data^")[1], first,
                         "the second commit does not continue the first")
        self.assertIn("restored from the data branch", out)

    def test_a_posting_a_board_stops_sending_stays_on_the_branch(self):
        """ADR-0003 on a machine with no working copies. Without the restore
        the second commit is a snapshot of one run, and history is deleted."""
        self.payload = gh_payload(["AI Engineer", "ML Engineer"])
        self.main()
        self.fresh_machine()
        self.payload = gh_payload(["ML Engineer", "Data Engineer"], start=1)
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertEqual(self.identities("data"),
                         ["greenhouse:1000", "greenhouse:1001", "greenhouse:1002"])

    def test_a_no_commit_run_neither_reads_nor_writes_the_branch(self):
        self.main()
        _, before = self.git("rev-parse", "data")
        self.fresh_machine()
        code, out, _ = self.main("--no-commit")
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(self.git("rev-parse", "data")[1], before)
        self.assertEqual(self.last_run_log()["totals"]["new"], 1,
                         "a no-commit run read the branch")
        self.assertNotIn("restored", out)

    # ------------------------------------------------------------ test mode
    def test_test_mode_commits_to_its_own_branch_and_never_to_production(self):
        """The handoff believed a test_mode dispatch left production alone. It
        did not: test files were committed to production paths on `data`."""
        self.main()
        _, production = self.git("rev-parse", "data")
        self.payload = gh_payload(["Data Scientist"], start=99)
        self.assertEqual(self.main("--test-mode")[0], EXIT_OK)
        self.assertEqual(self.git("rev-parse", "data")[1], production)
        self.assertIn("greenhouse:1099", self.identities("data-test"))
        self.assertNotIn("greenhouse:1099", self.identities("data"))

    def test_the_environment_variable_selects_test_mode(self):
        """The workflow selects test mode with TEST_MODE=1, not the flag, and
        nothing tested that route until run 35236457737."""
        self.main()
        _, production = self.git("rev-parse", "data")
        os.environ["TEST_MODE"] = "1"
        self.payload = gh_payload(["Data Scientist"], start=99)
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertEqual(self.git("rev-parse", "data")[1], production)
        self.assertIn("greenhouse:1099", self.identities("data-test"))

    def test_any_other_value_leaves_production_mode(self):
        os.environ["TEST_MODE"] = "0"
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertEqual(self.git("rev-parse", "--verify", "--quiet", "data")[0], 0)
        self.assertNotEqual(self.git("rev-parse", "--verify", "--quiet", "data-test")[0], 0)

    def test_test_mode_with_no_production_branch_creates_none(self):
        self.assertEqual(self.main("--test-mode")[0], EXIT_OK)
        self.assertEqual(self.git("rev-parse", "--verify", "--quiet", "data-test")[0], 0)
        self.assertNotEqual(self.git("rev-parse", "--verify", "--quiet", "data")[0], 0)

    def test_test_mode_starts_from_the_test_branch_not_production(self):
        self.main()
        self.fresh_machine()
        self.main("--test-mode")
        self.assertEqual(self.last_run_log(True)["totals"]["new"], 1,
                         "a test run started from production's state")

    # ------------------------------------------------- failures and labels
    def test_a_commit_failure_after_a_fetch_is_not_reported_as_could_not_start(self):
        """Run 35179218050 fetched 1239 postings, failed at commit-tree, and
        the workflow reported that the run could not start."""
        def refuse(*args, **kwargs):
            raise storage.StorageError("git commit-tree failed: Author identity unknown")
        storage.commit_files = refuse
        code, _, err = self.main()
        self.assertEqual(code, 1)
        self.assertNotIn("could not start", err)
        self.assertIn("the fetch completed", err)
        self.assertIn("committing to the data branch", err)
        self.assertIn("Author identity unknown", err)
        self.assertEqual(len(storage.read_records("data/fetch-all/greenhouse.json")), 1,
                         "the fetched work is not on disk")

    def test_a_refused_commit_set_fails_the_run_and_commits_nothing(self):
        """ADR-0020's last gate raising is a failure, never a quiet success."""
        storage.write_atomic("data/filtered.json",
                             dumps([{"identity": "himalayas:x", "source": "himalayas"}]))
        code, _, err = self.main()
        self.assertEqual(code, 1)
        self.assertIn("refusing to commit filtered.json", err)
        self.assertNotEqual(self.git("rev-parse", "--verify", "--quiet", "data")[0], 0)

    def test_a_config_error_is_reported_as_could_not_start(self):
        def broken():
            raise ConfigError("board config not found")
        run_module.load_boards = broken
        code, _, err = self.main()
        self.assertEqual(code, 1)
        self.assertIn("could not start", err)

    # ------------------------------------------------------------ projection
    def test_a_committing_run_projects_and_logs_what_it_sent(self):
        code, out, _ = self.main()
        self.assertEqual(code, EXIT_OK)
        sent = self.airtable[0].sent
        self.assertEqual([r["Identity"] for r in sent], ["greenhouse:1000"])
        log = self.last_run_log()
        self.assertEqual(log["airtable"]["rows_sent"], 1)
        self.assertIsNone(log["airtable"]["failure"])
        self.assertEqual(log["projection"]["groups"], 1)
        self.assertIn("projection:", out)
        on_branch = json.loads(self.on_branch("data", "logs-runs/%s"
                                              % sorted(os.listdir("data/logs-runs"))[-1]))
        self.assertIn("airtable", on_branch, "the committed log lacks the airtable block")

    def test_a_run_sends_only_what_jobs_does_not_already_show(self):
        """The operator's decision of 2026-10-07: the run reads `Jobs` back
        and sends only what differs. The second run finds the first run's row
        shown as it would send it, and sends nothing; the log says so."""
        self.main()
        [record] = self.airtable[0].sent
        self.base.seed("tblJOBSFAKE000001", {k: v for k, v in record.items() if v is not None})
        self.fresh_machine()
        code, out, _ = self.main()
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(self.airtable[1].sent, [])
        log = self.last_run_log()
        self.assertEqual((log["projection"]["rows_in_base"], log["projection"]["rows_unchanged"],
                          log["projection"]["rows_sent"]), (1, 1, 0))
        self.assertGreater(log["airtable"]["read_calls"], 0)
        self.assertIn("Jobs held 1, unchanged 1, new 0, changed 0", out)

    def test_a_failed_read_of_jobs_fails_the_projection(self):
        """ADR-0060: a failed read fails the projection exactly as a failed
        write does. Only the projection's read is refused here, so the sweep
        after it still reads; nothing is sent, the fetch is committed, and
        the run counts one failure in a row."""
        refused = []

        def refuse_the_first_read(call):
            if call["method"] == "GET" and call["table"] == "tblJOBSFAKE000001" and not refused:
                refused.append(call)
                return Response(401, {"error": "AUTHENTICATION_REQUIRED"})
            return None
        self.base.fail = refuse_the_first_read
        code, _, err = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        self.assertEqual(len(refused), 1)
        self.assertEqual(self.airtable, [], "the writer was reached after a failed read")
        log = self.last_run_log()
        self.assertIn("PermanentError", log["airtable"]["failure"])
        self.assertEqual(log["attention"]["failed_in_a_row"], 1)
        self.assertIn("the projection to Airtable failed", err)
        self.assertEqual(self.identities("data"), ["greenhouse:1000"], "the fetch was lost")

    def test_a_failure_reaches_the_health_table_once(self):
        """ADR-0059: every failure reaches Airtable. A board that fails is a
        health row on its run, keyed so the next run does not send it again."""
        self.health = FakeAirtable()
        self.payload = RuntimeError("the board is down")
        self.main()
        rows = self.health.sent
        self.assertIn("run %s greenhouse:careem" % self.last_run_log()["run_at"],
                      [r["Key"] for r in rows])
        [row] = [r for r in rows if r["Subject"] == "greenhouse:careem"]
        self.assertEqual((row["Source"], row["Status"]), ("fetch run", "failed"))
        self.assertEqual(self.last_run_log()["health"]["sent"], [r["Key"] for r in rows])
        sent_before = len(rows)
        self.fresh_machine()
        self.health = FakeAirtable()
        self.payload = gh_payload(["AI Engineer"])
        self.main()
        self.assertEqual(self.health.sent, [], "a row already sent was sent again")
        self.assertGreater(sent_before, 0)

    def test_without_a_health_table_the_rows_wait_and_nothing_fails(self):
        self.payload = RuntimeError("the board is down")
        code, out, _ = self.main()
        block = self.last_run_log()["health"]
        self.assertEqual(block["sent"], [])
        self.assertGreater(block["pending"], 0)
        self.assertIn("no health table", block["skipped"])
        self.assertIsNone(block["failure"])
        self.assertIn("health: %d row(s) pending" % block["pending"], out)

    def test_a_health_write_that_fails_costs_the_run_nothing(self):
        class Broken(FakeAirtable):
            def upsert(self, records):
                raise RuntimeError("Airtable is down")
        self.health = Broken()
        self.payload = RuntimeError("the board is down")
        code, _, _ = self.main()
        block = self.last_run_log()["health"]
        self.assertIn("Airtable is down", block["failure"])
        self.assertEqual(block["sent"], [])
        self.assertEqual(code, EXIT_OK)

    def test_a_failed_projection_still_commits_and_exits_2(self):
        """The operator's decision of 2026-09-23: exit 1 would stop the push
        and lose the fetch for a display failure. ADR-0040 re-projects every
        run, so the failure is resumable."""
        def refuse(test_mode, used_this_month):
            raise AirtableConfigError("empty or unset: AIRTABLE_TOKEN")
        run_module.make_airtable_client = refuse
        code, _, err = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        self.assertIn("projection to Airtable failed", err)
        self.assertEqual(self.identities("data"), ["greenhouse:1000"],
                         "the fetch was not committed")
        self.assertIn("AIRTABLE_TOKEN", self.last_run_log()["airtable"]["failure"])

    # --------------------------------------------------------- private store
    def test_aggregator_rows_go_to_the_private_store_and_come_back(self):
        """ADR-0047's Confirmation, offline: the private branch holds the
        Himalayas raw file and kept rows with the counts the run log states,
        the public branch holds no Himalayas identity anywhere, and a fresh
        machine continues from the private store instead of first contact."""
        run_module.load_boards = lambda: [GH, HIM]
        run_module.make_private_store = self.private_store
        self.assertEqual(self.main()[0], EXIT_OK)
        log = self.last_run_log()
        him = next(b for b in log["boards"] if b["board"] == "himalayas:browse")
        self.assertEqual(len(self.in_private("data", "fetch-all/himalayas.json")), him["fetched"])
        self.assertEqual(len(self.in_private("data", "filtered.json")), him["kept"])
        self.assertIn("himalayas:https://x.test/h1", self.in_private("data", "seen.json"))
        self.assertTrue(log["private_store"]["pushed"])
        for path in ("fetch-all/greenhouse.json", "filtered.json", "seen.json", "facts.json"):
            self.assertNotIn("himalayas", self.on_branch("data", path),
                             "an aggregator row reached the public branch in %s" % path)
        self.assertNotEqual(self.git("cat-file", "-e", "data:fetch-all/himalayas.json")[0], 0)

        self.fresh_machine()
        self.him = him_payload(["h1", "h2"])
        self.assertEqual(self.main()[0], EXIT_OK)
        log = self.last_run_log()
        # The raw file, the kept rows, the seen entries and, since the
        # re-read of 2026-10-16, the facts overlay.
        self.assertEqual(log["private_store"]["restored"], 4)
        self.assertEqual(next(b for b in log["boards"] if b["board"] == "himalayas:browse")["new"],
                         1, "the second run did not know what the private store held")
        self.assertEqual(len(self.in_private("data", "fetch-all/himalayas.json")), 2)

    def test_every_posting_is_saved_whole_to_the_private_full_branch(self):
        """The operator's D11, 2026-09-26: each posting as its board returned
        it, description and all, on the private full branch and read back.
        Not a word of it reaches the public branch. Both seen stores record
        the save, so the next run saves nothing twice."""
        self.payload["jobs"][0]["content"] = "A DESCRIPTION THAT MUST NEVER BE PUBLIC"
        self.him["jobs"][0]["description"] = "AN AGGREGATOR DESCRIPTION"
        run_module.load_boards = lambda: [GH, HIM]
        run_module.make_private_store = self.private_store
        self.assertEqual(self.main()[0], EXIT_OK)
        full = self.last_run_log()["private_store"]["full"]
        self.assertEqual((full["pending"], full["saved"], full["verified"], full["failure"]),
                         (2, 2, True, None))
        by_id = {r["identity"]: r for r in self.in_private("data-full", full["file"])}
        self.assertEqual(by_id["greenhouse:1000"]["posting"]["content"],
                         "A DESCRIPTION THAT MUST NEVER BE PUBLIC")
        self.assertEqual(by_id["himalayas:https://x.test/h1"]["posting"]["description"],
                         "AN AGGREGATOR DESCRIPTION")
        code, found = self.git("grep", "-l", "DESCRIPTION", "data")
        self.assertNotEqual(code, 0, "a description reached the public branch: %s" % found)
        public_seen = json.loads(self.on_branch("data", "seen.json"))
        self.assertTrue(public_seen["greenhouse:1000"]["full_saved_at"])
        private_seen = self.in_private("data", "seen.json")
        self.assertTrue(private_seen["himalayas:https://x.test/h1"]["full_saved_at"])
        self.fresh_machine()
        self.assertEqual(self.main()[0], EXIT_OK)
        again = self.last_run_log()["private_store"]["full"]
        self.assertEqual((again["pending"], again["file"]), (0, None))

    def test_a_failed_full_save_is_retried_by_the_next_run(self):
        """A full save that fails is the private store's failure: exit 2, the
        fetch committed, the run marked failed at once (D9). Nothing is marked
        saved, so the next run, seeing the posting still listed, saves it."""
        run_module.load_boards = lambda: [GH]

        class Refusing(MemoryStore):
            def save_full(self, path, text, message):
                raise RuntimeError("the push was refused")
        run_module.make_private_store = lambda test_mode: Refusing()
        code, _, err = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertIn("full postings could not be saved", log["private_store"]["failure"])
        self.assertTrue(log["attention"]["escalate"])
        self.assertEqual(self.identities("data"), ["greenhouse:1000"], "the fetch was lost")
        self.assertNotIn("full_saved_at",
                         json.loads(self.on_branch("data", "seen.json"))["greenhouse:1000"])
        memory = MemoryStore()
        run_module.make_private_store = lambda test_mode: memory
        self.fresh_machine()
        self.assertEqual(self.main()[0], EXIT_OK)
        [(path, text)] = memory.full
        self.assertIn("greenhouse:1000", text)

    def test_test_mode_writes_the_private_test_branch_only(self):
        run_module.load_boards = lambda: [GH, HIM]
        run_module.make_private_store = self.private_store
        self.assertEqual(self.main("--test-mode")[0], EXIT_OK)
        # Its data branch and, since D11, its full branch: both the test
        # mode's, never production's.
        self.assertEqual(self.private_branches(), ["data-test", "data-test-full"])

    def test_an_unreachable_private_store_keeps_the_public_fetch_and_exits_2(self):
        """ADR-0047's check that can fail: a store the run cannot reach. The
        run must say so, never report a clean fetch with no aggregator rows
        stored. D6, 2026-09-24: exit 2, the public fetch committed, and the
        aggregator not asked, because nothing it returned could be kept. D9,
        the same day: the public rows still reach the display, and the run is
        marked failed at once."""
        os.environ["GITHUB_OUTPUT"] = os.path.join(self.dir, "github_output")
        open(os.environ["GITHUB_OUTPUT"], "w").close()
        run_module.load_boards = lambda: [GH, HIM]
        run_module.make_private_store = lambda test_mode: self.private_store(
            test_mode, url=file_url(os.path.join(self.dir, "nowhere.git")))
        code, _, err = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        self.assertIn("private store could not be restored or written", err)
        self.assertEqual(self.identities("data"), ["greenhouse:1000"],
                         "the public fetch was not committed")
        log = self.last_run_log()
        self.assertIn("PrivateStoreUnreachable", log["private_store"]["failure"])
        him = next(b for b in log["boards"] if b["board"] == "himalayas:browse")
        self.assertEqual(him["status"], "skipped")
        self.assertFalse(any("himalayas" in url for s in self.sessions for url in s.calls),
                         "the aggregator was asked with nowhere to keep its rows")
        # D9: the public rows always update.
        self.assertEqual([r["Identity"] for r in self.airtable[0].sent], ["greenhouse:1000"])
        self.assertIsNone(log["airtable"]["failure"])
        self.assertEqual(log["attention"], {"failed_in_a_row": 1, "escalate": True})
        self.assertIn("escalate=true", read_text(os.environ["GITHUB_OUTPUT"]))
        self.assertEqual(self.private_branches(), [])

    def jobs_fields_read(self):
        named = set()
        for c in self.base.calls:
            if c["method"] == "GET" and c["table"] == "tblJOBSFAKE000001":
                params = c["params"]
                pairs = list(params.items()) if isinstance(params, dict) else list(params or [])
                named |= {v for k, v in pairs if k == "fields[]"}
        return named

    def test_the_description_fields_wait_for_their_switch(self):
        """Brief 13: shipped off, the read-back names none of the
        description's four and the projection sends none, so a base that
        lacks them, as the operator's does until he makes them, answers
        every call. Mutations: "the read-back names the description fields
        while off", "the description fields are sent while off"."""
        from src.airtable import DESCRIPTION_FIELDS, PIPELINE_FIELDS
        real = run_module.description_fields_shown
        run_module.description_fields_shown = lambda: False
        self.addCleanup(setattr, run_module, "description_fields_shown", real)
        self.base.lacks = set(DESCRIPTION_FIELDS)
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertIsNone(self.last_run_log()["airtable"]["failure"])
        [record] = self.airtable[-1].sent
        self.assertEqual(list(record), list(PIPELINE_FIELDS))
        self.assertFalse(self.jobs_fields_read() & set(DESCRIPTION_FIELDS))

    def test_switched_on_the_read_back_names_them_and_the_record_carries_them(self):
        """The posting here carries no description, so its flag is set. A
        base that lacks the fields refuses the read and the projection
        fails, which is why the switch waits for the operator to make them."""
        from src.airtable import DESCRIPTION_FIELDS, pipeline_fields
        real = run_module.description_fields_shown
        run_module.description_fields_shown = lambda: True
        self.addCleanup(setattr, run_module, "description_fields_shown", real)
        self.assertEqual(self.main()[0], EXIT_OK)
        [record] = self.airtable[-1].sent
        self.assertEqual(list(record), list(pipeline_fields(True)))
        self.assertIs(record["No description"], True)
        self.assertLessEqual(set(DESCRIPTION_FIELDS), self.jobs_fields_read())
        self.base.lacks = set(DESCRIPTION_FIELDS)
        self.assertEqual(self.main()[0], EXIT_STOPPED_RESUMABLE)
        self.assertIsNotNone(self.last_run_log()["airtable"]["failure"])

    def test_the_run_log_counts_admissions_with_no_description(self):
        """Brief 13: the default posting carries no description and is
        counted; one that carries some is not. Mutation: "the run log counts
        no admission without a description"."""
        self.assertEqual(self.main()[0], EXIT_OK)
        totals = self.last_run_log()["totals"]
        self.assertEqual((totals["kept"], totals["kept_without_description"]), (1, 1))
        self.payload = gh_payload(["AI Engineer"], start=1)
        self.payload["jobs"][0]["content"] = "&lt;p&gt;Build agents with our team.&lt;/p&gt;"
        self.assertEqual(self.main()[0], EXIT_OK)
        totals = self.last_run_log()["totals"]
        self.assertEqual((totals["kept"], totals["kept_without_description"]), (1, 0))

    def test_aggregator_rows_are_withheld_when_the_private_store_cannot_be_read(self):
        """D9: a run whose restore failed may still hold aggregator rows on
        this machine. They are withheld and counted, never projected against
        stores it could not read; the public rows go as usual."""
        run_module.load_boards = lambda: [GH, HIM]
        run_module.make_private_store = self.private_store
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertIn("himalayas:https://x.test/h1",
                      {r["Identity"] for r in self.airtable[-1].sent})
        run_module.make_private_store = lambda test_mode: self.private_store(
            test_mode, url=file_url(os.path.join(self.dir, "nowhere.git")))
        self.assertEqual(self.main()[0], EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertEqual([r["Identity"] for r in self.airtable[-1].sent], ["greenhouse:1000"])
        self.assertEqual(log["projection"]["aggregator_rows_withheld"], 1)
        self.assertIsNone(log["airtable"]["failure"])

    def test_the_run_keeps_out_an_aggregator_row_its_private_removal_store_holds(self):
        """ADR-0047 and ADR-0055: a Himalayas row stored privately as closed,
        aged out, or removed by the operator is not sent again. The
        projection's own tests hand it the private texts; nothing proved the
        run passes them, and without them every such row would return on the
        next run (the fourth audit's F7). Mutation: "the skip ignores the
        private removal store"."""
        run_module.load_boards = lambda: [GH, HIM]
        removals = "%s/removed_unreviewed.json" % storage.layout(False)["local_outcomes_dir"]
        for reason in ("closed", "unreviewed-aged-out", "operator-removed"):
            with self.subTest(reason=reason):
                storage.write_atomic(removals, dumps([
                    {"identity": "himalayas:https://x.test/h1", "reason": reason,
                     "swept_at": "2026-09-22T04:00:00Z"}]))
                self.assertEqual(self.main()[0], EXIT_OK)
                self.assertEqual([r["Identity"] for r in self.airtable[-1].sent],
                                 ["greenhouse:1000"])
        os.remove(removals)
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertIn("himalayas:https://x.test/h1",
                      {r["Identity"] for r in self.airtable[-1].sent}, "the case is not built")

    def test_a_failed_restore_never_writes(self):
        """A push after a failed restore would replace the stored history
        with one run's snapshot, ADR-0003's failure."""
        pushes = []
        make = self.private_store

        def half_broken(test_mode):
            store = make(test_mode)

            def restore(paths):
                raise storage.PrivateStoreUnreachable("listed but could not be read")

            def push(files, message):
                pushes.append(files)
            store.restore, store.commit_and_push = restore, push
            return store
        run_module.load_boards = lambda: [GH, HIM]
        run_module.make_private_store = half_broken
        self.assertEqual(self.main()[0], EXIT_STOPPED_RESUMABLE)
        self.assertEqual(pushes, [], "a run that could not restore pushed")
        self.assertIn("could not be read", self.last_run_log()["private_store"]["failure"])

    def refusing_pushes(self):
        make = self.private_store

        def refusing(test_mode):
            store = make(test_mode)

            def push(files, message):
                raise storage.PrivateStoreUnreachable("the private store failed while pushing")
            store.commit_and_push = push
            return store
        run_module.make_private_store = refusing

    def test_a_failed_push_exits_2_and_still_projects(self):
        """Only a failed restore leaves the private outcome stores unknown. A
        failed push leaves them known, so the display is still sent."""
        run_module.load_boards = lambda: [GH, HIM]
        self.refusing_pushes()
        code, _, _ = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertIn("while pushing", log["private_store"]["failure"])
        self.assertIsNone(log["airtable"]["failure"])
        self.assertEqual(len(self.airtable[0].sent), 2)
        self.assertEqual(self.identities("data"), ["greenhouse:1000"])

    def test_a_private_store_failure_marks_the_run_failed_at_once(self):
        """D9, 2026-09-24: the operator is told on the first failure. A
        failed push, so the projection succeeds and only the private store's
        block can be what escalates; the count still runs."""
        os.environ["GITHUB_OUTPUT"] = os.path.join(self.dir, "github_output")
        open(os.environ["GITHUB_OUTPUT"], "w").close()
        run_module.load_boards = lambda: [GH, HIM]
        self.refusing_pushes()
        code, _, err = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertIsNone(log["airtable"]["failure"])
        self.assertEqual(log["attention"], {"failed_in_a_row": 1, "escalate": True})
        self.assertIn("escalate=true", read_text(os.environ["GITHUB_OUTPUT"]))
        self.assertIn("the private store failed", err)
        self.assertEqual(self.identities("data"), ["greenhouse:1000"])
        self.main()
        self.assertEqual(self.last_run_log()["attention"]["failed_in_a_row"], 2)

    def test_a_retired_aggregator_role_stays_out_of_the_display(self):
        """ADR-0046 across ADR-0047: an identity in the private store's
        accepted.json is skipped, read from the restored working copy."""
        run_module.load_boards = lambda: [GH, HIM]
        run_module.make_private_store = self.private_store
        seed = self.private_store(False).open()
        seed.commit_and_push({"outcomes/accepted.json":
                              dumps([{"identity": "himalayas:https://x.test/h1"}])}, "sweep")
        seed.close()
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertEqual([r["Identity"] for r in self.airtable[0].sent], ["greenhouse:1000"])
        self.assertEqual(self.last_run_log()["projection"]["groups_skipped_by_store"], 1)

    def test_a_failure_quoting_a_secret_is_scrubbed_before_it_is_logged(self):
        """The run log is committed to a public branch. The case built to
        defeat the clients' own discipline: an exception that quotes every
        secret the run holds."""
        secrets = {name: "SECRET-VALUE-%d-xyz" % i
                   for i, name in enumerate(run_module.SECRET_ENVS)}
        saved = {name: os.environ.get(name) for name in secrets}
        os.environ.update(secrets)
        # The private token as git sends it, which decodes to the token. The
        # audit of 2026-09-24 found this form passing the scrub intact.
        encoded = storage.private_store_basic(secrets[storage.PRIVATE_STORE_TOKEN_ENV])
        try:
            def leak(test_mode, used_this_month):
                raise RuntimeError("boom " + " ".join(secrets.values()) + " " + encoded)
            run_module.make_airtable_client = leak
            code, out, err = self.main()
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        committed = self.on_branch("data", "logs-runs/%s"
                                   % sorted(os.listdir("data/logs-runs"))[-1])
        for value in list(secrets.values()) + [encoded]:
            for text, where in ((committed, "the committed run log"), (out, "stdout"),
                                (err, "stderr")):
                self.assertNotIn(value, text, "a secret reached %s" % where)

    def test_a_no_commit_run_reaches_no_base_and_no_private_store(self):
        def forbidden(*args, **kwargs):
            raise AssertionError("a no-commit run reached for a live service")
        run_module.make_airtable_client = forbidden
        run_module.make_private_store = forbidden
        code, _, _ = self.main("--no-commit")
        self.assertEqual(code, EXIT_OK)
        log = self.last_run_log()
        self.assertIn("dry run", log["projection"]["mode"])
        self.assertEqual(log["projection"]["rows_to_send"], 1)
        self.assertEqual(log["airtable"]["calls_used"], 0)
        self.assertIsNone(log["airtable"]["failure"])

    def test_test_mode_asks_for_the_test_table(self):
        self.main("--test-mode")
        self.assertEqual(self.airtable_asked[0][0], True)
        self.main()
        self.assertEqual(self.airtable_asked[1][0], False)

    def test_the_month_so_far_counts_both_branches(self):
        """G7: the allowance is per workspace, so a production run counts the
        calls test runs spent, and a test run counts production's."""
        self.main("--test-mode")
        log = self.last_run_log(True)
        # Each run's writer is told the month so far and its own run's read of
        # `Jobs` (the read-back, 2026-10-07), which it spent before writing.
        read = log["airtable"]["read_calls"]
        self.assertGreater(read, 0)
        per_run = FakeAirtable.CALLS + read + log["sweep"]["calls_used"]
        self.assertEqual(log["airtable"]["calls_used"], FakeAirtable.CALLS + read)
        self.fresh_machine()
        self.main()
        self.fresh_machine()
        self.main("--test-mode")
        self.assertEqual([used for _, used in self.airtable_asked],
                         [read, per_run + read, 2 * per_run + read])
        self.assertEqual(self.last_run_log(True)["airtable"]["month_to_date_by_branch"],
                         {"data-test": per_run, "data": per_run})

    def test_the_month_so_far_reaches_the_next_runs_client(self):
        """ADR-0034: a budget counted per month. A runner restores no run
        logs, so the count must come back from the branch."""
        self.main()
        log = self.last_run_log()
        swept, read = log["sweep"]["calls_used"], log["airtable"]["read_calls"]
        self.fresh_machine()
        self.main()
        # Nothing before the first run but its own read of `Jobs`.
        self.assertEqual(self.airtable_asked[0][1], read)
        # The projection's calls, its read among them, and, from ADR-0050,
        # the sweep's.
        self.assertGreater(swept, 0)
        self.assertEqual(self.airtable_asked[1][1], FakeAirtable.CALLS + read + swept + read)

    def test_the_read_is_counted_once_and_never_as_before_the_run(self):
        """The writer is told the read was spent, so its own count of the
        month before the run includes it; the block corrects that, and adds
        the read to the calls the next run's count sums."""
        class Reader:
            calls_used = 2
        block = run_module.with_reads({"calls_used": 3, "month_to_date_before_run": 52}, Reader())
        self.assertEqual(block, {"calls_used": 5, "read_calls": 2, "month_to_date_before_run": 50})
        self.assertEqual(run_module.with_reads({"calls_used": 3}, None), {"calls_used": 3})

    # ------------------------------------------------------------ escalation
    def outputs(self):
        with open(os.environ["GITHUB_OUTPUT"], encoding="utf-8") as f:
            return f.read()

    def failing_projection(self):
        def refuse(test_mode, used_this_month):
            raise AirtableConfigError("empty or unset: AIRTABLE_TOKEN")
        run_module.make_airtable_client = refuse

    def test_the_third_failure_in_a_row_escalates_after_the_commit(self):
        """The operator's decision of 2026-09-24. Each run still commits and
        exits 2; only the third asks the workflow to mark the run failed."""
        os.environ["GITHUB_OUTPUT"] = os.path.join(self.dir, "github_output")
        open(os.environ["GITHUB_OUTPUT"], "w").close()
        self.failing_projection()
        for expected in (1, 2):
            self.assertEqual(self.main()[0], EXIT_STOPPED_RESUMABLE)
            self.assertEqual(self.last_run_log()["attention"]["failed_in_a_row"], expected)
            self.assertNotIn("escalate", self.outputs())
        code, _, err = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        self.assertEqual(self.last_run_log()["attention"],
                         {"failed_in_a_row": 3, "escalate": True})
        self.assertIn("escalate=true", self.outputs())
        self.assertIn("3 runs in a row", err)
        self.assertEqual(self.git("rev-list", "--count", "refs/heads/data", "--")[1], "3",
                         "every failing run must still have committed")

    def test_a_success_in_between_resets_the_count(self):
        os.environ["GITHUB_OUTPUT"] = os.path.join(self.dir, "github_output")
        open(os.environ["GITHUB_OUTPUT"], "w").close()
        self.failing_projection()
        self.main()
        self.main()
        run_module.make_airtable_client = lambda test_mode, used_this_month: FakeAirtable()
        self.main()
        self.failing_projection()
        self.main()
        # The case built to defeat a count that skips successes instead of
        # stopping at one: fail, fail, success, fail is 1 in a row, not 3.
        self.assertEqual(self.last_run_log()["attention"]["failed_in_a_row"], 1)
        self.main()
        self.assertEqual(self.last_run_log()["attention"]["failed_in_a_row"], 2)
        self.assertNotIn("escalate", self.outputs())

    def test_a_no_commit_run_never_escalates(self):
        """A no-commit run only plans the projection, so it is the plan that
        must fail here; a failing Airtable client would never be reached and
        the test would pass whatever the code did."""
        real = run_module.projection.load_rows

        def unreadable(paths):
            raise projection_module.ProjectionError("a store this code cannot read")
        run_module.projection.load_rows = unreadable
        try:
            for _ in range(3):
                self.main("--no-commit")
        finally:
            run_module.projection.load_rows = real
        log = self.last_run_log()
        self.assertIn("cannot read", log["airtable"]["failure"])
        self.assertEqual(log["attention"], {"failed_in_a_row": 1, "escalate": False})

    def test_unreadable_previous_logs_never_cost_the_commit(self):
        """attention() runs before the commit. Had reading the previous run
        logs raised through it, the run would exit 1, the workflow would skip
        its push, and the fetch would be lost. The audit of 2026-09-24 removed
        the guard and nothing failed (F2)."""
        self.failing_projection()
        real = storage.read_recent_run_logs

        def unreadable(count, test_mode=False):
            raise storage.StorageError("logs-runs/x.json is listed but could not be read")
        storage.read_recent_run_logs = unreadable
        try:
            code, _, _ = self.main()
        finally:
            storage.read_recent_run_logs = real
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        self.assertEqual(self.identities("data"), ["greenhouse:1000"],
                         "the fetch was not committed")
        att = self.last_run_log()["attention"]
        self.assertEqual(att["failed_in_a_row"], 1)
        self.assertIn("unreadable", att["note"])

    def test_the_slot_the_workflow_names_reaches_the_run(self):
        """ADR-0048 end to end: main reads RUN_SLOT. The evening run never
        asks Himalayas and says so; the morning run does. The audit of
        2026-09-24 replaced main's read with None and no test failed (F4)."""
        run_module.load_boards = lambda: [GH, HIM_MORNING]
        for slot, asked in (("evening", False), ("morning", True)):
            with self.subTest(slot=slot):
                self.sessions.clear()
                os.environ["RUN_SLOT"] = slot
                self.main("--no-commit")
                him = next(b for b in self.last_run_log()["boards"]
                           if b["board"] == "himalayas:browse")
                self.assertEqual(any("himalayas" in u for s in self.sessions for u in s.calls),
                                 asked)
                self.assertEqual(him["status"] == "skipped", not asked)

    def test_an_unreadable_branch_stops_the_run_before_any_fetch(self):
        def unreadable(test_mode=False):
            raise storage.StorageError("data:seen.json is listed but could not be read")
        storage.restore_from_branch = unreadable
        code, _, err = self.main()
        self.assertEqual(code, 1)
        self.assertIn("could not start", err)
        self.assertFalse(os.path.exists("data/fetch-all/greenhouse.json"),
                         "the run fetched without its state")


class TestTheCeiling(unittest.TestCase):
    """ADR-0062: the pipeline refuses any Airtable call that would take its
    own month's count to the configured ceiling, 900 since 2026-10-16, and
    reaching it leaves the fetch and its stores untouched. Borrows TestMain's
    harness, as TestTheSweepInTheRun does."""

    setUp, tearDown = TestMain.setUp, TestMain.tearDown
    main, git, on_branch = TestMain.main, TestMain.git, TestMain.on_branch
    identities, last_run_log = TestMain.identities, TestMain.last_run_log

    SECRETS = {"AIRTABLE_TOKEN": "patFAKE.0000", "AIRTABLE_BASE_ID": "appFAKEBASE000001",
               "AIRTABLE_TABLE_ID": "tblJOBSFAKE000001",
               "AIRTABLE_NOT_A_FIT_TABLE_ID": "tblNOTFITFAKE0001",
               "AIRTABLE_POOR_FILTERING_TABLE_ID": "tblPOORFAKE000001",
               "AIRTABLE_ACCEPTED_TABLE_ID": "tblACCEPTFAKE0001",
               "AIRTABLE_HEALTH_TABLE_ID": "tblHEALTHFAKE0001"}

    def test_the_shipped_ceiling_reaches_every_client_the_run_builds(self):
        """The real factories, under fake secrets. Mutations: "the ceiling
        is Airtable's whole allowance", "the sweep's client is built without
        the ceiling"."""
        self.assertEqual(run_module.monthly_ceiling(), 900)
        real_airtable, real_sweep, real_health = self.real[5], self.real[7], self.real[8]
        saved = {k: os.environ.get(k) for k in self.SECRETS}
        os.environ.update(self.SECRETS)
        try:
            clients = [real_airtable(False, 0), real_sweep(False, 0), real_health(False, 0)]
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.assertEqual([c.monthly_ceiling for c in clients], [900, 900, 900])

    def test_the_writer_holds_the_description_fields_only_when_they_are_shown(self):
        """The real factory, under fake secrets. The projection's writer
        refuses a record whose fields are not exactly its own, so off it
        must hold the pipeline's eleven and on the fifteen. Read from the
        client, not by an upsert, which a mutation could let reach the
        network. Mutation: "the writer may carry the description fields
        while off"."""
        from src.airtable import PIPELINE_FIELDS, pipeline_fields
        real_airtable, shown = self.real[5], run_module.description_fields_shown
        saved = {k: os.environ.get(k) for k in self.SECRETS}
        os.environ.update(self.SECRETS)
        try:
            run_module.description_fields_shown = lambda: False
            off = real_airtable(False, 0)
            run_module.description_fields_shown = lambda: True
            on = real_airtable(False, 0)
        finally:
            run_module.description_fields_shown = shown
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.assertEqual((off._fields, on._fields), (PIPELINE_FIELDS, pipeline_fields(True)))

    def test_a_ceiling_above_the_allowance_is_refused(self):
        """A ceiling past Airtable's 1,000 would guard nothing. Mutation: "a
        ceiling above the allowance is accepted"."""
        from src.config import SWEEP_PATH, ConfigError, load_sweep_config
        with open(SWEEP_PATH, encoding="utf-8") as f:
            doc = json.load(f)
        path = os.path.join(self.dir, "sweep.json")
        for ceiling, refused in ((1001, True), (1000, False)):
            with self.subTest(ceiling=ceiling):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(dict(doc, monthly_call_ceiling=ceiling), f)
                if refused:
                    with self.assertRaises(ConfigError):
                        load_sweep_config(path)
                else:
                    self.assertEqual(load_sweep_config(path).monthly_call_ceiling, ceiling)

    def test_the_sources_held_name_sources_this_build_adapts_and_ship_empty(self):
        """ADR-0063: held only when the month's projection says so, which on
        2026-10-18 it did not. A name the build does not adapt would hold
        nothing and is refused."""
        from src.config import SWEEP_PATH, ConfigError, load_sweep_config
        self.assertEqual(load_sweep_config().held_from_display, ())
        with open(SWEEP_PATH, encoding="utf-8") as f:
            doc = json.load(f)
        path = os.path.join(self.dir, "sweep.json")
        for value, ok in ((["hackernews"], True), (["hacker news"], False), ("hackernews", False),
                          ([1], False)):
            with self.subTest(value=value):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(dict(doc, sources_held_from_display=value), f)
                if ok:
                    self.assertEqual(load_sweep_config(path).held_from_display, tuple(value))
                else:
                    with self.assertRaises(ConfigError):
                        load_sweep_config(path)

    def test_the_description_switch_is_true_or_false_and_ships_on(self):
        """Brief 13: off until the operator had made the four fields, and on
        from 2026-11-05, due 2026-11-01; a value that is not true or false is refused rather
        than read as either."""
        from src.config import SWEEP_PATH, ConfigError, load_sweep_config
        self.assertIs(load_sweep_config().description_fields_shown, True)
        with open(SWEEP_PATH, encoding="utf-8") as f:
            doc = json.load(f)
        path = os.path.join(self.dir, "sweep.json")
        for value in ("false", None, 0):
            with self.subTest(value=value):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(dict(doc, description_fields_shown=value), f)
                with self.assertRaises(ConfigError):
                    load_sweep_config(path)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(doc, description_fields_shown=True), f)
        self.assertIs(load_sweep_config(path).description_fields_shown, True)

    def test_the_workspace_allowance_spent_stops_the_display_and_keeps_the_fetch(self):
        """Airtable's own month spent, though the pipeline's count is under its
        ceiling, as when the chats' connector calls took the rest: each
        client stops at its first answer, waits for nothing, and the run
        exits 2 with the fetch stored, as at the ceiling. Mutation: "the
        allowance spent is retried like a rate limit"."""
        from src.airtable import ALLOWANCE_SPENT_ERROR

        class Spent:
            def __init__(self):
                self.calls = []

            def request(self, method, url, **kw):
                self.calls.append(method)
                return Response(429, {"error": {"type": ALLOWANCE_SPENT_ERROR}})
        spent = Spent()
        slept = []

        def airtable(test_mode, used_this_month):
            return AirtableClient("patFAKE.0000", "appFAKEBASE000001", "tblJOBSFAKE000001",
                                  session=spent, min_interval=0, sleep=slept.append,
                                  used_this_month=used_this_month)

        def sweep(test_mode, used_this_month):
            tables = {JOBS: "tblJOBSFAKE000001"}
            tables.update({t: "tblCOPY%s" % str(i).zfill(10)
                           for i, t in enumerate(CLASSIFICATION_TABLES)})
            return SweepClient("patFAKE.0000", "appFAKEBASE000001", tables, session=spent,
                               min_interval=0, sleep=slept.append,
                               used_this_month=used_this_month)
        run_module.make_airtable_client = airtable
        run_module.make_sweep_client = sweep
        code, _, _ = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertIn("AllowanceSpent", log["airtable"]["failure"])
        self.assertEqual(slept, [], "a spent month was waited out like a rate limit")
        self.assertLessEqual(len(spent.calls), 2, "more than one attempt a client")
        self.assertEqual(self.identities("data"), ["greenhouse:1000"], "the fetch was lost")

    def test_at_the_ceiling_the_display_stops_and_the_fetch_is_stored(self):
        """Every Airtable call refused, the month standing at the ceiling:
        the projection and the sweep fail and the run exits 2, and the fetch
        reaches the branch as on any run."""
        ceiling = run_module.monthly_ceiling()

        def full_airtable(test_mode, used_this_month):
            return AirtableClient("patFAKE.0000", "appFAKEBASE000001", "tblJOBSFAKE000001",
                                  session=self.base, min_interval=0, sleep=lambda s: None,
                                  monthly_ceiling=ceiling, used_this_month=ceiling)

        def full_sweep(test_mode, used_this_month):
            tables = {JOBS: "tblJOBSFAKE000001"}
            tables.update({t: "tblCOPY%s" % str(i).zfill(10)
                           for i, t in enumerate(CLASSIFICATION_TABLES)})
            return SweepClient("patFAKE.0000", "appFAKEBASE000001", tables,
                               session=self.base, min_interval=0, sleep=lambda s: None,
                               monthly_ceiling=ceiling, used_this_month=ceiling)
        run_module.make_airtable_client = full_airtable
        run_module.make_sweep_client = full_sweep
        code, _, _ = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertIn("CallBudgetExhausted", log["airtable"]["failure"])
        self.assertIn("CallBudgetExhausted", log["sweep"]["failure"])
        self.assertEqual(self.base.calls, [], "a call past the ceiling reached the base")
        self.assertEqual(self.identities("data"), ["greenhouse:1000"], "the fetch was lost")


class TestTheSweepInTheRun(unittest.TestCase):
    """ADR-0050's sweep as the run drives it: after the projection, daily
    except in the evening, its outcomes committed, its failures loud. It
    borrows TestMain's harness rather than subclassing it, which would run
    every TestMain test twice."""

    setUp, tearDown = TestMain.setUp, TestMain.tearDown
    main, git, on_branch = TestMain.main, TestMain.git, TestMain.on_branch
    identities, last_run_log = TestMain.identities, TestMain.last_run_log
    fresh_machine, private_store = TestMain.fresh_machine, TestMain.private_store
    in_private = TestMain.in_private

    def jobs_row(self, identity, status, days):
        fields = {"Identity": identity, "Title": "AI Engineer", "Board": "greenhouse:careem",
                  "Status": status}
        return self.base.seed("tblJOBSFAKE000001", fields,
                              classified_at=self.base.now - timedelta(days=days))

    def jobs_reads(self):
        return [c for c in self.base.calls
                if c["method"] == "GET" and c["table"] == "tblJOBSFAKE000001"]

    def test_jobs_is_read_once_and_the_sweep_acts_on_what_the_projection_wrote(self):
        """ADR-0060's Changes, the operator's yes of 2026-10-19: the
        projection's read serves the sweep, with the row it created merged
        in, so `Jobs` is read once a run, not twice. Mutation: "the sweep
        reads Jobs again". Mutation: "the run hands the sweep nothing".
        Mutation: "the projection reads only its own fields", which leaves
        the sweep no Status to copy."""
        real = run_module.description_fields_shown
        run_module.description_fields_shown = lambda: False
        self.addCleanup(setattr, run_module, "description_fields_shown", real)
        def writer(test_mode, used_this_month):
            return AirtableClient("patFAKE.0000", "appFAKEBASE000001", "tblJOBSFAKE000001",
                                  session=self.base, min_interval=0, sleep=lambda s: None,
                                  used_this_month=used_this_month)
        run_module.make_airtable_client = writer
        self.jobs_row("greenhouse:9", "accepted", 1)
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertEqual(len(self.jobs_reads()), 1)
        sweep = self.last_run_log()["sweep"]
        self.assertEqual((sweep["jobs_read_by"], sweep["jobs_rows"]), ("the projection", 2))
        self.assertEqual(sweep["copied"], {"accepted": 1})

    # -------------------------------------------------- A1, the evening's view
    def real_writer(self):
        real = run_module.description_fields_shown
        run_module.description_fields_shown = lambda: False
        self.addCleanup(setattr, run_module, "description_fields_shown", real)

        def writer(test_mode, used_this_month):
            return AirtableClient("patFAKE.0000", "appFAKEBASE000001", "tblJOBSFAKE000001",
                                  session=self.base, min_interval=0, sleep=lambda s: None,
                                  used_this_month=used_this_month)
        run_module.make_airtable_client = writer

    def stores(self, refuse_restore=False):
        made = []

        class Refusing(MemoryStore):
            def restore(self, paths):
                raise storage.PrivateStoreUnreachable("listed but could not be read")

        def make(test_mode):
            made.append(Refusing() if refuse_restore else MemoryStore())
            return made[-1]
        run_module.make_private_store = make
        return made

    def test_a_run_that_reads_jobs_keeps_its_view_privately_and_without_ids(self):
        """A1. The view goes to the private store's push, holds fields alone,
        and names no Airtable record. Mutation: "no view of Jobs is kept"."""
        self.real_writer()
        made = self.stores()
        self.jobs_row("greenhouse:9", "accepted", 1)
        self.slot_run("morning")
        path = run_module.jobs_view_path(storage.layout(False))
        with open(path, encoding="utf-8") as f:
            view = json.load(f)
        self.assertEqual(sorted(view), ["at", "described", "rows"])
        self.assertEqual(sorted(r["Identity"] for r in view["rows"]),
                         ["greenhouse:1000", "greenhouse:9"])
        self.assertNotIn("rec", json.dumps(view["rows"]).replace("recruiter", ""))
        pushed = [k for push in made[-1].pushed for k in push]
        self.assertIn("agreement/%s" % run_module.JOBS_VIEW_FILE, pushed)
        self.assertNotIn(run_module.JOBS_VIEW_FILE, json.dumps(self.git("ls-tree", "-r",
                                                                         "--name-only", "data")))

    def test_the_evening_sends_against_the_view_and_reads_nothing(self):
        """A1's saving: no read of `Jobs` in the evening, and a posting new
        that day still reaches it. Mutation: "the evening reads Jobs anyway"."""
        self.real_writer()
        self.stores()
        self.slot_run("morning")
        reads = len(self.jobs_reads())
        self.payload = gh_payload(["AI Engineer", "Machine Learning Engineer"])
        self.slot_run("evening")
        log = self.last_run_log()
        self.assertEqual(len(self.jobs_reads()), reads)
        self.assertEqual(log["projection"]["jobs_from"], "the last view (A1)")
        self.assertEqual(log["airtable"].get("read_calls"), None)
        self.assertEqual(len(self.base.rows("tblJOBSFAKE000001")), 2)

    def test_the_evening_runs_no_sweep_and_the_morning_copies_the_day(self):
        """Mutation: "the evening still sweeps"."""
        self.real_writer()
        self.stores()
        self.slot_run("morning")
        # Classified after the morning's copy step, as a status set that day is.
        self.base.now = datetime.now(timezone.utc) + timedelta(seconds=5)
        self.base.calls.clear()
        self.jobs_row("greenhouse:9", "accepted", 0)
        self.slot_run("evening")
        sweep = self.last_run_log()["sweep"]
        self.assertIn("no sweep (A1)", sweep["mode"])
        self.assertEqual([c for c in self.base.calls if c["table"] != "tblJOBSFAKE000001"], [])
        self.assertEqual(self.base.rows("tblCOPY0000000002"), [])
        self.slot_run("morning")
        self.assertEqual(len(self.base.rows("tblCOPY0000000002")), 1)

    def test_an_evening_with_no_usable_view_reads_as_before(self):
        """No view, or a private store not restored, and the evening reads.
        Mutations: "an evening with no view sends against nothing"; "a view
        serves when the private store was not restored"."""
        self.real_writer()
        self.stores()
        self.slot_run("evening")
        self.assertEqual(self.last_run_log()["projection"]["jobs_from"],
                         "read: no view of Jobs is stored")
        self.slot_run("morning")
        self.stores(refuse_restore=True)
        reads = len(self.jobs_reads())
        self.slot_run("evening")
        self.assertEqual(len(self.jobs_reads()), reads + 1)
        self.assertEqual(self.last_run_log()["projection"]["jobs_from"],
                         "read: the private store was not restored")

    def test_a_manual_run_reads_and_sweeps_as_ever(self):
        """Mutation: "a run started by hand uses the view"."""
        self.real_writer()
        self.stores()
        self.slot_run("morning")
        reads = len(self.jobs_reads())
        self.slot_run("manual")
        log = self.last_run_log()
        # The projection's own read, not the sweep's reading for it.
        self.assertEqual(log["projection"]["jobs_from"], "read")
        self.assertEqual(log["sweep"]["jobs_read_by"], "the projection")
        self.assertEqual(len(self.jobs_reads()), reads + 1)
        self.assertTrue(log["sweep"]["tables_read"])

    def test_a_projection_that_failed_leaves_the_sweep_to_read_jobs_itself(self):
        def broken(test_mode, used_this_month):
            raise AirtableConfigError("empty or unset: AIRTABLE_TABLE_ID")
        run_module.make_airtable_client = broken
        self.jobs_row("greenhouse:9", "accepted", 1)
        self.assertEqual(self.main()[0], EXIT_STOPPED_RESUMABLE)
        self.assertEqual(len(self.jobs_reads()), 2)
        sweep = self.last_run_log()["sweep"]
        self.assertEqual((sweep["jobs_read_by"], sweep["jobs_rows"]), ("the sweep", 1))
        self.assertEqual(sweep["copied"], {"accepted": 1})

    def slot_run(self, slot):
        os.environ["RUN_SLOT"] = slot
        try:
            return self.main()
        finally:
            os.environ.pop("RUN_SLOT", None)

    def test_a_second_morning_with_nothing_moved_skips_the_rejection_tables(self):
        """ADR-0062's Changes, 2026-10-19: the run hands every sweep the last
        copy step that finished, mornings included, so a morning with
        nothing to do reads `Jobs` and `accepted` alone. Mutation: "the
        morning's since is not passed"."""
        self.slot_run("morning")
        first = self.last_run_log()["sweep"]
        self.assertEqual(first["rejection_tables_read_for"], ["no copy step that finished is known"])
        self.fresh_machine()
        self.base.calls.clear()
        self.slot_run("morning")
        second = self.last_run_log()["sweep"]
        self.assertEqual((second["rejection_tables_read_for"], second["tables_read"]), ([], False))
        self.assertEqual(sorted({c["table"] for c in self.base.calls}),
                         ["tblCOPY0000000002", "tblJOBSFAKE000001"])

    def test_a_run_started_by_hand_reads_every_table(self):
        """Mutation: "a run started by hand reads only what a morning needs"."""
        self.slot_run("morning")
        self.fresh_machine()
        self.slot_run("manual")
        sweep = self.last_run_log()["sweep"]
        self.assertEqual((sweep["rejection_tables_read_for"], sweep["tables_read"]),
                         (["a run started by hand"], True))

    def test_a_failed_sweep_is_never_the_last_copy_step(self):
        """Its copy step may not have finished, so a status that moved before
        it must still count as moved. Mutation: "a failed sweep counts as a
        copy step"."""
        real = storage.read_recent_run_logs
        logs = [{"run_at": "a", "sweep": {"tables_read": True, "failure": None}},
                {"run_at": "b", "sweep": {"tables_read": True, "failure": "HttpError: 503"}},
                {"run_at": "c", "sweep": {"tables_read": False, "failure": None}},
                {"run_at": "d"}]
        storage.read_recent_run_logs = lambda count, test_mode: logs
        try:
            self.assertEqual(run_module.last_copy_step_at(False), "a")
            logs[:] = logs[1:]
            self.assertIsNone(run_module.last_copy_step_at(False))
        finally:
            storage.read_recent_run_logs = real

    def test_the_daily_steps_skip_the_evening_and_run_otherwise(self):
        for slot, daily in (("evening", False), ("morning", True), (None, True)):
            with self.subTest(slot=slot):
                os.environ.pop("RUN_SLOT", None)
                if slot:
                    os.environ["RUN_SLOT"] = slot
                self.main()
                self.assertIs(self.last_run_log()["sweep"]["daily"], daily)

    def test_an_outcome_is_committed_then_its_row_leaves_jobs_on_the_next_run(self):
        """The two-run verify, end to end: day 15 writes the store and the
        commit carries it; the next run restores it from the branch and only
        then deletes the row."""
        self.base.now = datetime.now(timezone.utc)
        self.jobs_row("greenhouse:1000", "rejected-poor-filtering", 16)
        self.assertEqual(self.main()[0], EXIT_OK)
        stored = json.loads(self.on_branch("data", "outcomes/rejected_poor_filtering.json"))
        self.assertEqual([r["identity"] for r in stored], ["greenhouse:1000"])
        self.assertEqual(len(self.base.rows("tblJOBSFAKE000001")), 1)
        self.fresh_machine()
        self.assertEqual(self.main()[0], EXIT_OK)
        self.assertEqual(self.base.rows("tblJOBSFAKE000001"), [])

    def test_an_aggregator_outcome_can_never_reach_the_public_branch(self):
        """ADR-0020's commit guard reads every outcome record's source."""
        storage.write_atomic("data/outcomes/accepted.json",
                             dumps([{"identity": "himalayas:x", "source": "himalayas"}]))
        code, _, err = self.main()
        self.assertEqual(code, 1)
        self.assertIn("refusing to commit outcomes/accepted.json", err)

    def test_a_failed_sweep_is_recorded_exits_2_and_counts(self):
        def broken(test_mode, used_this_month):
            raise AirtableConfigError("empty or unset: AIRTABLE_ACCEPTED_TABLE_ID")
        run_module.make_sweep_client = broken
        code, _, err = self.main()
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertIn("AIRTABLE_ACCEPTED_TABLE_ID", log["sweep"]["failure"])
        self.assertEqual(log["attention"]["failed_in_a_row"], 1)
        self.assertIn("the sweep failed", err)
        self.assertEqual(self.identities("data"), ["greenhouse:1000"], "the fetch was lost")

    def test_the_run_log_reports_the_month_and_each_board_its_reach(self):
        self.main()
        log = self.last_run_log()
        self.assertIn("month_to_date", log["budget"])
        board = next(b for b in log["boards"] if b["board"] == "greenhouse:careem")
        self.assertEqual(board["oldest_published"], RECENT.strftime("%Y-%m-%dT%H:%M:%SZ"))

    def test_an_aggregator_outcome_reaches_the_private_repository(self):
        """The second private push carries what the sweep wrote. Without it
        an aggregator row's outcome never reaches origin, is never verified,
        and the row never leaves `Jobs`. The audit of 2026-09-25, F5."""
        run_module.make_private_store = self.private_store
        self.base.now = datetime.now(timezone.utc)
        identity = "himalayas:https://x.test/h9"
        self.base.seed("tblJOBSFAKE000001",
                       {"Identity": identity, "Title": "AI Engineer", "Board": "himalayas:browse",
                        "Status": "rejected-poor-filtering"},
                       classified_at=self.base.now - timedelta(days=16))
        self.assertEqual(self.main()[0], EXIT_OK)
        log = self.last_run_log()
        self.assertIs(log["private_store"]["outcomes_pushed"], True)
        stored = self.in_private("data", "outcomes/rejected_poor_filtering.json")
        self.assertEqual([r["identity"] for r in stored], [identity])
        code, _ = self.git("show", "data:outcomes/rejected_poor_filtering.json")
        self.assertNotEqual(code, 0, "an aggregator outcome reached the public branch")

    def test_a_month_that_cannot_be_counted_never_costs_the_fetch(self):
        """The audit of 2026-09-25, F3: the count read in main() escaped every
        guard, so the run exited 1 and the workflow skipped the push. Now the
        sweep is skipped and says why, and the fetch is committed."""
        real = storage.read_month_run_logs

        def unreadable(month, test_mode):
            raise storage.StorageError("logs-runs/x.json does not hold a list of records")
        storage.read_month_run_logs = unreadable
        try:
            code, _, _ = self.main()
        finally:
            storage.read_month_run_logs = real
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertIn("could not be counted", log["sweep"]["failure"])
        self.assertEqual(log["sweep"]["calls_used"], 0)
        self.assertIn("StorageError", log["budget"]["failure"])
        self.assertEqual(self.identities("data"), ["greenhouse:1000"], "the fetch was lost")

    def test_the_copy_runs_when_the_closure_test_cannot_be_built(self):
        """The copy needs no closure test (the audit of 2026-09-25, nit 4). It
        still runs, the daily steps do not, and the run says why."""
        real = run_module.closure_for

        def broken(*a, **kw):
            raise ValueError("a run log without a boards list")
        run_module.closure_for = broken
        try:
            self.jobs_row("greenhouse:1000", "accepted", 1)
            code, _, _ = self.main()
        finally:
            run_module.closure_for = real
        self.assertEqual(code, EXIT_STOPPED_RESUMABLE)
        log = self.last_run_log()
        self.assertEqual(log["sweep"]["copied"], {"accepted": 1})
        self.assertIs(log["sweep"]["daily"], False)
        self.assertIn("closure test could not be built", log["sweep"]["failure"])


class TestTheJobsView(unittest.TestCase):
    """A1's view, read: what makes it no view."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.paths = {"local_agreement_dir": self.dir}
        self.now = datetime(2026, 11, 17, 20, 0, tzinfo=timezone.utc)

    def write(self, at, described=False, rows=None):
        run_module.write_jobs_view(self.paths, at, described,
                                   [{"id": "x", "fields": {"Identity": "greenhouse:1"}}]
                                   if rows is None else rows)

    def test_a_view_from_this_morning_serves(self):
        self.write("2026-11-17T05:00:00Z")
        rows, why = run_module.read_jobs_view(self.paths, self.now, False)
        self.assertEqual((rows, why), ([{"fields": {"Identity": "greenhouse:1"}}], None))

    def test_a_view_older_than_its_hours_is_no_view(self):
        """A morning that failed leaves yesterday's. Mutation: "a stale view
        serves"."""
        self.write("2026-11-16T21:59:00Z")
        rows, why = run_module.read_jobs_view(self.paths, self.now, False)
        self.assertIsNone(rows)
        self.assertIn("hours old", why)

    def test_a_view_dated_after_now_is_no_view(self):
        """Mutation: "a view from the future serves"."""
        self.write("2026-11-17T21:00:00Z")
        self.assertIsNone(run_module.read_jobs_view(self.paths, self.now, False)[0])

    def test_a_view_for_other_fields_is_no_view(self):
        """The description's four shown or not changes what is compared.
        Mutation: "a view for other fields serves"."""
        self.write("2026-11-17T05:00:00Z", described=True)
        rows, why = run_module.read_jobs_view(self.paths, self.now, False)
        self.assertIsNone(rows)
        self.assertIn("other set of fields", why)

    def test_an_unreadable_or_missing_view_is_no_view(self):
        """Mutation: "an unreadable view fails the projection"."""
        self.assertEqual(run_module.read_jobs_view(self.paths, self.now, False)[1],
                         "no view of Jobs is stored")
        for text in ("not json", "[]", '{"at": "2026-11-17T05:00:00Z"}',
                     '{"at": "2026-11-17T05:00:00Z", "rows": [1], "described": false}'):
            with self.subTest(text=text):
                with open(run_module.jobs_view_path(self.paths), "w", encoding="utf-8") as f:
                    f.write(text)
                rows, why = run_module.read_jobs_view(self.paths, self.now, False)
                self.assertIsNone(rows)
                self.assertIn("could not be read", why)


class TestBudgetLine(unittest.TestCase):
    CONFIG = run_module.load_sweep_config()

    def line(self, before, day, projection=5, sweep=4):
        log = {"airtable": {"calls_used": projection, "monthly_ceiling": 1000},
               "sweep": {"calls_used": sweep}}
        return run_module.budget_line(log, {"data": before, "data-test": 0}, self.CONFIG,
                                      datetime(2026, 10, day, 3, 40, tzinfo=timezone.utc))

    def test_past_sixty_percent_before_the_fifteenth_says_so(self):
        """ADR-0050's Confirmation: a month of logs past 60% before the
        fifteenth, and the report says so."""
        b = self.line(595, 12)
        self.assertEqual(b["month_to_date"], 604)
        self.assertIn("604 of 1000", b["warning"])

    def test_the_clearing_tools_calls_count_toward_the_line(self):
        log = {"airtable": {"calls_used": 5, "monthly_ceiling": 1000},
               "sweep": {"calls_used": 4}, "clearing": {"calls_used": 6}}
        b = run_module.budget_line(log, {"data": 590, "data-test": 0}, self.CONFIG,
                                   datetime(2026, 10, 12, 3, 40, tzinfo=timezone.utc))
        self.assertEqual(b["month_to_date"], 605)

    def test_at_the_line_or_after_the_fifteenth_is_quiet(self):
        self.assertIsNone(self.line(591, 12)["warning"])
        self.assertIsNone(self.line(800, 15)["warning"])


class TestRecordsLine(unittest.TestCase):
    """D3, the operator's approval of 2026-10-29 (Pakistan time): the base's
    records counted from what each run knows, with no call of its own."""

    CONFIG = run_module.load_sweep_config()

    def morning(self, **sweep):
        log = {"sweep": dict({"jobs_rows": 200, "deleted_from_jobs": 5,
                              "table_rows": {"accepted": 40},
                              "copied": {"accepted": 2, "rejected-not-a-fit": 3},
                              "copies_deleted": {"accepted": 1}}, **sweep),
               "projection": {"rows_in_base": 999}}
        previous = {"records": {"tables": {"rejected-not-a-fit": 50,
                                           "rejected-poor-filtering": 55,
                                           "accepted": 70}, "health": 39}}
        other = {"run_at": "2026-10-21T21:46:17Z", "records": {"own": 10}}
        return run_module.records_line(log, previous, other, self.CONFIG)

    def test_each_part_is_counted_as_this_run_knows_it(self):
        """`Jobs` as read less the sweep's deletions; `accepted` as read this
        run, not as last carried, with this run's copies and deletes; the
        rejection tables carried from the last count with this run's copies;
        `Health` carried; the test tables as their last run counted them.
        Mutations: "the sweep's deletions are not taken from Jobs' count",
        "a table not read this run is forgotten", "the copies made this run
        are not counted", "the other mode's tables are not counted"."""
        b = self.morning()
        self.assertEqual(b["tables"], {"jobs": 195, "accepted": 41, "rejected-not-a-fit": 53,
                                       "rejected-poor-filtering": 55})
        self.assertEqual((b["health"], b["own"], b["other_mode"], b["estimate"]),
                         (39, 383, 10, 393))
        self.assertEqual((b["unknown"], b["warning"]), ([], None))

    def test_past_the_line_it_warns(self):
        """Mutation: "the warning never fires"."""
        config = run_module.load_sweep_config()
        line = run_module.records_line(
            {"sweep": {"jobs_rows": 900}}, {"records": {"health": 0}}, None, config)
        self.assertIn("about 900 of its 1000", line["warning"])
        self.assertIsNone(run_module.records_line(
            {"sweep": {"jobs_rows": 849}}, {"records": {"health": 0}}, None, config)["warning"])

    def test_the_first_count_seeds_health_and_names_what_it_has_not_read(self):
        """No count before: `Health` is every row the logs record as sent,
        and a table never read is named, never guessed as nought."""
        seed = [{"health": {"sent": ["a", "b"]}}, {"health": {"sent": ["c"]}}, {}]
        b = run_module.records_line({"sweep": {"jobs_rows": 10}}, None, None, self.CONFIG,
                                    seed_logs=seed)
        self.assertEqual((b["health"], b["own"]), (3, 13))
        self.assertEqual(b["unknown"], ["accepted", "rejected-not-a-fit",
                                        "rejected-poor-filtering",
                                        run_module.OTHER_MODE_UNCOUNTED])

    def test_a_mode_that_has_never_counted_is_named_not_counted_as_nought(self):
        """The fifth audit's F13: every production log since D3 said `unknown:
        []` while adding nothing for the test tables. A later count of them
        clears it. Mutation: "the other mode's uncounted tables are not named"."""
        run_log = {"sweep": {"jobs_rows": 10, "table_rows": {"accepted": 1,
                                                             "rejected-not-a-fit": 1,
                                                             "rejected-poor-filtering": 1}}}
        prev = {"records": {"health": 0}}
        b = run_module.records_line(run_log, prev, {"run_at": "x"}, self.CONFIG)
        self.assertEqual(b["unknown"], [run_module.OTHER_MODE_UNCOUNTED])
        b = run_module.records_line(run_log, prev,
                                    {"run_at": "x", "records": {"own": 5}}, self.CONFIG)
        self.assertEqual((b["unknown"], b["estimate"]), ([], 18))

    def test_the_rows_this_run_sends_are_added_after(self):
        b = self.morning()
        run_module.add_sent_health_rows(b, {"rows_sent": 2})
        self.assertEqual((b["health"], b["own"], b["estimate"]), (41, 385, 395))

    def test_the_warning_is_one_health_row_a_month(self):
        """Mutation: "the warning is sent every run, not once a month"."""
        from src import health
        logs = [{"run_at": "2026-11-0%dT03:30:00Z" % d,
                 "records": {"warning": "the base holds about 900"}} for d in (2, 3)]
        rows = health.pending(logs, [], datetime(2026, 11, 3, 4, tzinfo=timezone.utc))
        self.assertEqual([r["Key"] for r in rows], ["records 2026-11"])

    def test_a_warning_at_or_past_the_limit_is_refused(self):
        """Mutation: "a warning past the limit is accepted"."""
        from src.config import SWEEP_PATH, ConfigError
        with open(SWEEP_PATH, encoding="utf-8") as f:
            doc = json.load(f)
        path = os.path.join(tempfile.mkdtemp(), "sweep.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(doc, records_warning_at=1000), f)
        with self.assertRaises(ConfigError):
            run_module.load_sweep_config(path)


class TestTheUnreviewedClock(unittest.TestCase):
    def test_an_unreviewed_row_leaves_after_thirty_days(self):
        """Thirty days again since 2026-12-23, his decision on his review of
        the clock: at 21 (C1, 2026-10-28 to 12-23) it removed rows shortly
        before batches of his it would have reached at 30, which now costs
        about 5 rows in `Jobs`. Mutation: "the unreviewed clock back at
        twenty-one days"."""
        self.assertEqual(run_module.load_sweep_config().unreviewed_after_days, 30)


class TestAttention(unittest.TestCase):
    def test_a_previous_log_that_is_not_an_object_never_raises(self):
        """attention() promises never to raise, because it runs before the
        commit. A previous log that parses but is not an object stops the
        count there instead."""
        failing = {"airtable": {"failure": "boom"}}
        real = storage.read_recent_run_logs
        storage.read_recent_run_logs = lambda count, test_mode=False: [["not an object"], failing]
        try:
            got = run_module.attention(failing, False, False)
        finally:
            storage.read_recent_run_logs = real
        self.assertEqual(got, {"failed_in_a_row": 2, "escalate": False})


class TestSummary(RunHarness):
    def test_summary_names_every_board_and_the_request_count(self):
        client = client_for({"careem": gh_payload(["AI Engineer"]),
                             "globalli": {"jobs": []}})
        text = summarise(Run([GH, GH2], client, now=NOW, matcher=MATCHER).execute())
        self.assertIn("greenhouse:careem", text)
        self.assertIn("greenhouse:globalli", text)
        self.assertIn("requests:", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
