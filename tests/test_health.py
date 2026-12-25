"""The health rows: what becomes one, and that each is sent once. The
operator's decision of 2026-10-07: one table for contract findings and run
failures, written only when something is wrong or new."""

import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import health

NOW = datetime(2026, 10, 7, 18, 0, tzinfo=timezone.utc)


def contract_log(run_at="2026-10-07T13:46:06Z", **platforms):
    return {"run_at": run_at, "platforms": platforms}


def run_log(run_at="2026-10-07T04:38:28Z", boards=(), **extra):
    return dict({"run_at": run_at, "boards": list(boards)}, **extra)


class TestWhatIsARow(unittest.TestCase):
    def test_a_healthy_check_and_a_healthy_run_are_no_rows(self):
        check = contract_log(lever={"status": "unchanged", "changes": []},
                             manatal={"status": "no board configured"})
        run = run_log(boards=[{"board": "greenhouse:careem", "status": "ok"},
                              {"board": "himalayas:pakistan", "status": "skipped"}],
                      airtable={"failure": None}, sweep={"failure": None})
        self.assertEqual(health.contract_events(check), [])
        self.assertEqual(health.run_events(run), [])

    def test_each_changed_field_is_a_row_and_ours_says_so(self):
        check = contract_log(lever={"status": "changed", "changes": [
            {"in": "posting", "field": "hostedUrl", "was": {"present": "all"},
             "now": {"present": "none"}},
            {"in": "posting", "field": "country", "was": "not in the stored fingerprint",
             "now": {"present": "some"}, "ours": "2026-10-02T20:36:10Z: we read it"}]})
        rows = health.contract_events(check)
        self.assertEqual([(r["Subject"], r["Status"]) for r in rows],
                         [("lever", "changed"), ("lever", "re-baselined")])
        self.assertIn("hostedUrl", rows[0]["Detail"])
        self.assertIn("ours, 2026-10-02T20:36:10Z: we read it", rows[1]["Detail"])
        self.assertEqual(rows[0]["Key"], "contract 2026-10-07T13:46:06Z lever posting.hostedUrl")
        self.assertEqual(rows[0]["When"], "2026-10-07T13:46:06.000Z")
        self.assertEqual(set(rows[0]), set(health.HEALTH_FIELDS))

    def test_a_failed_unreachable_or_new_platform_is_one_row(self):
        check = contract_log(
            greenhouse={"status": "check failed", "detail": "KeyError raised at contract.py:9 in shape"},
            lever={"status": "unreachable", "detail": "503 from the board"},
            manatal={"status": "baseline", "board": "manatal:abacus-consulting-3"})
        rows = {r["Subject"]: r for r in health.contract_events(check)}
        self.assertEqual(rows["greenhouse"]["Status"], "check failed")
        self.assertEqual(rows["lever"]["Detail"], "503 from the board")
        self.assertEqual(rows["manatal"]["Detail"], "manatal:abacus-consulting-3")

    def test_every_failing_part_of_a_run_is_a_row(self):
        run = run_log(boards=[{"board": "greenhouse:careem", "status": "failed", "detail": "500"},
                              {"board": "lever:x", "status": "not reached", "detail": "budget"}],
                      stopped="the budget of 500 was reached",
                      airtable={"failure": "PermanentError: 422"},
                      sweep={"failure": "the read failed"},
                      private_store={"failure": "could not push"},
                      clearing={"failure": "refused: no dry run"},
                      closure_failure="ValueError: bad log",
                      health={"failure": "CallBudgetExhausted"})
        subjects = [(r["Subject"], r["Status"]) for r in health.run_events(run)]
        self.assertEqual(subjects, [
            ("greenhouse:careem", "failed"), ("lever:x", "not reached"), ("fetch", "stopped"),
            ("projection", "failed"), ("sweep", "failed"), ("private store", "failed"),
            ("clearing tool", "failed"), ("closure test", "failed"), ("health", "failed")])


