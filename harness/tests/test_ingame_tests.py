#!/usr/bin/env python3
"""get_test_results against the real protocols, and on made-up ones for what they don't hold today.
Run: python harness/tests/test_ingame_tests.py"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import core, registry  # noqa: E402
from harness.components import ingame_tests as mod  # noqa: E402
import find  # noqa: E402
import known_by  # noqa: E402
import ledger  # noqa: E402
from own_data import needs  # noqa: E402


def ask(query=None, **args):
    return registry.run("get_test_results", {**({"query": query} if query else {}), **args}, log=False)


def one(tid):
    out = ask(tid)
    assert out["data"], out
    assert [t["id"] for t in out["data"]["tests"]] == [tid], out
    return out["data"]["tests"][0], out


def codes(out):
    return {w["code"] for w in out["warnings"]}


def everything(**args):
    tests, fixes, nxt = [], [], {"args": args}
    while nxt:
        out = registry.run("get_test_results", nxt["args"], log=False)
        tests += out["data"]["tests"]
        fixes += out["data"]["pob_corrections"]
        nxt = (out["more"] or {}).get("next")
    return tests, fixes


class Basis(unittest.TestCase):
    def test_measured_ones_have_a_raw_in_game_result(self):
        got = {t["id"]: t for t in everything(basis="measured")[0]}
        self.assertLessEqual({"T-0001", "T-0033", "T-0036"}, set(got))
        for tid, t in got.items():
            self.assertIn(tid, [known_by.captures().get(e) for e in t["evidence"]])

    def test_every_basis_is_the_protocols_own_label(self):
        """known_by.py is the one judge, so this tool and search can't disagree."""
        labels = {"measured": known_by.MEASURED, "reasoned": known_by.THEORETICAL, "player-word": known_by.UNVERIFIED,
                  "none": known_by.UNVERIFIED}
        for t in everything()[0]:
            self.assertIn(labels[t["basis"]], t["known_by"], t["id"])
            self.assertEqual(t["basis"] == "measured", known_by.MEASURED in t["known_by"], t["id"])

    def test_answered_without_a_run_is_reasoned(self):
        t, out = one("T-0002")
        self.assertEqual((t["status"], t["basis"]), ("answered", "reasoned"))
        self.assertIn("not halved", t["answer"])
        self.assertIn("not_measured", codes(out))
        self.assertNotEqual(out["trust"]["confidence"], "measured")

    def test_only_part_b_was_measured(self):
        t, out = one("T-0033")
        self.assertEqual((t["status"], t["basis"], t["measured_part"]), ("answered", "measured", "B"))
        self.assertTrue(any("part B of T-0033" in w["text"] for w in out["warnings"]))

    def test_measured_answer_is_the_result_and_not_the_guess(self):
        t, out = one("T-0036")
        self.assertIn("1.54 s", t["answer"])
        self.assertIn("not in the data", t["expected_before_test"])
        self.assertEqual((out["trust"]["confidence"], codes(out) & {"not_measured"}), ("measured", set()))

    @needs("records")
    def test_measured_answer_shows_its_pob_correction(self):
        self.assertEqual([p["id"] for p in one("T-0036")[0]["pob_vs_game"]], ["PV-0029"])

    def test_players_word_unanswered_and_dropped(self):
        t, _ = one("T-0030")
        self.assertEqual(t["basis"], "player-word")
        self.assertTrue(t["answer"].startswith("**Answered"))
        for tid in ("T-0004", "T-0018", "T-0028"):  # answered, but from players' reports
            t, out = one(tid)
            self.assertEqual((t["basis"], out["trust"]["confidence"]), ("player-word", "unverified"), tid)
        self.assertEqual(one("T-0017")[0]["basis"], "none")
        t, out = one("T-0035")  # worked out from text, then dropped before anyone checked
        self.assertEqual((t["basis"], out["trust"]["confidence"]), ("reasoned", "unverified"))
        self.assertIn("Dropped", t["why_not_run"])


