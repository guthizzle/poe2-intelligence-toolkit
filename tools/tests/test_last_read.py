#!/usr/bin/env python3
"""The owner's rules (owner_rules.py), the wording checks (message_check.py) and the last reader (last_read.py), with made-up rules and builds in an empty private folder.

    python tools/tests/test_last_read.py

Stdlib only, no network, no PoB.
"""
from __future__ import annotations

import contextlib
import io
import secrets
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_check  # noqa: E402
import builds  # noqa: E402
import idea_score  # noqa: E402
import last_read as lr  # noqa: E402
import message_check as mc  # noqa: E402
import owner_rules as rules  # noqa: E402
import receipt  # noqa: E402
import records  # noqa: E402
import review_causes  # noqa: E402
import text_numbers  # noqa: E402

READER = "It is one mudball."
WALKS = "".join(f"\n\n{q} [gem/mudball]" for q in ("What makes it OP? In a pack: it rolls. On the way: it rolls. On a boss: it rolls.", "What skill?", "What interaction, if any? It rolls.", "What resource?", "How does it do damage?", "How does it clear?", "How does it move fast?",
                 "How does it survive?", "What does it need? 900 div.")) + "\n\nWhat do you press?\nTen seconds of a boss: 0 s throw, 1 s it lands, 2 s it hits back.\n\nTen seconds of a pack: 0 s throw, 1 s three are down, 4 s all of them.\n"
SET = " If you can't find the hat, wear mud. It lives through a hit of 5,000, its mana lasts, and nothing freezes it. The file has it all."


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.addCleanup(records.forget)
        self.dir = Path(d.name)
        p = mock.patch.dict(os.environ, {"POE2_DATA_DIR": d.name})
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch.object(text_numbers, "check", return_value=[])   # it asks Path of Building, and these builds are made up
        q.start()
        self.addCleanup(q.stop)
        for n in ("mudball-witch", "teapot-thrower"):
            builds.save_entry({"id": n, "name": n.replace("-", " ").title()})

    def call(self, tool, *args) -> str:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", *map(str, args)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            tool.main()
        return out.getvalue()

    def rule(self, name, *more, at="2099-01-02", jobs="build", text=None):
        return self.call(rules, "add", name, text or f"The rule {name}", "--said", f"words of {name}", "--at", at, "--source", "a chat", "--jobs", jobs, *more)


