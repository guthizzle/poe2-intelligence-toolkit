#!/usr/bin/env python3
"""The owner's rules (owner_rules.py), the wording checks (message_check.py) and the last reader (last_read.py), with made-up rules and builds in an empty private folder.

    python tools/tests/test_last_read.py

Stdlib only, no network, no PoB.
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_check  # noqa: E402
import builds  # noqa: E402
import last_read as lr  # noqa: E402
import message_check as mc  # noqa: E402
import owner_rules as rules  # noqa: E402
import receipt  # noqa: E402
import records  # noqa: E402

READER = "It is one mudball."


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.addCleanup(records.forget)
        self.dir = Path(d.name)
        p = mock.patch.dict(os.environ, {"POE2_DATA_DIR": d.name})
        p.start()
        self.addCleanup(p.stop)
        for n in ("mudball-witch", "teapot-thrower"):
            builds.save_entry({"id": n, "name": n.replace("-", " ").title()})

    def call(self, tool, *args) -> str:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", *map(str, args)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            tool.main()
        return out.getvalue()

    def rule(self, name, *more, at="2099-01-02", jobs="build", text=None):
        return self.call(rules, "add", name, text or f"The rule {name}", "--said", f"words of {name}", "--at", at, "--source", "a chat", "--jobs", jobs, *more)


class Rules(Case):
    def test_a_rule_for_one_build_holds_for_no_other_and_takes_the_place_of_the_general_one(self):
        self.rule("calm")
        self.rule("calm-witch", "--build", "mudball-witch", "--instead-of", "calm")
        ids = lambda job: [r["id"] for r in rules.applying("build", rules.named(job))]  # noqa: E731
        self.assertEqual(ids("a teapot thrower for maps"), ["calm"])
        self.assertEqual(ids("level 60 of the mudball witch"), ["calm-witch"])
        self.assertEqual(ids("a witch"), ["calm"])
        self.assertEqual(rules.applying("craft"), [])

    def test_a_maker_sees_only_what_no_tool_checks(self):
        self.rule("seen")
        self.rule("checked", "--how", "tool", "--check", "resistance")
        out = rules.at_start("build", "anything")
        self.assertEqual(len(out), 2)
        self.assertIn("seen: The rule seen", out[0])
        self.assertIn("1 more are checked by tools", out[1])
        self.assertEqual(rules.at_start("price", "anything"), [])

    def test_the_newest_words_count_and_a_dropped_rule_is_gone(self):
        self.rule("calm", at="2099-01-02")
        with self.assertRaises(SystemExit):
            self.rule("calm", at="2099-01-01")
        self.rule("calm", at="2099-01-03", text="The newer rule")
        self.assertEqual([r["rule"] for r in rules.applying("build")], ["The newer rule"])
        self.call(rules, "drop", "calm", "--why", "said otherwise")
        self.assertEqual(rules.applying("build"), [])
        self.assertIn("said otherwise", self.call(rules, "list", "--all"))

    def test_a_rule_without_words_or_too_long_or_checked_by_nothing_is_refused(self):
        for args in (("Bad Id",), ("long", "--how", "tool")):
            with self.assertRaises(SystemExit):
                self.rule(*args)
        with self.assertRaises(SystemExit):
            self.rule("long", text="x" * (rules.SHORT + 1))

    def test_a_minimum_of_one_build_is_no_other_builds(self):
        self.call(builds, "bar", "effective life", "20000", "--said", "20k", "--goal", "40000")
        self.call(builds, "bar", "effective life", "30000", "--said", "30k", "--build", "mudball-witch")
        self.assertEqual((builds.least("effective life"), builds.least("effective life", build="mudball-witch"), builds.least("effective life", build="teapot-thrower")), (20000, 30000, 20000))
        self.assertEqual((builds.goal("effective life"), len(rules.bars({"teapot-thrower"})), len(rules.bars({"mudball-witch"}))), (40000, 1, 2))


class Wording(unittest.TestCase):
    def names(self, text, kind="build", shown=()):
        return [x[0] for x in mc.judge(text, kind, list(shown))]

    def test_each_fault_and_its_fair_neighbour(self):
        self.assertEqual(self.names("Refund the three passives first."), ["no-picture"])
        self.assertEqual(self.names("Refund the three passives first.", shown=["tree.png"]), [])
        self.assertEqual(self.names("Swap it in act 3."), ["act-names"])
        self.assertEqual(self.names("The exact links act as one.", "craft"), [])
        self.assertEqual(self.names("List it for 2.5 div.", "craft"), ["part-price"])
        self.assertEqual(self.names("It costs 2.5 div on average. List it for 3 div.", "craft"), [])
        self.assertEqual(self.names("It is a gamble.", "craft"), ["gamble"])
        self.assertEqual(self.names("It fails set-defence."), ["checker-words"])
        self.assertEqual(self.names("Good.\nReceipt abc (x): CONDITIONAL on 2 lines."), [])
        self.assertEqual(self.names("a" * (mc.LONG + 1)), ["long"])
        self.assertEqual(self.names("[here](https://example.com/" + "a" * mc.LONG + ")"), [], "an address isn't read")


class Reader(Case):
    def setUp(self):
        super().setUp()
        self.file, self.note = self.dir / "made up.xml", self.dir / "reply.txt"
        self.file.write_text("<PathOfBuilding2/>", encoding="utf-8")
        self.note.write_text(READER, encoding="utf-8")
        self.rule("calm")
        self.open = []
        for p in (mock.patch.object(build_check, "unsettled", lambda file: self.open), mock.patch.object(mc, "names", lambda: {"loud teapot": "Loud Teapot", "teapot": "Teapot", "mud and clay": "Mud and Clay"})):
            p.start()
            self.addCleanup(p.stop)
        for name, stands in (("build_text", lambda file, only: "what PoB shows"), ("pictures", lambda file, only, folder: [])):
            p = mock.patch.object(lr, name, stands)
            p.start()
            self.addCleanup(p.stop)

    def pack(self, *more, kind="build", subject=None):
        return self.call(lr, "pack", kind, subject or self.file, "--asked", "a calm mudball please", "--message", self.note, *more).split("LR-")[1].split(":")[0].join(["LR-", ""])

    def save(self, number, reader, verdict, *said):
        return self.call(lr, "save", number, "--reader", reader, "--verdict", verdict, *(x for s in said for x in ("--objection", s)))

    def standing(self):
        return lr.standing("build", self.file, None)

    def test_the_reader_gets_what_the_owner_sees_and_none_of_our_reasons(self):
        receipt.reasons_file(self.file).write_text('{"x": "a secret reason"}', encoding="utf-8")
        folder = self.dir / "last-reads" / self.pack()
        text = "".join(f.read_text(encoding="utf-8") for f in folder.iterdir())
        for part in (READER, "a calm mudball please", "words of calm", "what PoB shows"):
            self.assertIn(part, text)
        self.assertNotIn("secret", text)
        self.assertNotIn("words of calm", (folder / lr.FIRST).read_text(encoding="utf-8"))   # the rules come second, or they are all a reader looks at
        with self.assertRaises(SystemExit):
            self.pack("--show", receipt.reasons_file(self.file))

    def test_every_review_starts_with_the_big_things(self):
        said = self.call(lr, "pack", "build", self.file, "--asked", "a calm mudball please", "--message", self.note)
        self.assertIn(lr.brief("build"), said)
        self.assertLess(said.index("want to play it"), said.index("the parts:"))
        for kind, words in (("page", "EVERY case"), ("craft", "worth making"), ("library", "price or play")):
            self.assertIn(words, self.call(lr, "brief", kind))

    def test_what_comes_back_needs_its_cause_mended(self):
        self.save(self.pack(), "a", "fail", "tree, detours-must-pay: a long arm | the top | design | measure arms", "reply, odd: too long")
        second = self.pack("--cause", "tree=the arm was cut", "--cause", "reply=half as long")       # once is a fault, not yet a pattern
        self.assertIn("CAME BACK: tree (also in LR-", self.save(second, "b", "fail", "tree, odd: another long arm", "gear, odd: a made-up ring"))
        self.assertIn('--cause tree=', self.fails("pack", "build", self.file, "--asked", "x", "--message", self.note))
        third = self.pack("--cause", "tree=every arm is now measured against the nearest other one", "--cause", "gear=every ring was looked up")
        self.assertNotIn("CAME BACK", self.save(third, "c", "fail", "price, request: no total"))
        self.assertIn("every arm is now measured", self.call(lr, "show", third))
        self.assertTrue(self.pack("--cause", "price=each has its total"))       # the newest read named something new

    def test_nobody_reads_a_build_before_the_standing_rules_are_met(self):
        self.open = [{"id": f"points:ascendancy@{n}", "level": "warn", "loadout": n, "what": "spends 2 of 8"} for n in ("one", "two", "three")]
        said = self.fails("pack", "build", self.file, "--asked", "x", "--message", self.note)
        self.assertIn("points, 3 times:\n    one: spends 2 of 8\n    two: spends 2 of 8\n    and three", said)
        self.assertIn("rebuild once", said)
        self.assertTrue(self.pack(kind="craft", subject="a stick"))
        self.assertTrue(self.call(lr, "pack", "interim", "level as the teapot class", "--show", self.file, "--asked", "which class?", "--message", self.note))

    def test_what_was_asked_by_name_gets_an_answer(self):
        args = ("pack", "build", self.file, "--asked", "does a Loud teapots idea work, and mud & clay?", "--message", self.note)
        said = self.fails(*args)
        self.assertIn("names Loud Teapot,", said, "the shorter name inside it isn't asked for by itself")
        self.assertIn("LR-", self.call(lr, *args, "--fine", "unanswered=a joke"))
        self.file.write_text("<PathOfBuilding2><Notes>The loud teapot is left out: it costs 20% damage.</Notes></PathOfBuilding2>", encoding="utf-8")
        self.assertIn("LR-", self.call(lr, *args))

    def test_the_reader_gets_the_in_game_file_too(self):
        beside = self.dir / "made up.build"
        beside.write_text("{}", encoding="utf-8")
        self.assertIn("they also get made up.build", self.fails("pack", "build", self.file, "--asked", "x", "--message", self.note))
        self.assertTrue(self.pack("--show", beside))

    def test_every_fault_is_mended_as_a_kind_before_the_next_reader(self):
        number = self.pack()
        self.assertIn("ONE rebuild", self.save(number, "a", "fail", "tree, odd: a long arm", "gear, odd: a made-up ring"))
        self.assertIn('--cause gear="', self.fails("pack", "build", self.file, "--asked", "x", "--message", self.note))
        self.call(lr, "answer", number, 2, "--why", "the ring is a real one, and it is listed")
        self.assertNotIn("--cause gear=", self.fails("pack", "build", self.file, "--asked", "x", "--message", self.note))
        self.assertTrue(self.pack("--cause", "tree=every arm of every stage was cut"))

    def test_slips_alone_are_a_pass(self):
        number = self.pack()
        self.assertIn("No new reader", self.call(lr, "save", number, "--reader", "a", "--verdict", "pass", "--slips", "a comma is missing"))
        self.assertIsNotNone(self.standing()[0])
        self.assertIn("a comma is missing", self.call(lr, "show", number))

    def test_only_a_pass_on_these_very_bytes_counts(self):
        self.assertIn("nobody read it", self.standing()[1])
        number = self.pack()
        self.assertIn("still being read", self.standing()[1])
        self.save(number, "a", "pass")
        self.assertEqual(self.standing()[0]["id"], number)
        self.file.write_text("<PathOfBuilding2>changed</PathOfBuilding2>", encoding="utf-8")
        self.assertIsNone(self.standing()[0])

    def test_an_objection_stops_it_until_it_is_fixed_or_kept_in_the_open(self):
        number = self.pack()
        with self.assertRaises(SystemExit):
            self.save(number, "a", "fail")
        self.save(number, "a", "fail", "calm: it shouts", "a line without a rule")
        self.assertIn("calm: it shouts; request: a line without a rule", self.standing()[1])
        self.call(lr, "answer", number, 1, "--why", "the owner asked for a loud one")
        self.assertIn("a line without a rule", self.standing()[1])
        self.call(lr, "answer", number, 2, "--why", "there is no rule for this one")
        self.assertEqual(len(self.standing()[0]["kept"]), 2)

    def test_a_second_reader_is_a_fresh_one(self):
        self.save(self.pack(), "a", "fail", "calm: it shouts")
        again = self.pack()
        with self.assertRaises(SystemExit):
            self.save(again, "a", "pass")
        self.save(again, "b", "pass")
        self.assertEqual(self.standing()[0]["reader"], "b")

    def test_a_reply_that_breaks_a_wording_rule_is_not_packed(self):
        self.note.write_text("Refund two passives.", encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.pack()
        self.assertTrue(self.pack("--fine", "no-picture=the picture went out yesterday").startswith("LR-"))

    def test_an_answer_on_the_way_shows_the_reader_every_tree_and_asks_about_it(self):
        with mock.patch.object(lr, "pictures", lambda f, only, folder: [f"{f.stem}, tree of End.png"]):
            said = self.call(lr, "pack", "interim", "level as the teapot class", "--show", self.file, "--asked", "which class?", "--message", self.note)
        self.assertIn("made up, tree of End.png", (self.dir / "last-reads" / ("LR-" + said.split("LR-")[1].split(":")[0]) / lr.FIRST).read_text(encoding="utf-8"))
        for words in ("does this tree make sense for this class", "which passives do nothing here", "answer on the way"):
            self.assertIn(words, said)
        self.assertIn("nobody read it", lr.standing("build", self.file, None)[1], "it is no read of the finished build")
        self.assertIn("still being read", lr.interim([self.file])[1][0])
        number = "LR-" + said.split("LR-")[1].split(":")[0]
        self.save(number, "Ann", "fail", "odd: one tree was copied from the other")
        self.assertIn("copied", lr.interim([self.file])[1][0])
        self.assertIn("rests on a build file", self.fails("pack", "interim", "buy a hat", "--asked", "?", "--message", self.note))

    def fails(self, *args) -> str:
        with self.assertRaises(SystemExit) as e:
            self.call(lr, *args)
        return str(e.exception)

    def test_a_craft_is_read_for_its_own_job(self):
        with mock.patch("jobs.current", lambda: {"id": "job-1"}):
            self.save(self.pack(kind="craft", subject="a stick"), "a", "pass")
        self.assertIsNotNone(lr.standing("craft", None, "job-1")[0])
        self.assertIsNone(lr.standing("craft", None, "job-2")[0])

    def test_passives_are_shown_by_the_weapon_set_they_need(self):
        node = lambda name, n: {"name": name, "stats": ["10% increased Mud"], "weapon_set": n}  # noqa: E731
        view = {"context": {"level": 80, "class": "Witch"}, "nodes": [node("Mud", 0), node("Clay", 2), node("Clay", 2)], "items": [{"slot": "Belt", "lines": ["^x8888FF+10 to Mud", ""]}],
                "groups": [{"enabled": True, "gems": [{"name": "Mudball", "level": 3, "enabled": True}]}]}
        text = lr.loadout_text("Maps", view, {"groups": [{"set1": False, "set2": True}]}, {1: {"ehp": 5000}, 2: {"ehp": 6000}})
        for part in ("With weapon set 1 in hand: effective life 5,000", "### Only with weapon set 2 in hand (2)\n- 2 x Clay", "Mudball 3 [weapon set 2]", "- Belt: +10 to Mud"):
            self.assertIn(part, text)


class Pictures(Case):
    def test_every_tree_gets_a_picture_and_many_stages_share_one(self):
        file = self.dir / "trees.xml"
        specs = lambda n: "".join(f'<Spec title="Levels 1-20 (lvl {k})" nodes="4"/>' for k in range(n))  # noqa: E731
        import tree_picture
        saved = lambda out, *_: [Path(f"{out}.png")]  # noqa: E731
        with mock.patch.object(tree_picture, "save", saved), mock.patch.object(tree_picture, "staged", lambda s: ({1: "red"}, [])):
            for n, want in ((2, 2), (6, 2)):
                file.write_text(f'<PathOfBuilding2><Build className="Druid" ascendClassName="Shaman"/><Tree>{specs(n)}</Tree></PathOfBuilding2>', encoding="utf-8")
                self.assertEqual(len(lr.pictures(file, [], self.dir)), want)


class Line(unittest.TestCase):
    BODY = {"id": "x", "kind": "build", "subject": "s", "made": "now", "skipped": {}, "toolkit": {"behind": 0, "checked": True, "commit": "c"}, "loadouts": [{"loadout": "Maps"}, {"loadout": "Best"}], "runs": []}

    def test_a_missed_minimum_is_on_the_line_whatever_the_reason(self):
        low = lambda where: {"id": "owner-bar@x", "loadout": where, "level": "warn", "what": "under what the owner asked of a finished build: damage 1,500,000 of 10,000,000 (asked for on half a mirror). Say so with the result", "reason": "honest"}  # noqa: E731
        slow = {"id": "boss-time@x", "loadout": "Best", "level": "fail", "what": "takes 60 s", "reason": "honest"}
        self.assertIn("UNDER THE MINIMUM: damage 1,500,000 of 10,000,000 (asked for on half a mirror); boss kill time", receipt.line({**self.BODY, "findings": [low("Best"), slow]}))
        self.assertNotIn("UNDER", receipt.line({**self.BODY, "findings": [low("Maps")]}))

    def test_the_last_read_is_on_the_line(self):
        said = lambda **more: receipt.line({**self.BODY, "findings": [], **more})  # noqa: E731
        self.assertIn("last reader passed it (LR-1)", said(read={"id": "LR-1", "kept": []}))
        self.assertIn("last reader OBJECTED, kept because loud", said(read={"id": "LR-1", "kept": [{"objection": "o", "why": "loud"}]}))
        self.assertIn("NOT READ as the owner would see it (a test build)", said(skipped={"last-read": "a test build"}))


if __name__ == "__main__":
    unittest.main()