class Finding(unittest.TestCase):
    @needs("records")
    def test_ranges_are_split_and_nothing_is_lost(self):
        tests, fixes = everything()
        ids = [t["id"] for t in tests]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual({f"T-{n:04d}" for n in range(1, 43)}, set(ids))
        shown = {p["id"] for t in tests for p in t["pob_vs_game"]} | {p["id"] for p in fixes}
        self.assertEqual(shown, {r["id"] for r in ledger.rows("predictions")})

    def test_refs_open_in_find(self):
        index = find.Index()
        for t in everything()[0]:
            self.assertTrue(index.open(t["ref"]), t["ref"])

    def test_words(self):
        self.assertEqual(ask("does Blink wind-up add to its cooldown")["data"]["tests"][0]["id"], "T-0036")
        self.assertEqual(ask("spark hits per cast")["data"]["tests"][0]["id"], "T-0029")

    def test_id_spellings_and_map_tiers(self):
        self.assertEqual(ask("t36")["data"]["tests"][0]["id"], "T-0036")
        out = ask("T15 blink")
        self.assertNotIn("T-0015", [t["id"] for t in (out["data"] or {"tests": []})["tests"]])

    @needs("records")
    def test_words_that_only_a_correction_has(self):
        out = ask("war banner aura")
        self.assertEqual((out["status"], out["data"]["tests"]), ("ok", []))
        self.assertEqual(out["data"]["pob_corrections"][0]["id"], "PV-0003")

    @needs("records")
    def test_correction_keeps_its_own_confidence(self):
        out = ask("war banner aura")
        row = next(r for r in ledger.rows("predictions") if r["id"] == "PV-0003")
        self.assertEqual(out["sources"][0]["confidence"], row["confidence"])
        self.assertIn("PV-0003", next(w["text"] for w in out["warnings"] if w["code"] == "not_measured"))

    def test_unknown(self):
        out = ask("T-0999")
        self.assertEqual(out["status"], "not_found")
        self.assertIn("T-0001 to T-", out["error"]["message"])
        self.assertEqual(ask("zzzqqq")["error"]["retry"]["tool"], "search_knowledge")

    def test_size(self):
        self.assertLessEqual(core.size(ask(limit=42)), core.BUDGET)


HEAD = "---\nid: {}\ntitle: How long?\nsummary: s\ngame_version: 1.0.0c\nstatus: answered\nbest_answer: about 1 s\nknown_by: {}\n---\n\n"


class MadeUp(unittest.TestCase):
    def setUp(self):
        self.tests = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(mod, "PROTOCOLS", self.tests))

    def put(self, known, ids="T-0001", body="## Result\n\nIt took 2 s.\n"):
        (self.tests / f"T{ids[2:6]}-a.md").write_text(HEAD.format(ids, known) + body, encoding="utf-8")

    def test_basis_follows_the_label(self):
        for known, basis, answer in (("theoretical", "reasoned", "about 1 s"), ("PoB result", "reasoned", "about 1 s"),
                                     ("unverified", "none", "about 1 s"), ("unverified (player reports)", "player-word", "about 1 s"),
                                     ("in-game measurement [R-0001]", "measured", "It took 2 s.")):
            self.put(known)
            t, _ = one("T-0001")
            self.assertEqual((t["basis"], t["answer"]), (basis, answer), known)

    def test_a_part_and_a_test_of_a_range_keep_their_own_label(self):
        self.put("A: unverified; B: in-game measurement [R-0001]")
        t, _ = one("T-0001")
        self.assertEqual((t["basis"], t["measured_part"]), ("measured", "B"))
        self.put("theoretical; T-0003: unverified", "T-0002..T-0003", "## T-0002 One?\n\na\n\n## T-0003 Two?\n\nb\n")
        self.assertEqual([one(t)[0]["basis"] for t in ("T-0002", "T-0003")], ["reasoned", "none"])
        self.assertNotIn("T-0003", one("T-0002")[0]["known_by"])

    def test_no_protocols(self):
        self.assertEqual(ask("T-0001")["status"], "unavailable")

    def test_a_broken_file_is_named_and_skipped(self):
        self.put("theoretical")
        self.put("theoretical", "T-0002..T-0003", "## T-0002 One?\n\ntext\n")
        self.put("measured", "T-0004")  # not a label
        self.put("A: unverified", "T-0005..T-0005", "## T-0005 One?\n\ntext\n")  # says nothing about T-0005
        said = " ".join(w["text"] for w in one("T-0001")[1]["warnings"])
        for name in ("T0002-a.md", "T0004-a.md", "T0005-a.md"):
            self.assertIn(name, said)


if __name__ == "__main__":
    unittest.main()