class Beside(unittest.TestCase):
    """What a build's reply keeps from its own notes, lists and gear."""
    NOTES = "After a throw you live through a hit of 900.\nWe have seen no copy of the hat.\nGive back 30 passives."

    def names(self, *args, **more):
        return [n for n, _ in mc.beside(*args, **more)]

    def test_each_silence_is_named_and_each_answer_takes_it_away(self):
        self.assertEqual(self.names("It hits hard. Speed is 8, under your 10.", self.NOTES, ["tree, all stages.png"]), ["after-use", "not-for-sale", "new-tree", "new-tree", "bar-price"])
        told = "A hit of 2,000 when full, 900 right after a throw. I've seen no copy of the hat. 30 passives change. Under your 10."
        self.assertEqual(self.names(told, self.NOTES + "\n10 metres a second would take two more boots.", ["tree, the new one.png"]), [])

    def test_a_row_that_gains_both_is_built_in_or_spoken_of(self):
        table = "| Idea | Mana | Damage | Effective life |\n|---|---|---|---|\n| Muddy Robe | 5 | +3.5% | +3% |\n| Old Hat (in) | 1 | +9% | +9% |\n| Wet Sock | 1 | +9% | -9% |\n| Dry Sock | 1 | +1% | +9% |"
        self.assertEqual(self.names("Nothing.", "", beside_it=table), ["left-in-table"])
        self.assertEqual(self.names("A Muddy Robe gains more, and none is sold.", "", beside_it=table), [])

    def test_what_was_taken_off_between_two_loadouts_of_one_level(self):
        import xml.etree.ElementTree as ET
        item = "<Item id='{}'>Rarity: UNIQUE\n{}\nHat</Item>"
        root = ET.fromstring("<P><Items>" + item.format(1, "Mud Charm") + item.format(2, "Early Hat") + "<ItemSet title='A (lvl 60)'><Slot itemId='2'/></ItemSet><ItemSet title='B (lvl 95)'><Slot itemId='1'/></ItemSet><ItemSet title='C (lvl 95)'/></Items></P>")
        self.assertEqual(mc.taken_off(root), ["Mud Charm"])
        self.assertEqual(self.names("New.", "", gone=["Mud Charm"]), ["taken-off"])
        self.assertEqual(self.names("The Mud Charm made room.", "", gone=["Mud Charm"]), [])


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


    def test_a_number_that_the_file_does_not_have_is_named(self):
        rows = [{"effective_life": 23670, "travel_speed": 9.7, "dps": 1573305}]
        said = mc.unlike("PoB shows 1.57M Full DPS. 23,670 effective life, 12 m/s rolling between packs, 9.7 m/s by rolling.", rows)
        self.assertEqual(said, [("12 m/s rolling", "9.7 m/s of travel")])
        self.assertEqual(mc.unlike("Effective life 31k.", rows)[0][0], "Effective life 31k")
        rows[0]["mana_in"] = 31.2
        self.assertEqual(len(mc.unlike("Mana holds: 51 a second out, 142 in.", rows)), 1)
        self.assertEqual(mc.unlike("Mana holds: 51 a second out, 142 in: 31 by itself and 111 from the flask.", rows), [])
        self.assertFalse(mc.pace("9.7 m/s rolling between packs."))
        self.assertTrue(mc.pace("9.7 m/s rolling, 7.2 m/s counting the packs on the way."))
        self.assertTrue(mc.pace("One button."))
        self.assertEqual(mc.unlike("You fly at 5 m/s while you breathe.", rows), [], "the speed while using isn't travel")


