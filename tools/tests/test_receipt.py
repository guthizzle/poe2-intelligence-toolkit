#!/usr/bin/env python3
"""Tests for receipts (tools/receipt.py, tools/task.py) with made-up builds and checks. Run: python tools/tests/test_receipt.py"""
from __future__ import annotations

import contextlib
import copy
import io
import itertools
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_view  # noqa: E402
import check  # noqa: E402
import receipt  # noqa: E402
import records  # noqa: E402
import setup_toolkit  # noqa: E402
import shopping_list  # noqa: E402
import task  # noqa: E402

GOOD = {"commit": "abc1234", "behind": 0, "tools": [], "rules": [], "other": 0, "checked": True}
CHECK_BUILD = task.check_build
CHECKED = {"loadouts": [{"loadout": "Maps (lvl 80)", "level": 80, "dps": 1000.0, "chaos_res": 60}],
           "findings": [{"id": "mana@maps", "loadout": "Maps (lvl 80)", "level": "fail", "what": "mana runs out", "evidence": "-5 a second"}]}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(records.forget)  # Windows can't delete an open database
        self.dir = Path(tmp.name)
        self.file = self.dir / "made up.xml"
        self.file.write_text("<PathOfBuilding2>\n</PathOfBuilding2>\n", encoding="utf-8")
        self.version, self.found = copy.deepcopy(GOOD), copy.deepcopy(CHECKED)
        for patch in (mock.patch.object(task.toolkit, "version", lambda **_: self.version),
                      mock.patch.object(task, "check_build", lambda _: copy.deepcopy(self.found)),
                      mock.patch.object(task.outcomes, "at_start", lambda kind: []),      # it reads every sale and fight
                      mock.patch.object(task.runlog, "CURRENT", self.dir / "job.json"),
                      mock.patch.object(task.runlog, "LOCAL", self.dir / "logs"),
                      mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir / "private"), "POE2_UPDATED": "1"})):
            patch.start()
            self.addCleanup(patch.stop)

    def run_task(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = task.main(list(args))
        return code, out.getvalue()

    def finish(self, *more: str) -> tuple[int, str]:
        return self.run_task("finish", "build", str(self.file), "--skip", "saved=a test", "--skip", "started=a test", "--skip", "last-read=a test", "--gaps", "none", "--web", "none", *more)

    def passed(self) -> None:
        self.found["findings"] = []
        self.assertEqual(self.finish()[0], 0)


class Finish(Case):
    def test_a_build_file_outside_its_folder_is_refused(self):
        self.found["findings"] = []
        good = self.dir / "private" / "builds" / "Witch" / "Made Up" / "made up - dev.xml"
        bad = self.dir / "private" / "builds" / "made up - dev.xml"
        for f in (good, bad):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(self.file.read_text(encoding="utf-8"), encoding="utf-8")
        self.file = bad
        code, out = self.finish()
        self.assertEqual(code, 2)
        self.assertIn("builds/<Class>/<Build>/", out)
        self.assertEqual(self.finish("--skip", "place=a trial build")[0], 0)
        self.file = good
        code, out = self.finish()
        self.assertEqual(code, 0, out)
        self.assertIn("Path of Building: Builds/", out)
    def test_a_failed_check_is_on_the_receipt_and_blocks_delivery(self):
        code, out = self.finish()
        self.assertEqual(code, 1)
        self.assertIn("1 checks FAILED", out.splitlines()[-1])
        self.assertIn("mana@maps", receipt.problem(self.file))

    def test_a_reason_excuses_it_and_is_shown(self):
        for key in ("mana@maps", "mana"):
            with self.subTest(key):
                receipt.reasons_file(self.file).unlink(missing_ok=True)
                code, out = self.finish("--accept", f"{key}=only used for one minute")
                self.assertEqual(code, 0)
                self.assertIn("1 accepted with a reason", out.splitlines()[-1])
                self.assertIn("only used for one minute", out)
                self.assertEqual(receipt.problem(self.file), "")

    def test_refused_while_a_tool_or_rule_is_behind(self):
        self.version |= {"behind": 3, "tools": ["tools/x.py"]}
        code, out = self.finish()
        self.assertEqual(code, 2)
        self.assertIn("tools/x.py", out)
        self.assertFalse(receipt.beside(self.file).exists())

    def test_library_changes_behind_and_offline_are_only_stated(self):
        self.version |= {"behind": 3, "other": 4}
        self.assertIn("3 library changes behind", self.finish()[1])
        self.version |= {"behind": 0, "checked": False}
        self.assertIn("version not checked", self.finish()[1])

    def test_a_missing_step_needs_a_reason(self):
        code, out = self.run_task("finish", "build", str(self.file))
        self.assertEqual((code, "--saved" in out, "task.py start build" in out), (2, True, True))
        self.assertEqual(self.run_task("finish", "build", str(self.file), "--skip", "saved=")[0], 2)
        self.assertEqual(self.run_task("finish", "build", str(self.file), "--skip", "typo=x")[0], 2)

    def test_saved_ids_must_exist(self):
        code, out = self.run_task("finish", "build", str(self.file), "--saved", "0025, mechanics/not-a-page")
        self.assertEqual(code, 2)
        self.assertIn("mechanics/not-a-page", out)
        self.assertNotIn("0025", out)

    def test_everything_missing_is_said_at_once(self):
        code, out = self.run_task("finish", "build", "gone.xml", "--saved", "C-9999")
        self.assertEqual((code, [w for w in ("C-9999", "gone.xml", "start build", "--gaps") if w not in out]), (2, []))

    def test_a_test_can_be_named_and_research_may_be_a_line(self):
        self.assertEqual(task.known_ids("T-0038"), ["T-0038"])
        skips = ("--skip", "saved=t", "--skip", "started=t", "--gaps", "none")
        code, out = self.run_task("finish", "research", "toads can't reach 50M", *skips)
        self.assertEqual((code, "without a page" in out), (2, True))
        code, out = self.run_task("finish", "research", "bleed never stacks", "--run", "find.py --open mechanics/bleed", *skips)
        self.assertEqual(code, 0, out)

    def test_other_kinds_prove_with_read_only_toolkit_commands(self):
        for command in ("prices.py add x", "rm -rf /", "trade_service.py search", "../evil.py", "prices.py"):
            with self.subTest(command):
                self.assertEqual(self.run_task("finish", "price", "x", "--run", command, "--skip", "saved=t", "--skip", "started=t", "--gaps", "none")[0], 2)
        self.assertEqual(self.run_task("finish", "price", "x", "--skip", "saved=t", "--skip", "started=t", "--gaps", "none")[0], 2)
        code, out = self.run_task("finish", "price", "ages", "--run", "python tools/prices.py --help", "--skip", "saved=t", "--skip", "started=t", "--gaps", "none")
        self.assertEqual(code, 2, out)
        code, out = self.run_task("finish", "research", "mechanics/bleed", "--skip", "saved=t", "--skip", "started=t", "--gaps", "none")
        self.assertEqual(code, 0, out)
        made = next((self.dir / "private" / "receipts").glob("*.json"))
        self.assertEqual(len(receipt.read(made)["runs"]), 2)
        self.assertEqual(self.run_task("verify", str(made))[0], 0)

    def test_a_rare_is_never_priced_without_a_valuation(self):
        ran = lambda command, output="": [{"command": command, "exit": 0, "output": output}]  # noqa: E731
        for command in ("listings.py find staff", "listings.py value --item x"):
            self.assertIn("item_value.py <file>", task.result_check.unpriced("30 div", ran(command)))
        missing = ran("item_value.py x", "ESTIMATE 235 div\n| Missing | nothing | no +4 levels in the data | none | |")
        self.assertIn("call it an estimate", task.result_check.unpriced("30 div", missing))
        self.assertEqual("", task.result_check.unpriced("Estimate: 235 div, from the same line on other items", missing))
        self.assertEqual("", task.result_check.unpriced("5 div", ran("item_value.py x", "ESTIMATE 5.0 div")))
        self.assertEqual("", task.result_check.unpriced("5 div", ran("prices.py show x")))

    def test_a_crafts_numbers_come_from_the_route_finder_or_are_called_unchecked(self):
        ran = lambda command, whole: [{"command": command, "exit": 0, "whole": whole}]  # noqa: E731
        best = "Good Bow\n    good-bow\n    19.2 div a try, loses 6% of the time\nGloves\n    gloves--by-hand\n    21 div a try"
        self.assertIn("no run", task.result_check.unproven("19 div a try", ran("craft_rules.py x", "19 div"), []))
        self.assertEqual("", task.result_check.unproven("+19 div a try, loses 6%", ran("craft.py best --bank 50", best), []))
        self.assertIn("57", task.result_check.unproven("19 div a try, 1 in 57", ran("craft.py best", best), []))
        self.assertIn("40, 60", task.result_check.unproven("sells for 40 to 60 div", ran("craft.py best", best), []))
        self.assertIn("21", task.result_check.unproven("gloves: 21 div a try", ran("craft.py best", best), []))   # chances typed in by an agent
        self.assertIn("typed in", task.result_check.unproven("21 div", ran("craft.py show gloves", best), []))
        self.assertIn("own method", task.result_check.unproven("19 div", ran("craft.py best", best), [{"tool": "craft.py find"}]))
        self.assertEqual("", task.result_check.unproven("19 div", ran("craft.py best", best), [{"tool": "mods.py"}]))

    def test_a_result_that_its_commands_did_not_print_fails_until_there_is_a_reason(self):
        ran = lambda command, whole: [{"command": command, "exit": 0, "whole": whole, "output": whole}]  # noqa: E731
        found = lambda *args, **more: {f["id"]: f["reason"] for f in task.result_check.findings(*args, **more)}  # noqa: E731
        three = ran("item_value.py ring.txt", "ESTIMATE 3.2 div, 2 to 5")
        self.assertEqual(found("price", "worth 500 div", three, {}), {"numbers": None})
        self.assertEqual(found("price", "list it at 3 div", three, {}), {})
        self.assertEqual(found("price", "a search link", three, {}, no_price=True), {})
        self.assertEqual(found("research", "it lasts 9 days and gives 30%", ran("find.py x", "30% for 5 days"), {"numbers": "counted from the log"}), {"numbers": "counted from the log"})
        self.assertEqual(found("tool", "500 div", three, {}), {})

    def test_a_craft_with_faults_or_without_readers_is_not_finished(self):
        import craft
        ran = [{"command": "craft.py show good-bow", "exit": 0, "whole": "19 div", "output": ""}]
        for faults, state, want in (("", "passed", []), ("half way", "passed", ["craft-faults"]), ("", "waiting", ["craft-readers"]), ("half way", "failed", ["craft-faults", "craft-readers"])):
            with mock.patch.object(craft, "route", lambda name: {"id": "r1", "craft": name, "faults": faults}), mock.patch.object(craft, "reviewed", lambda run: state):
                self.assertEqual([f["id"] for f in task.result_check.findings("craft", "19 div", ran, {})], want)

    def test_a_craft_receipt_says_so(self):
        code, out = self.run_task("finish", "craft", "gloves make 21 div", "--run", "craft_rules.py \"No Such Base\" --clears", "--skip", "saved=t", "--skip", "last-read=t", "--skip", "started=t", "--gaps", "none")
        self.assertIn("NUMBERS UNCHECKED", out.splitlines()[-1])
        self.assertNotIn("no failed checks", out.splitlines()[-1])
        self.assertNotIn("whole", next((self.dir / "private" / "receipts").glob("*.json")).read_text(encoding="utf-8"))

    def test_web_visits_are_logged_before_a_job_ends(self):
        job = {"id": "20260101-000000-0001", "kind": "price", "job": "x", "started": "2026-01-01T00:00:00+00:00", "own_methods": []}
        task.save_job(job)
        task.runlog.CURRENT.write_text(json.dumps({"id": job["id"]}), encoding="utf-8")
        asked = lambda *more: self.run_task("finish", "price", "x", "--run", "prices.py age", "--skip", "saved=t", "--gaps", "none", *more)  # noqa: E731
        self.assertIn("--web none", asked()[1])                       # nothing watched it
        self.assertIn("own word", asked("--web", "none")[1].splitlines()[-1])
        task.save_job(job)
        task.runlog.saw("watching", "yes")
        self.assertNotIn("own word", asked()[1].splitlines()[-1])     # watched, and nothing seen: nothing to say
        task.save_job(job)
        task.runlog.saw("web", "poe.ninja")
        code, out = asked("--web", "none")
        self.assertEqual((code, "log the web visits to poe.ninja" in out), (2, True))
        task.gaps.log("G-x", "gear", "https://poe.ninja/poe2", "stale", "1.0", job["id"], "private", "gear")
        self.assertIn("1 web lookups logged", asked()[1].splitlines()[-1])

    def test_a_price_job_that_names_no_price_says_so(self):
        ran = [{"command": "trade_link.py x", "exit": 0, "output": "https://..."}]
        self.assertIn("--no-price", task.result_check.unpriced("a link to the belt", ran))
        self.assertEqual("", task.result_check.unpriced("a link to the belt", ran, True))
        self.assertIn("names a price", task.result_check.unpriced("the belt costs 5 div", ran, True))
        code, out = self.run_task("finish", "price", "saved listings of staves", "--run", "listings.py find staff", "--no-price", "--skip", "saved=t", "--skip", "started=t", "--gaps", "none")
        self.assertIn("names no price", out.splitlines()[-1], out)

    def test_a_proof_only_reads(self):
        for command in ("skill_test.py \"Ice Strike\" --keep x.xml", "hideout.py write x", "hideout.py move x 1"):
            with self.subTest(command), self.assertRaises(task.Missing):
                task.run_again("research", command)
        with self.assertRaises(task.Missing):
            task.run_again("price", "trade_service.py result 1 --out=x")
        with self.assertRaises(task.Missing):
            task.run_again("price", "trade_service.py visits")

    def test_judging_another_build_ends_a_build_job(self):
        started = {"id": "20260101-000000-0002", "kind": "build", "job": "x", "started": "2026-01-01T00:00:00+00:00", "own_methods": []}
        done = {"command": "x", "exit": 0, "output": "", "whole": ""}
        for command, code in (("mechanic.py x", 2), ("build_numbers.py compare a.xml b.xml", 0)):
            task.save_job(started)
            task.runlog.CURRENT.write_text(json.dumps({"id": started["id"]}), encoding="utf-8")
            with mock.patch.object(task, "run_again", lambda kind, command: dict(done)):
                got, out = self.run_task("finish", "research", "their build is weaker", "--run", command, "--skip", "saved=t", "--gaps", "none", "--web", "none")
            self.assertEqual(got, code, out)

    def test_a_tool_job_is_proven_by_its_tests(self):
        said = ("--skip", "saved=t", "--skip", "started=t", "--gaps", "none")
        self.assertIn("tests/run.py --suite", self.run_task("finish", "tool", "x", "--run", "ask.py", *said)[1])
        got = task.run_again("tool", "python tools/tests/run.py --suite \"page formats that no suite has\"")
        self.assertEqual((got["exit"], got["command"].startswith("tests/run.py")), (2, True))
        with mock.patch.object(task, "run_again", lambda kind, command: {"command": command, "exit": 0, "output": "ok   receipts  5 tests  1.2 s", "whole": ""}):
            self.assertEqual(self.run_task("finish", "tool", "x", "--run", "tests/run.py --suite receipts", *said)[0], 0)
        made = next((self.dir / "private" / "receipts").glob("*.json"))
        self.assertEqual([r["command"] for r in receipt.read(made)["runs"]], ["check.py", "tests/run.py --suite receipts"])
        with mock.patch.object(task, "run_again", lambda kind, command: {"command": command, "exit": 0, "output": "ok   receipts  5 tests  9.9 s", "whole": ""}):
            self.assertEqual(self.run_task("verify", str(made))[0], 0)   # only the time differs

    def test_an_in_game_file_gets_a_receipt_when_its_pob_file_has_one(self):
        planner = self.file.with_name("made up.build")
        planner.write_text("{}", encoding="utf-8")
        said = ("--skip", "saved=t", "--skip", "last-read=t", "--skip", "started=t", "--gaps", "none")
        import build_check
        with mock.patch.object(task, "check_build", CHECK_BUILD), \
                mock.patch.object(build_check, "check", lambda f, **_: {"loadouts": [], "findings": []}):
            code, out = self.run_task("finish", "build", str(planner), *said)
            self.assertEqual((code, "it has no receipt" in out), (1, True), out)
        self.passed()
        with mock.patch.object(task, "check_build", CHECK_BUILD), \
                mock.patch.object(build_check, "check", lambda f, **_: {"loadouts": [], "findings": []}):
            code, out = self.run_task("finish", "build", str(planner), *said)
            self.assertEqual(code, 0, out)
            self.assertIn("in-game file checked", out.splitlines()[-1])
            self.file.unlink()
            self.assertIn("WARN pob-file", self.run_task("finish", "build", str(planner), *said)[1])

    def test_a_long_result_is_refused_in_words(self):
        code, out = self.run_task("finish", "build", "a very long result " * 40, "--skip", "saved=t", "--skip", "last-read=t", "--skip", "started=t", "--gaps", "none")
        self.assertEqual((code, "is not a PoB build file" in out), (2, True), out)

    def test_an_id_after_a_long_title_is_found(self):
        with mock.patch.object(task, "ROOT", self.dir):
            (self.dir / "decisions").mkdir()
            (self.dir / "decisions/x.md").write_text(f"---\ntitle: {'long ' * 90}\nid: 9998\n---\n", encoding="utf-8")
            self.assertEqual(task.known_ids("9998"), ["9998"])

    def test_every_craft_calculator_proves_a_craft(self):
        self.assertLessEqual({"craft.py", "craft_rules.py", "mods.py"}, set(task.PROOF["craft"]))

    def test_every_proof_names_a_real_tool(self):
        for scripts in task.PROOF.values():
            for name in scripts:
                self.assertTrue((task.ROOT / "tools" / name).is_file(), name)


class Interim(Case):
    """An answer the owner acts on before the build is finished: a class was recommended on a tree copied from the other class, and nobody had looked at it."""
    PASSED = ([{"id": "LR-1", "reader": "Ann", "kept": []}], [])

    def interim(self, read, *more: str) -> tuple[int, str]:
        with mock.patch.object(task.last_read, "interim", lambda files: read):
            return self.run_task("finish", "build", str(self.file), "--interim", "level as the teapot class", *more)

    def test_no_answer_without_a_reader_who_saw_the_trees(self):
        code, out = self.interim(([], ["b.xml: nobody read it as the owner would see it"]))
        self.assertEqual(code, 2)
        self.assertIn("last_read.py pack interim", out)

    def test_a_read_answer_gets_a_line_that_says_it_is_no_finished_build(self):
        code, out = self.interim(self.PASSED)
        self.assertEqual(code, 0, out)
        self.assertIn("NOT A FINISHED BUILD: 1 other checks still fail", out)
        self.assertIn("last reader passed it (LR-1)", out)
        self.assertFalse(receipt.beside(self.file).exists(), "the build itself has no receipt from this")

    def test_a_tree_that_wastes_points_stops_it_whoever_read_it(self):
        for ident in ("idle-passive:7@maps", "poor-branch:7@maps", "points@maps"):
            self.found["findings"] = [{"id": ident, "loadout": "Maps", "level": "fail", "what": "7 points for a bow passive"}]
            code, out = self.interim(self.PASSED)
            self.assertEqual(code, 1, ident)
            self.assertIn("1 checks FAILED", out)

    def test_a_comparison_finished_as_research_needs_the_reader_too(self):
        run = f"build_numbers.py compare '{self.file}::Maps'"
        said = lambda kind, runs, job=None: task.unlooked(mock.Mock(kind=kind, run=runs), job)  # noqa: E731
        self.assertIn("nobody read it", said("research", [run]))
        self.assertEqual(said("research", ["find.py x"]), "")
        with mock.patch.object(task.last_read, "interim", lambda files: self.PASSED):
            self.assertEqual(said("research", [run]), "")
        with mock.patch.object(task.runlog, "rows", lambda job: [{"kind": "run", "tool": "fair_compare.py", "exit": 0}]):
            self.assertIn("fair_compare.py", said("build", [], {"id": "j"}))
            self.assertEqual(said("tool", [], {"id": "j"}), "")
            with mock.patch.object(task.last_read, "passed_in", lambda job: True):
                self.assertEqual(said("build", [], {"id": "j"}), "")


class Start(Case):
    """What a job is told before it begins, and what is kept of it."""

    def start(self, kind="build", job="made up mudball witch tree") -> str:
        code, out = self.run_task("start", kind, job)
        self.assertEqual(code, 0, out)
        return out

    def test_every_kind_prints_its_tools_limits_and_rules(self):
        self.assertEqual({p.stem for p in task.job_guide.JOBS.glob("*.md")} - {"README"}, set(task.PROOF))
        for kind in task.PROOF:
            with self.subTest(kind):
                out = self.start(kind)
                for part in ("## Past verdicts", "## Library", "## Earlier results", "can't do", "# How to ", *["## Rules"] * (kind != "build"), "## Save what you learned"):
                    self.assertIn(part, out)
                page = (task.job_guide.JOBS / f"{kind}.md").read_text(encoding="utf-8")
                self.assertLess(len(page), 8000)
                for name in re.findall(r"(?:tools|projects|governance|research|data|ledgers)/[\w/.-]*\w", page):
                    if name != "ledgers/pob-deltas.jsonl":   # private in a fresh copy
                        self.assertTrue((task.ROOT / name).exists(), f"{kind}.md names {name}")

    def test_a_past_verdict_on_the_build_named_is_shown(self):
        import ledger
        rows = {"verdicts": [{"id": "V-9999", "date": "2026-01-01", "build": "mudball-witch", "subject": "a stance swap", "kind": "build",
                              "verdict": "rejected", "quote": "no", "lesson": "No stances.", "tags": [], "watch": [], "_line": 1}], "combos": []}
        there = self.dir / "there"
        there.touch()
        with mock.patch.object(ledger, "rows", lambda name: rows.get(name, [])), mock.patch.object(ledger, "path", lambda name: there):
            self.assertIn("V-9999 rejected: a stance swap. No stances.", self.start())
            self.assertNotIn("V-9999", self.start(job="falling thunder monk"))
        with mock.patch.object(ledger, "path", lambda name: self.dir / "gone"):
            self.assertIn("can't be checked", self.start())

    def test_the_next_job_sees_the_result_and_the_method_that_replaced_a_tool(self):
        self.start()
        self.assertEqual(self.run_task("own-method", "tree_weights.py", "--limit", "one branch at a time", "--mine", "9")[0], 2)
        self.assertEqual(self.run_task("own-method", "tree_weights.py", "--limit", "one branch at a time", "--mine", "9", "--tool", "8")[0], 0)
        self.found["findings"] = []
        self.assertEqual(self.run_task("finish", "build", str(self.file), "--skip", "saved=t", "--skip", "last-read=t", "--gaps", "none", "--web", "none")[0], 0)
        body = receipt.read(receipt.beside(self.file))
        self.assertEqual((body["job"]["own_methods"][0]["mine"], body["job"]["time"]["minutes"] < 1), ("9", True))
        self.assertIsNone(task.current())
        self.assertEqual(self.run_task("own-method", "x", "--limit", "y")[0], 2)
        out = self.start(job="another mudball witch")
        self.assertIn("tree_weights.py: one branch at a time. Instead: own method: 9, against the tool's 8", out)
        self.assertIn(body["id"], out)
        self.assertNotIn("never finished", out)

    def test_the_folder_for_private_data_is_remembered(self):
        with mock.patch.object(task, "ROOT", self.dir):
            (self.dir / "local").mkdir()
            setting = self.dir / "local/paths.json"
            setting.write_text('{"other": 1}', encoding="utf-8")
            task.keep_in(str(self.dir / "local"))
            self.assertEqual(json.loads(setting.read_text(encoding="utf-8")), {"other": 1, "data_dir": str(self.dir / "local")})
            for wrong in ("local", str(self.dir / "gone")):
                with self.assertRaises(task.Missing):
                    task.keep_in(wrong)

    def test_the_same_result_can_be_finished_again_and_another_needs_its_own_start(self):
        said = self.start()
        for part in ("finish build", "gaps.py tool", "--gaps none", "--saved"):
            self.assertIn(part, said, "what finishing asks for has to be known from the start")
        self.passed()
        first = task.receipt.read(task.receipt.beside(self.file))["job"]["id"]
        self.assertEqual(self.finish("--gaps", "none")[0], 0)  # after a fix, or after the copy was updated
        self.assertEqual(task.receipt.read(task.receipt.beside(self.file))["job"]["id"], first)
        other = self.file.with_name("another.xml")
        other.write_text("<PathOfBuilding2/>", encoding="utf-8")
        code, said = self.run_task("finish", "build", str(other), "--skip", "saved=t", "--skip", "last-read=t", "--gaps", "none", "--web", "none")
        self.assertEqual(code, 2)
        self.assertIn("task.py start build", said)

    def test_every_way_a_job_ends_is_kept_with_its_time(self):
        pids = mock.patch.object(task.os, "getpid", side_effect=itertools.count(1).__next__)   # an id holds the second and the process
        pids.start()
        self.addCleanup(pids.stop)
        self.start(job="the failed one")
        self.assertEqual(self.finish()[0], 1)
        self.assertIsNotNone(task.current(), "it can still be finished")
        self.assertIn("never finished", self.start(job="the replaced one"))
        self.start(job="the dropped one")
        self.assertIn("Not stopped yet", self.run_task("stop", "the idea was dropped", "--told", "nothing")[1])
        self.assertEqual(self.run_task("stop", "the idea was dropped", "--told", "nothing")[0], 0)
        self.assertIsNone(task.current())
        self.assertEqual(self.run_task("stop", "again")[0], 2)
        out = self.start(job="the dropped one, second go")
        self.assertIn("stopped, the idea was dropped", out)
        self.assertNotIn("never finished", out)
        running = task.current()["id"]
        # one that nobody ended: its time runs to the last thing in its log
        old = {"id": "20990101-000000-0001", "kind": "build", "job": "the forgotten one", "started": "2026-01-01T10:00:00+00:00", "own_methods": [], "finished": None, "receipt": None}
        task.save_job(old)
        began = 1767261600
        rows = [{"kind": "run", "at": began + 60, "s": 120, "tool": "gear_search.py", "args": "", "exit": 0},
                {"kind": "pob", "id": "1", "at": began + 240, "s": 60, "script": "mine.py", "toolkit": False, "evals": 9, "first": [], "best": [], "base": {}}]
        (self.dir / "logs").mkdir(exist_ok=True)
        (self.dir / "logs" / f"{old['id']}.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
        code, said = self.run_task("times", "--kind", "build")
        self.assertEqual(code, 0)
        for part in ("4 build jobs", "1 may still be going on", "check failed: 1,", "stopped: 1,", "replaced: 1,", "left: 1, 0.1 h, 0.1 h in commands",
                     "own PoB scripts: 1 min", "gear_search.py: 2 min", "5 min (3 in commands), left: the forgotten one"):
            self.assertIn(part, said)
        kept = json.loads(task.job_file(old["id"]).read_text(encoding="utf-8"))
        self.assertEqual((kept["ended"], kept["time"]["minutes"]), ("2026-01-01T10:05:00+00:00", 5))
        self.assertNotIn("ended", json.loads(task.job_file(running).read_text(encoding="utf-8")))

    def test_a_job_of_another_kind_doesnt_count_as_started(self):
        self.start("craft")
        self.assertEqual(self.run_task("finish", "build", str(self.file), "--skip", "saved=t", "--skip", "last-read=t", "--gaps", "none")[0], 2)

    def test_a_start_says_when_the_game_tables_are_older_than_the_pins(self):
        for old in (["uniques"], []):
            with mock.patch.object(task.datasets, "old_tables", lambda: old):
                self.assertEqual("this copy's game tables are from before" in self.start(), bool(old))

    def test_a_copy_without_game_tables_says_so_in_one_line(self):
        with mock.patch.object(setup_toolkit, "ROOT", self.dir), mock.patch.object(setup_toolkit, "ensure_tables", lambda: setup_toolkit.missing_tables(self.dir)):
            code, out = self.run_task("start", "build", "made up witch")
        self.assertEqual(code, 2)
        self.assertIn("no game tables yet", out)
        self.assertIn("python tools/setup_toolkit.py, then start again", out)
        said = io.StringIO()
        with mock.patch.object(setup_toolkit, "missing_tables", lambda: "This copy has no game tables yet"), contextlib.redirect_stdout(said):
            self.assertEqual(check.main(), 1)
        self.assertEqual(said.getvalue().strip(), "This copy has no game tables yet")

    def test_earlier_results_come_newest_first_and_the_rest_is_not_read(self):
        """The shared folder answers slowly: reading every job and receipt made a first start take two minutes."""
        own = self.dir / "own"
        (own / "jobs").mkdir(parents=True)
        for n in range(200):
            (own / "jobs" / f"20260101-{n:06d}-0001.json").write_text(json.dumps({"job": f"big sunder {n}", "started": "2026-01-01"}), encoding="utf-8")
        read, texts = [], task.paths.texts
        with mock.patch.object(task.paths, "private", lambda *parts: own.joinpath(*parts)), \
                mock.patch.object(task.paths, "texts", lambda files: read.extend(files) or texts(files)):
            self.assertEqual(task.earlier("a big sunder build"), [f"2026-01-01 big sunder {n}: not finished" for n in range(199, 194, -1)])
            self.assertLess(len(read), 100)
            read.clear()
            self.assertEqual(task.earlier("nothing like it"), [])
            self.assertEqual(len(read), 200)   # without a match every one is looked at

    def test_updates_unless_git_refuses(self):
        self.version |= {"behind": 2, "rules": ["CLAUDE.md"]}
        for answer in ("", None):  # None: main changed a file edited here, or this copy has commits of its own
            ran = []
            with mock.patch.object(task.toolkit, "git", lambda *a: ran.append(a) or answer):
                said = task.update()
            self.assertIn("--ff-only", ran[0])
            self.assertEqual(said.startswith("Updated"), answer == "")
            self.assertIn("read", said.lower())

    def test_a_combination_says_what_was_combined_and_why_it_failed(self):
        from harness import registry
        row = {"id": "C-1", "result": "broken", "claim": "Two rings stack.", "why": "They share a limit."}
        with mock.patch.object(registry, "run", lambda *a, **k: {"status": "ok", "data": {"matches": [row]}}):
            self.assertEqual(task.past_verdicts("two rings"), ["C-1 broken: Two rings stack. They share a limit."])

    def test_reasons_under_another_name_are_named(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "Mud - dev.xml"
            for name in ("Mud - dev.xml", "Mud - dev.xml.reasons.json", "Mud - dev.reasons.json", "Other - dev.xml", "Other - dev.xml.reasons.json"):
                (Path(d) / name).write_text("{}", encoding="utf-8")
            self.assertEqual(receipt.unread_reasons(file), ["Mud - dev.reasons.json"])

    def test_claude_md_stays_short(self):
        self.assertLess(len((task.ROOT / "CLAUDE.md").read_text(encoding="utf-8")), 7000)


class Valid(Case):
    def test_only_for_the_file_it_was_made_from(self):
        self.assertIn("no receipt", receipt.problem(self.file))
        self.passed()
        self.assertEqual(receipt.problem(self.file), "")
        self.file.write_bytes(self.file.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))   # git on Windows
        self.assertEqual(receipt.problem(self.file), "")
        self.file.write_text("<PathOfBuilding2>changed</PathOfBuilding2>", encoding="utf-8")
        self.assertIn("changed after", receipt.problem(self.file))

    def test_an_edited_receipt_or_another_pob_is_refused(self):
        self.passed()
        path = receipt.beside(self.file)
        body = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**body, "loadouts": [{"dps": 9e9}]}), encoding="utf-8")
        self.assertIn("edited", receipt.problem(self.file))
        path.write_text("[]", encoding="utf-8")
        self.assertIn("can't be used", receipt.problem(self.file))
        receipt.save(path, {**body, "pob": "000000000000"})
        self.assertIn("another PoB version", receipt.problem(self.file))

    def test_running_again_finds_a_wrong_number_and_a_new_failure(self):
        self.passed()
        self.assertIn("SAME", self.run_task("verify", str(self.file))[1])
        self.found["loadouts"][0]["dps"] = 1000.5     # within the tolerance
        self.assertEqual(self.run_task("verify", str(self.file))[0], 0)
        self.found["loadouts"][0]["dps"] = 900.0
        self.found["findings"] = CHECKED["findings"]
        code, out = self.run_task("verify", str(self.file))
        self.assertEqual(code, 1)
        self.assertIn("receipt 1000.0, now 900.0", out)
        self.assertIn("new failure: mana runs out", out)