class TestTheWalkAndTheAgreementCheck(unittest.TestCase):
    """The fifth audit's F3: findings that were workflow warnings alone."""

    BOARD = "himalayas:pakistan"

    def _run(self, **board):
        return {"run_at": "2026-11-02T22:13:47Z",
                "boards": [dict(board=self.BOARD, status="ok", **board)]}

    def test_a_disagreement_is_a_row_with_its_count_and_nothing_of_a_posting(self):
        """Mutation: "a disagreement stays a workflow warning"."""
        [r] = health.run_events(self._run(agreement={"disagreements": 2}))
        self.assertEqual((r["Subject"], r["Status"]), (self.BOARD, "disagreement"))
        self.assertIn("2 posting(s)", r["Detail"])
        self.assertEqual(r["Key"], "run 2026-11-02T22:13:47Z %s agreement" % self.BOARD)

    def test_no_disagreement_is_no_row(self):
        """A check that agreed is the healthy case. Mutation: "every agreement
        check is a row"."""
        self.assertEqual(health.run_events(self._run(agreement={"disagreements": 0})), [])
        self.assertEqual(health.run_events(self._run()), [])

    def test_a_failed_check_is_a_row(self):
        """Mutation: "a check that failed says nothing"."""
        [r] = health.run_events(self._run(agreement={"failure": "HttpError: 500"}))
        self.assertEqual(r["Status"], "agreement check failed")
        self.assertEqual(r["Detail"], "HttpError: 500")

    def test_a_capped_walk_is_one_row_a_month_for_a_board(self):
        """A week's batch caps every morning, and one row says so. Mutations:
        "a capped walk reaches no row"; "a capped walk is a row every run"."""
        first = health.run_events(self._run(capped=True))
        later = dict(self._run(capped=True), run_at="2026-11-03T05:36:01Z")
        [a], [b] = first, health.run_events(later)
        self.assertEqual(a["Status"], "capped")
        self.assertEqual(a["Key"], b["Key"])
        self.assertEqual(a["Key"], "capped %s 2026-11" % self.BOARD)
        self.assertEqual(health.run_events(self._run(capped=False)), [])


class TestSentOnce(unittest.TestCase):
    def failing_run(self, run_at, **extra):
        return run_log(run_at=run_at, airtable={"failure": "PermanentError: 503"}, **extra)

    def test_an_event_recorded_as_sent_is_not_sent_again(self):
        first = self.failing_run("2026-10-06T05:11:15Z")
        [event] = health.pending([first], [], NOW)
        later = run_log(run_at="2026-10-06T18:50:32Z", health={"sent": [event["Key"]]})
        self.assertEqual(health.pending([first, later], [], NOW), [])

    def test_an_event_no_run_sent_is_sent_by_the_next(self):
        """Airtable down: the run that found it could not send it."""
        first = self.failing_run("2026-10-06T05:11:15Z", health={"failure": "503", "sent": []})
        keys = [r["Key"] for r in health.pending([first], [], NOW)]
        self.assertCountEqual(keys, ["run 2026-10-06T05:11:15Z projection",
                                     "run 2026-10-06T05:11:15Z health"])

    def test_an_event_older_than_the_window_is_not_sent(self):
        old = self.failing_run("2026-09-29T05:00:00Z")
        self.assertEqual(health.pending([old], [], NOW), [])

    def test_contract_findings_are_pending_too_and_each_key_once(self):
        check = contract_log(lever={"status": "unreachable", "detail": "503"})
        rows = health.pending([], [check, check], NOW)
        self.assertEqual([r["Key"] for r in rows], ["contract 2026-10-07T13:46:06Z lever"])

    def test_oldest_first(self):
        a = self.failing_run("2026-10-07T04:38:28Z")
        b = self.failing_run("2026-10-05T04:23:51Z")
        self.assertEqual([r["When"][:10] for r in health.pending([a, b], [], NOW)],
                         ["2026-10-05", "2026-10-07"])