class Reader(Case):
    def setUp(self):
        super().setUp()
        here = mock.patch("idea_score.pages_here", return_value={"gem/mudball": "Mudball"})
        here.start()
        self.addCleanup(here.stop)
        self.scores = self.dir / "scores.txt"
        self.scores.write_text("\n".join(f"{q} | 2 | game text | its own line says so" for q in idea_score.MEANS), encoding="utf-8")
        self.file, self.note = self.dir / "made up.xml", self.dir / "reply.txt"
        self.file.write_text("<PathOfBuilding2/>", encoding="utf-8")
        self.note.write_text(READER + SET + WALKS, encoding="utf-8")
        self.rule("calm")
        self.open, self.best = [], []
        for p in (mock.patch.object(build_check, "unsettled", lambda file, draft=False: self.open), mock.patch.object(lr, "unlike", lambda text, file: []), mock.patch.object(lr, "of_build", lambda text, file: self.best), mock.patch.object(mc, "names", lambda: {"loud teapot": "Loud Teapot", "teapot": "Teapot", "mud and clay": "Mud and Clay"})):
            p.start()
            self.addCleanup(p.stop)
        for name, stands in (("build_text", lambda file, only: "what PoB shows"), ("pictures", lambda file, only, folder: [])):
            p = mock.patch.object(lr, name, stands)
            p.start()
            self.addCleanup(p.stop)

    def pack(self, *more, kind="build", subject=None):
        return self.call(lr, "pack", kind, subject or self.file, "--asked", "a calm mudball please", "--message", self.note, *more).split("LR-")[1].split(":")[0].join(["LR-", ""])

    def save(self, number, reader, verdict, *said, worth="yes"):
        """An objection without a sort is a plain bug under a name of its own."""
        said = [s if "|" in s else f"{s} | bug | new: made-up-{secrets.token_hex(3)}" for s in said]
        return self.call(lr, "save", number, "--reader", reader, "--worth", worth, "--missing", "looked for the hat, socks and spoon: no spoon", "--verdict", verdict, *(x for s in said for x in ("--objection", s)),
                         *(("--scores", self.scores) if lr.one(number)["kind"] == "concept" else ()))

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

    def test_a_draft_meets_the_standing_rules_before_a_reader_judges_its_idea(self):
        """Two readers named poor tree arms, no life back on a boss and an aura too short, all of which a check could say before."""
        self.open = [{"id": "short-aura:reach", "loadout": "L", "what": "the aura reaches 4.0 m"}]
        ask = ("pack", "concept", "a mudball", "--asked", "x", "--message", self.note, "--show", self.file)
        self.assertIn("the aura reaches 4.0 m", self.fails(*ask))
        self.open = []
        self.assertIn("LR-", self.call(lr, *ask))

    def test_every_review_starts_with_the_big_things(self):
        said = self.call(lr, "pack", "build", self.file, "--asked", "a calm mudball please", "--message", self.note)
        self.assertIn(lr.brief("build"), said)
        self.assertLess(said.index("want to play it"), said.index("the parts:"))
        for kind, words in (("page", "EVERY case"), ("craft", "worth making"), ("library", "price or play")):
            self.assertIn(words, self.call(lr, "brief", kind))

    def test_a_cause_at_the_source_holds_up_this_build_and_one_that_comes_back_every_build(self):
        again = ("pack", "build", self.file, "--asked", "x", "--message", self.note)
        said = self.save(self.pack(), "a", "fail", "tree, detours-must-pay: a long arm | the top | measure arms | source | new: arms-unmeasured", "reply, odd: too long | bug | new: too-long")
        self.assertIn("AT THE SOURCE, arms-unmeasured", said)
        self.assertIn("a bug, too-long", said)
        refused = self.fails(*again)
        self.assertIn("arms-unmeasured [at the source", refused)
        self.assertNotIn("too-long", refused)
        other = self.dir / "another.xml"
        other.write_text("<PathOfBuilding2/>", encoding="utf-8")
        elsewhere = self.pack(subject=other)              # one fault of one build is no reason to stop another
        self.assertIn("- arms-unmeasured: tree, detours-must-pay: a long arm", (self.dir / "last-reads" / elsewhere / lr.THIRD).read_text(encoding="utf-8"))
        self.assertIn("CAME BACK, too-long", self.save(elsewhere, "b", "fail", "reply, odd: too long again | bug | same: too-long"))
        self.assertIn("too-long [CAME BACK, 2 reviews]", self.fails(*again))
        self.assertTrue(self.pack(kind="craft", subject="a stick"))

    def test_what_is_not_worth_making_is_one_finding(self):
        number = self.pack()
        with self.assertRaises(SystemExit):
            self.save(number, "a", "fail", "idea, odd: nobody wants mud", "gear, odd: a wrong ring", worth="no")
        self.assertIn("NOT WORTH MAKING", self.save(number, "a", "fail", "idea, odd: nobody wants mud | source | new: unwanted", worth="no"))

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

    def test_an_idea_is_judged_before_its_stages_are_made(self):
        import make_build as mb
        plan, out = {"loadouts": [{}, {}, {}]}, self.dir / "Mudball - dev.xml"
        job = mock.patch("jobs.current", lambda *a: {"id": "j1", "kind": "build"})
        with job:
            self.assertIn("nobody but its maker", mb.unjudged(plan, out))
            self.assertEqual(mb.unjudged({"loadouts": [{}]}, out), "", "a draft is what it is judged from")
            number = re.search(r"LR-\d+", said := self.call(lr, "pack", "concept", "Mudball", "--show", self.file, "--asked", "x", "--message", self.note))[0]
            self.assertIn("second by second", said)
            self.assertIn("WHAT IS MISSING", said)
            self.assertIn("still being read", mb.unjudged(plan, out))
            with self.assertRaises(SystemExit):
                self.call(lr, "save", number, "--reader", "a", "--worth", "yes", "--verdict", "pass", "--missing", "nothing")
            self.save(number, "a", "fail", "idea, odd: it rolls away | everywhere | glue | source | new: rolls-away")
            self.assertIn("it rolls away", mb.unjudged(plan, out))
            number = re.search(r"LR-\d+", self.mended())[0]
            self.save(number, "b", "pass")
            self.assertEqual(mb.unjudged(plan, out), "")
        self.assertEqual(mb.unjudged(plan, self.dir / "Other.xml"), "", "no build job, such as a test")

    def test_a_skill_you_hold_down_says_what_a_dodge_costs(self):
        file = self.dir / "Mudjet.xml"
        file.write_text('<PathOfBuilding2><Skill enabled="true" includeInFullDPS="true"><Gem nameSpec="Flame Breath"/></Skill></PathOfBuilding2>', encoding="utf-8")
        words = lambda said, f=file: [n for n, _ in lr.in_words("concept", "x", said, [f], "")]
        self.assertIn("dodges", words("14M on average with the button held."))
        self.assertNotIn("dodges", words("With a dodge every 8 seconds: 9.5M."))
        file.write_text(file.read_text(encoding="utf-8").replace("Flame Breath", "Spark"), encoding="utf-8")
        self.assertNotIn("dodges", words("14M on average."), "nothing to hold")

    def mended(self):
        rows = review_causes.causes("concept")["rolls-away"].seen
        records.save("review-causes", {**rows[-1], "id": "m1", "at": review_causes.now(), "event": "mended", "said": "glued", "proof": rows[-1]["review"]})
        return self.call(lr, "pack", "concept", "Mudball", "--show", self.file, "--asked", "x", "--message", self.note)

    def test_an_answer_now_waits_for_its_own_causes_only(self):
        for n in ("r1", "r2"):
            review_causes.saw("build", "another", n, [("bug", "came-again", "it came again")])
        self.assertIn("came-again", self.fails("pack", "build", self.file, "--asked", "x", "--message", self.note))
        self.assertIn("LR-", self.call(lr, "pack", "interim", "respec", "--show", self.file, "--asked", "x", "--message", self.note))

    def answer(self, asked: str, text: str) -> str:
        self.note.write_text(text + SET, encoding="utf-8")
        return self.call(lr, "pack", "interim", f"about {asked}", "--show", self.file, "--asked", asked, "--message", self.note)

    def test_a_fail_on_an_answer_holds_up_no_build_and_not_itself(self):
        """On 2027-01-01 a reader's fail on the draft of an answer stopped every build review, and then its own correction."""
        number = lambda said: re.search(r"LR-\d+", said)[0]  # noqa: E731
        said = self.save(number(self.answer("which hat", "Hat one.")), "r1", "fail", "gear, odd: no head for it | x | y | source | new: no-head")
        self.assertIn("may go to a fresh reader now", said)
        with self.assertRaises(SystemExit) as e:
            self.answer("which hat", "Hat one.")
        self.assertIn("failed with this very reply", str(e.exception))
        said = self.save(number(self.answer("which hat", "Hat two.")), "r2", "fail", "gear, odd: still no head | x | y | source | same: no-head")
        self.assertIn("CAME BACK, no-head", said)
        self.assertTrue(self.answer("which hat", "Hat three."))
        self.save(number(self.answer("which boots", "Boots.")), "r3", "fail", "gear, odd: no feet, no head | x | y | source | same: no-head")
        with self.assertRaises(SystemExit) as e:
            self.answer("which ring", "A ring.")
        self.assertIn("no-head", str(e.exception))
        self.assertTrue(self.answer("which boots", "Other boots."))
        self.note.write_text(READER + SET, encoding="utf-8")
        self.assertTrue(self.pack())

    def test_an_answer_says_what_else_was_tried_what_it_all_costs_and_what_if_not(self):
        asked = "We also need to find chain clear, something like the old herald"
        bad = "Add the Herald.\n\n| | Now | With it |\n|---|---|---|\n| A screen | 2.6 s | 2.5 s |\n\n**What it costs:** 30 Spirit. You lose the charm.\n\nThe times come from my own model, and nobody has tried this in game. Keep the Herald at gem level 11."
        self.assertEqual([x[0] for x in mc.answer(asked, bad, "", ["ash.xml", "b.xml"])], ["others-tried", "verdict", "files", "placed", "one-sum", "if-not"])
        good = ("No, nothing found clears a screen by itself. The Herald helps most: 2.6 s becomes 2.5 s, too little for 30 Spirit.\n\n| | A screen |\n|---|---|\n| Now | 2.6 s |\n| Herald | 2.5 s |\n\n"
                "Also ruled out: Explosive Impact (2.6 s), Kulemak's explosion (chaos, and nothing here scales it), Harbinger of Madness (melee only).\n\n**What it costs:** 30 Spirit. All in, with the charm gone: 2.5 s and 3% less speed.\n\n"
                "Nobody has tried this in game. If it doesn't chain, you are back at 2.6 s. The file ash.xml is the build with the Herald in it, to look at only.")
        self.assertEqual(mc.answer(asked, good, "", ["ash.xml"]), [])
        self.assertEqual(mc.answer("how do I level?", "Hold Rapid Shot."), [])
        self.assertIn("placed", dict(mc.answer("x", "Take Profane Commander.")))
        self.assertEqual(mc.answer("x", "Take Profane Commander, 4 points."), [])
        self.note.write_text(bad, encoding="utf-8")
        self.assertIn("others-tried", self.fails("pack", "interim", "add the Herald", "--show", self.file, "--asked", asked, "--message", self.note))

    def test_again_says_what_pack_would_refuse_an_earlier_read_for_today(self):
        number = re.search(r"LR-\d+", self.call(lr, "pack", "interim", "add a hat", "--show", self.file, "--asked", "x", "--message", self.note))[0]
        self.assertIn("would take it", self.call(lr, "again", number))
        with mock.patch.object(mc, "answer", lambda *a: [("if-not", "no hat, no head")]):
            self.assertIn("if-not: no hat", self.call(lr, "again", number))

    def test_an_idea_walks_through_ten_seconds_of_a_boss_and_of_a_pack(self):
        boss = "Ten seconds of a boss: 0 s swing, 1.2 s it lands, 2 s the boss hits for half the mana.\n"
        self.assertEqual(mc.played(boss + "Ten seconds of a pack:\n0 s swing\n0.6 s three die\n4 s the last one\n"), [])
        self.assertEqual(mc.played(boss), ["a pack"])
        self.assertEqual(mc.played("Ten seconds of a boss and ten seconds of a pack are fine."), ["a boss", "a pack"])

    def test_a_finished_build_says_what_every_reader_asked_for(self):
        args = ("pack", "build", self.file, "--asked", "x", "--message", self.note)
        self.best = [("played-out", "the fight averages 7M")]
        self.assertIn("averages 7M", self.fails(*args))
        self.best = []
        self.note.write_text("It is one mudball. Its mana lasts.", encoding="utf-8")
        said = self.fails(*args)
        self.assertIn("biggest hit", said)
        self.assertIn("ailments", said)
        self.assertNotIn("whether the mana", said)
        self.assertIn("LR-", self.call(lr, *args, "--fine", "left-out=only the boots changed"))
        pob = "| Stage | Damage in PoB |\n|---|---|\n| 80 | 4M |\n"
        self.assertTrue(mc.best_case(pob))
        self.assertTrue(mc.best_case("| | Full juice |\n|---|---|\n| Damage in PoB | 4M |\n"))
        self.assertFalse(mc.best_case(pob.replace("| Stage |", "| Stage | Damage to expect |")))
        self.assertTrue(mc.best_case("It does **4M** damage. Expect 2M."))
        self.assertFalse(mc.best_case("Expect 2M on a boss. PoB says 4M."))
        self.note.write_text(READER + SET + "\n\n" + pob, encoding="utf-8")
        self.assertIn("the one to expect", self.fails(*args))
        self.assertIn("played out averages 7.1M", mc.played_out("It does 10.4M.", 10.4e6, 7.1e6))
        for fair in ("It does 10.4M, and 7M in the whole fight.", "Expect 6M to 9M of its 10.4M.", "It is fast."):
            self.assertEqual(mc.played_out(fair, 10.4e6, 7.1e6), "", fair)
        self.assertEqual(mc.played_out("It does 10.4M.", 10.4e6, 9.9e6), "")

    def test_the_reader_gets_the_in_game_file_too(self):
        beside = self.dir / "made up.build"
        beside.write_text("{}", encoding="utf-8")
        self.assertIn("they also get made up.build", self.fails("pack", "build", self.file, "--asked", "x", "--message", self.note))
        self.assertTrue(self.pack("--show", beside))

    def test_a_cause_kept_with_a_reason_holds_up_nothing(self):
        number = self.pack()
        self.assertIn("ONE rebuild", self.save(number, "a", "fail", "gear, odd: a made-up ring | source | new: made-up-gear"))
        self.assertIn("made-up-gear", self.fails("pack", "build", self.file, "--asked", "x", "--message", self.note))
        self.call(lr, "answer", number, 1, "--why", "the ring is a real one, and it is listed")
        self.assertTrue(self.pack())

    def test_slips_alone_are_a_pass(self):
        number = self.pack()
        self.assertIn("No new reader", self.call(lr, "save", number, "--reader", "a", "--worth", "yes", "--missing", "looked for the hat, socks and spoon: no spoon", "--verdict", "pass", "--slips", "a comma is missing"))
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
        self.assertIn("calm: it shouts", self.standing()[1])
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
        self.note.write_text("Refund two passives." + SET, encoding="utf-8")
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