class Delivery(Case):
    """What gives a build to someone asks for the receipt first."""

    def shown(self, *more: str, **entry) -> str:
        """The build's catch as the page would get it."""
        saved = {"id": "x", "name": "x", "files": [{"path": self.file.name}], **entry}
        seen = []
        page = mock.Mock(items=[], gems={}, images={}, art=None)
        with mock.patch.object(sys, "argv", ["build_view.py", "--build", "x", "-o", str(self.dir / "p.html"), *more]), \
                mock.patch("builds.find", lambda _: saved), mock.patch.object(build_view.paths, "data_dir", lambda: self.dir), \
                mock.patch.object(build_view.obtainable, "warn"), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()), \
                mock.patch.object(build_view, "build_page", lambda g, *_: seen.extend(g) or ("", page)):
            build_view.main()
        return seen[0].get("catch", "")

    def test_a_saved_build_on_a_page(self):
        with self.assertRaisesRegex(SystemExit, "needs a receipt"):
            self.shown()
        self.assertEqual(self.shown(unchecked="an old idea", catch="Slow."), "Not checked: an old idea. Slow.")
        self.assertEqual(self.shown("--unchecked", "a sketch"), "Not checked: a sketch.")
        self.passed()
        self.assertEqual(self.shown(unchecked="an old idea", catch="Slow."), "Slow.")

    def test_shopping_list(self):
        with mock.patch.object(sys, "argv", ["shopping_list.py", str(self.file), "--out", str(self.dir / "l.md")]), \
                self.assertRaisesRegex(SystemExit, "needs a receipt"):
            shopping_list.main()

    def test_check_py_wants_one_for_a_build_in_a_change(self):
        def git(*args):
            return "made up.xml\nnotes.xml\ntools/tests/t.xml\ngone.xml" if args[0] == "diff" else ""

        (self.dir / "notes.xml").write_text("<other/>", encoding="utf-8")
        for wanted in (1, 0):
            with mock.patch("toolkit.git", git), mock.patch.object(check, "ROOT", self.dir), mock.patch.object(check, "problems", []) as problems:
                check.check_receipts()
                self.assertEqual(len(problems), wanted, problems)
            self.passed()


class Prices(unittest.TestCase):
    def test_old_currency_prices_are_read_again_when_a_price_job_starts(self):
        """The mirror stood at a price of 39 hours before, a fifth too low, and every price in mirrors with it."""
        import datetime
        import subprocess
        from types import SimpleNamespace
        import prices
        now = datetime.datetime.now(datetime.timezone.utc)
        for hours, ends, says in ((3, 0, ""), (39, 0, "Read the currency"), (39, 1, "WARNING")):
            book = SimpleNamespace(rows={"currency/mirror of kalandra": {"time": now - datetime.timedelta(hours=hours)}})
            with mock.patch.object(prices, "Book", lambda: book), mock.patch.object(task.subprocess, "run", return_value=subprocess.CompletedProcess([], ends)):  # noqa: B023
                self.assertTrue((said := task.fresh_prices()).startswith(says) and bool(said) == bool(says), said)


if __name__ == "__main__":
    unittest.main()