class TestScheduledSlots(unittest.TestCase):
    """His answer of 2026-12-23 on version 1.0.0's "every scheduled run
    happens": a slot GitHub never started is made seen, and a fixed-window
    feed that may have missed postings between two runs too."""

    def test_the_slots_are_the_workflows_crons_and_run_slot_names(self):
        """The constant and the workflow cannot drift apart unseen."""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, ".github", "workflows", "fetch.yml"), encoding="utf-8") as f:
            text = f.read()
        for name, hour, minute in health.SLOTS:
            cron = "%d %d * * *" % (minute, hour)
            self.assertIn('- cron: "%s"' % cron, text)
            self.assertIn("github.event.schedule == '%s' && '%s'" % (cron, name), text)

    def test_a_slot_no_run_was_started_for_is_a_row_once_its_day_has_passed(self):
        """The case built to defeat it: a run 20 hours late still counts for
        its slot, and the evening of 12-02 has none. Mutation: "a missed slot
        is never a row"."""
        now = datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc)
        logs = [run_log("2026-12-01T05:00:00Z", slot="morning"),
                run_log("2026-12-01T19:00:00Z", slot="evening"),
                run_log("2026-12-02T20:00:00Z", slot="morning"),
                run_log("2026-12-03T05:00:00Z", slot="morning"),
                run_log("2026-12-03T14:00:00Z", slot="evening")]
        rows = health.slot_events(logs, now)
        self.assertEqual([r["Key"] for r in rows], ["slot 2026-12-02T13:00Z evening"])
        self.assertEqual(rows[0]["Status"], "missed slot")

    def test_logs_from_before_slots_were_recorded_raise_nothing(self):
        """Mutation: "slots are checked from before the first recorded one"."""
        now = datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc)
        logs = [run_log("2026-12-01T05:00:00Z"), run_log("2026-12-03T14:00:00Z", slot="evening")]
        self.assertEqual(health.slot_events(logs, now), [])
        self.assertEqual(health.slot_events([run_log("2026-12-03T14:00:00Z")], now), [])

    def test_a_full_window_that_did_not_reach_the_run_before_is_a_row(self):
        """A fixed feed read whole, its oldest posting after the board's last
        good run; not when the window was not full, nor for a board read
        whole. Mutation: "a window gap is never a row"."""
        def board(name, fetched, oldest):
            return {"board": name, "status": "ok", "fetched": fetched, "oldest_published": oldest}
        logs = [run_log("2026-12-01T05:00:00Z", boards=[board("remoteok:remoteok-feed", 100,
                                                              "2026-11-28T00:00:00Z"),
                                                        board("jobgether:pakistan", 24,
                                                              "2026-11-28T00:00:00Z"),
                                                        board("greenhouse:careem", 3,
                                                              "2026-11-28T00:00:00Z")]),
                run_log("2026-12-02T05:00:00Z", boards=[board("remoteok:remoteok-feed", 100,
                                                              "2026-12-01T09:00:00Z"),
                                                        board("jobgether:pakistan", 24,
                                                              "2026-12-01T09:00:00Z"),
                                                        board("greenhouse:careem", 3,
                                                              "2026-12-01T09:00:00Z")])]
        rows = health.window_events(logs)
        self.assertEqual([r["Key"] for r in rows],
                         ["window 2026-12-02T05:00:00Z remoteok:remoteok-feed"])
        logs[1]["boards"][0]["oldest_published"] = "2026-11-30T09:00:00Z"
        self.assertEqual(health.window_events(logs), [])

    def test_a_full_window_sent_is_judged_on_what_was_sent_not_what_parsed(self):
        """Brief 25, item 3: Remote OK sends 100 items, its legal notice among
        them, so a full window parses to 99 postings; the check reads `served`.
        A log from before `served` was logged falls back to `fetched`.
        Mutation: "the window check reads the postings parsed"."""
        def board(served, fetched, oldest):
            b = {"board": "remoteok:remoteok-feed", "status": "ok", "fetched": fetched,
                 "oldest_published": oldest}
            if served is not None:
                b["served"] = served
            return b
        first = run_log("2026-12-01T05:00:00Z", boards=[board(100, 99, "2026-11-28T00:00:00Z")])
        full = run_log("2026-12-02T05:00:00Z", boards=[board(100, 99, "2026-12-01T09:00:00Z")])
        self.assertEqual([r["Key"] for r in health.window_events([first, full])],
                         ["window 2026-12-02T05:00:00Z remoteok:remoteok-feed"])
        short = run_log("2026-12-02T05:00:00Z", boards=[board(98, 97, "2026-12-01T09:00:00Z")])
        self.assertEqual(health.window_events([first, short]), [])
        old = run_log("2026-12-02T05:00:00Z", boards=[board(None, 99, "2026-12-01T09:00:00Z")])
        self.assertEqual(health.window_events([first, old]), [])

    def test_both_reach_pending_once(self):
        now = datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc)
        logs = [run_log("2026-12-01T19:00:00Z", slot="evening"),
                run_log("2026-12-03T05:00:00Z", slot="morning")]
        keys = [r["Key"] for r in health.pending(logs, [], now)]
        self.assertIn("slot 2026-12-02T00:00Z morning", keys)
        self.assertEqual(len(keys), len(set(keys)))
        sent = logs + [run_log("2026-12-04T05:00:00Z", slot="morning",
                               health={"sent": keys})]
        self.assertEqual([r["Key"] for r in health.pending(sent, [], now)
                          if r["Key"].startswith("slot")], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