class AnswersTheRequest(unittest.TestCase):
    """A finished build's reply against the words of the request, its prices and its in-game file."""

    def names(self, asked, text, notes="", game=""):
        return [k for k, _ in mc.told(asked, text, notes, game)]

    def test_what_was_asked_for_opens_the_reply_with_its_number(self):
        asked = "make damage\n\nThe latest message, the one this reply answers: find me more mana"
        self.assertEqual(self.names(asked, "**Better, some more mana: expect 13M.**\n\nMana is 4,729."), ["asked-first"])
        self.assertEqual(self.names(asked, "**4,972 mana, 4,582 before.**"), [])
        self.assertEqual(self.names("is this good?", "Yes."), [])

    def test_an_owned_piece_that_needs_work_says_so(self):
        self.assertEqual(self.names("", "Your own amulet carries it.", "About 38 to finish."), ["not-ready"])
        self.assertEqual(self.names("", "Your own amulet carries it, once you finish it.", "About 38 to finish."), [])

    def test_the_in_game_file_ends_at_the_recommended_version(self):
        table = "| A | B |\n|---|---|\n| Low | 1 |\n| **Pushed** | 2 |"
        self.assertEqual(self.names("", table, "", "ends at Low"), ["in-game-end"])
        self.assertEqual(self.names("", table, "", "From 95: Pushed"), [])
        self.assertEqual(self.names("", table), [])

    def test_a_top_that_the_own_table_beats(self):
        table = "| Idea | Mana | Damage |\n|---|---|---|\n| A robe | 5,297 | +1% |"
        said = lambda text: [k for k, _ in mc.told("", text, "", "", table)]  # noqa: E731
        self.assertEqual(said("Mana is near its ceiling: 5,221 is the most."), ["false-ceiling"])
        self.assertEqual(said("Mana is near its ceiling with your gear: 5,018."), [])
        self.assertEqual(said("Mana is near its ceiling: 5,300."), [])

    def test_boons_it_counts_are_named(self):
        self.assertEqual(self.names("", "Everything is capped.", "Three Boons, free."), ["needs-quest"])
        self.assertEqual(self.names("", "Everything is capped with the three Boons.", "Three Boons, free."), [])

    def test_two_prices_for_the_same_kind_of_piece_are_explained(self):
        notes = "  4. The amulet is yours. With % increased mana it is better. That costs about 545 more.\n  6. Wear another amulet, with % mana and rarity (about 100{})."
        self.assertEqual(self.names("", "", notes.format("")), ["priced-apart"])
        self.assertEqual(self.names("", "", notes.format(": our estimate for buying one")), [])


if __name__ == "__main__":
    unittest.main()
