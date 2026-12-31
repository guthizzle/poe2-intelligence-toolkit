#!/usr/bin/env python3
"""Where the time of a build went (job_time.py), the temporary review of it (effort_review.py), and the saved tricks a build's start shows (ledger.tricks). Made-up logs in an empty private folder.

    python tools/tests/test_effort_review.py

Stdlib only, no network, no PoB. Needs the game database for the names of skills and items.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import effort_review as er  # noqa: E402
import gaps  # noqa: E402
import job_time  # noqa: E402
import ledger  # noqa: E402
import records  # noqa: E402
import runlog  # noqa: E402

NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0) - dt.timedelta(hours=5)
JOB = f"{NOW:%Y%m%d-%H%M%S}-0001"
MINUTE = 60


def run(at: float, minutes: float, tool: str, args: str = "", **more) -> dict:
    return {"kind": "run", "id": f"{tool}{at}", "at": NOW.timestamp() + at * MINUTE, "s": minutes * MINUTE, "tool": tool, "args": args, "exit": 0, **more}


def measured(at: float, dps: float, loadout: str = "End") -> dict:
    return {"kind": "pob", "id": f"p{at}{loadout}", "at": NOW.timestamp() + at * MINUTE, "s": 1, "script": "build_check.py", "toolkit": True, "file": "b.xml", "loadout": loadout, "base": {"dps": dps, "ehp": 9}}


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.addCleanup(records.forget)
        self.dir = Path(d.name)
        p = mock.patch.dict(os.environ, {"POE2_DATA_DIR": d.name})
        p.start()
        self.addCleanup(p.stop)

    def log(self, *rows: dict, minutes: float = 100, job: str = JOB) -> dict:
        body = {"id": job, "kind": "build", "job": "Mudball Witch for maps", "started": NOW.isoformat(), "ended": (NOW + dt.timedelta(minutes=minutes)).isoformat(), "outcome": "finished"}
        (self.dir / "jobs").mkdir(exist_ok=True)
        (self.dir / "jobs" / f"{job}.json").write_text(json.dumps(body), encoding="utf-8")
        p = mock.patch.object(runlog, "rows", lambda _: list(rows))
        p.start()
        self.addCleanup(p.stop)
        return body

    def call(self, *args) -> str:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", *map(str, args)]), contextlib.redirect_stdout(out):
            er.main()
        return out.getvalue()


class Time(Case):
    def test_every_minute_counts_once(self):
        job = self.log(run(5, 10, "gear_tune.py", "a"), run(5, 10, "map_speed.py"),    # side by side: five each
                       run(20, 5, "mine.py"),                                          # five minutes before it: the agent
                       run(26, 0, "task.py", "reviewing \"Reader one\""), run(56, 0, "task.py", "reviewed \"Reader one\""),
                       run(60, 10, "gear_tune.py", "a"))                               # then 30 minutes of nothing
        s = job_time.split([job])
        self.assertEqual({k: round(v / MINUTE) for k, v in s["parts"].items()},
                         {"gear search": 15, "checks": 5, "own scripts": 5, "the agent's own work": 5 + 5 + 1 + 4, "review": 30, "waiting": 30})
        self.assertEqual(s["tools"]["gear_tune.py"]["again"], 1)
        self.assertEqual(round(s["after_review"]["gear search"] / MINUTE), 10)
        self.assertIn("reader one", job_time.told(s))

    def test_a_check_is_shown_once_and_only_when_a_number_moved(self):
        job = self.log(measured(1, 100), measured(1, 100, ""), measured(9, 100), measured(20, 250))
        self.assertEqual([(x["dps"], x["loadout"]) for x in job_time.split([job])["checked"]], [(100, "End"), (250, "End")])

    def test_words_find_the_jobs_of_a_build(self):
        self.log()
        self.assertEqual([j["id"] for j in job_time.of(["witch mudball"])[0]], [JOB])
        self.assertEqual(job_time.of(["teapot"]), ([], []))


class Review(Case):
    def test_each_costly_part_gets_an_outcome_and_the_next_review_hears_it(self):
        self.log(run(5, 60, "gear_tune.py"), run(70, 1, "map_speed.py"))
        which = self.call("pack", JOB).split(":")[0]
        self.assertTrue(which.startswith("ER-"))
        agent = "the agent's own work | keep | the idea | it found the engine in time"
        for wrong in (["gear search | keep | 2x damage | it doubled what the build does"], ["mud | keep | a | b c d e", agent], ["gear search | maybe | a | b c d e", agent],
                      ["gear search | speed up | 2x damage | it searched twice for nothing", agent]):
            with self.assertRaises(SystemExit):
                self.call("save", which, "--reader", "one", *(x for o in wrong for x in ("--outcome", o)))
        with contextlib.redirect_stdout(io.StringIO()):
            gap = gaps.report_tool("gear_tune.py", "a search in 10 minutes", "waited 60", 50, None)["id"]
        rest = [p["part"] for p in er.one(which)["parts"] if p["must"] and p["part"] not in ("gear search", "the agent's own work")]
        said = self.call("save", which, "--reader", "one", "--outcome", f"gear search | speed up | 2x damage | it searched twice for nothing | {gap}", "--outcome", agent,
                         *(x for part in rest for x in ("--outcome", f"{part} | drop | nothing | nobody was working then")))
        self.assertIn("SPEED UP gear search", said)
        self.assertIn("A PROPOSAL", said)
        self.assertIn(f"gear search took 60 min of 100: speed up. it searched twice for nothing ({gap}: still open)", self.call("pack", JOB))

    def test_it_is_asked_for_only_while_it_is_on_and_never_twice(self):
        self.assertEqual(er.asks(JOB), "")
        self.call("on", "--said", "made up")
        self.assertIn(JOB, er.asks(JOB))
        records.save("effort-reviews", {"id": "ER-1", "at": er.now(), "build": "x", "jobs": [JOB], "minutes": 1, "parts": [], "reader": "one"})
        self.assertEqual(er.asks(JOB), "")
        self.call("off", "--said", "made up")
        self.assertEqual(er.asks("another"), "")


class Tricks(Case):
    def test_the_best_evidence_comes_first_and_a_corrected_one_never(self):
        row = lambda n, sure, result, pieces, why="": {"id": f"C-{n}", "claim": f"claim {n}", "confidence": sure, "result": result, "pieces": pieces, "why": why}  # noqa: E731
        rows = [row(1, "unverified", "works", ["Cyclone"]), row(2, "pob-result", "works", ["Cyclone"]), row(3, "confirmed", "broken", ["cyclone"]), row(4, "confirmed", "works", ["Cyclone"]),
                row(5, "measured", "works", ["Comet"]), row(6, "likely", "partial", ["Cyclone"], "Corrects C-4: it fell short.")]
        with mock.patch.object(ledger, "rows", lambda _: rows):
            names, asc = ledger.named_in("a cyclone build for an Invoker")
            self.assertEqual((names, asc), ({"Cyclone"}, "Invoker"))
            said = ledger.tricks(names, asc)
            self.assertEqual([x.split()[0] for x in said], ["C-2", "C-6", "C-1", "C-3"])
            self.assertIn("UNPROVEN", said[2])
            self.assertIn("1 more", ledger.tricks(names, asc, 3)[-1])
            self.assertEqual(ledger.tricks(names, asc, leave_out="C-2 C-6 C-1 C-3"), [])


if __name__ == "__main__":
    unittest.main()
