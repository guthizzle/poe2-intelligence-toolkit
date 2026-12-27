#!/usr/bin/env python3
"""Tests for get_verdicts. Run: python harness/tests/test_verdicts.py"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import core, registry  # noqa: E402
import ledger  # noqa: E402
from own_data import needs  # noqa: E402

PITCHES = ["Eviscerate Assassin with a stance swap and Withering Presence", "Titan with Boss Tamer djinn",
           "Pestilent Volley poison build detonated by Fire Trap", "Lich mana stacker with Spark, Efficiency and Mana Leech support",
           "HILTLESS blood stance", "a plain walk in the park"]


def ask(**args):
    return registry.run("get_verdicts", args, log=False)


def row(rid, **over):
    return {"id": rid, "date": "2026-12-20", "game_version": "1.0.0c", "build": "general", "evidence": ["R-0001"], "confidence": "confirmed",
            "by": "test", "subject": "s", "kind": "pitch", "verdict": "rejected", "tags": [], "quote": "no", "lesson": "l", "watch": ["zap"], **over}


@needs("records")
class RealLedger(unittest.TestCase):
    def test_same_hits_as_the_command(self):
        for pitch in PITCHES:
            with self.subTest(pitch=pitch):
                cli = subprocess.run([sys.executable, str(core.ROOT / "tools/ledger.py"), "pitch-check", pitch],
                                     capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
                want = re.findall(r"^([VC]-\d{4,}) ", cli.stdout, re.M)
                data = ask(pitch=pitch)["data"]
                self.assertEqual(sorted(want), sorted(data["ids"]))
                self.assertEqual(data["ids"], [m["id"] for m in data["matches"]])
                self.assertEqual(data["total"], len(want))

    def test_long_pitch_never_loses_a_hit_silently(self):
        everything = " ".join(w for r in ledger.rows("verdicts") for w in r["watch"])
        everything += " ".join(p for r in ledger.rows("combos") for p in r["pieces"])
        everything = everything[:19000]  # the tool takes 20,000 characters, and a grown ledger holds more
        out = ask(pitch=everything)
        self.assertEqual(sorted(out["data"]["ids"]), sorted(r["id"] for _, r in ledger.pitch_check(everything)))
        self.assertLess(len(out["data"]["matches"]), out["data"]["total"])
        self.assertTrue(out["more"])
        self.assertEqual(len(out["sources"]), len(out["data"]["matches"]))

    def test_no_clash_is_not_approval(self):
        out = ask(pitch="a plain walk in the park")
        self.assertEqual((out["status"], out["data"]["matches"]), ("ok", []))
        self.assertIn("No clash found, not approval", out["data"]["summary"])

    def test_his_words_and_summaries_are_apart(self):
        rows = {r["id"]: r for r in ledger.rows("verdicts")}
        seen, nxt = {}, {"limit": 60}
        while nxt:
            out = ask(**nxt)
            seen |= {m["id"]: m for m in out["data"]["matches"]}
            nxt = out["more"] and out["more"]["next"]["args"]
        self.assertEqual(set(seen), set(rows))
        self.assertEqual((seen["V-0011"]["quote"], seen["V-0011"]["note"]), (None, "pieces don't interact"))
        for rid, m in seen.items():
            self.assertTrue(m["quote"] == rows[rid]["quote"] or f"({m['note']})" == rows[rid]["quote"], rid)

    def test_superseded_combo_is_marked_and_last(self):
        out = ask(pitch=PITCHES[2])["data"]["matches"]
        by_id = {m["id"]: m for m in out}
        self.assertEqual(by_id["C-0037"]["superseded_by"]["id"], "C-0041")
        self.assertEqual((by_id["C-0041"]["result"], by_id["C-0041"]["confidence"]), ("broken", "confirmed"))
        self.assertEqual(out[-1]["id"], "C-0037")

    def test_build_names_match_by_words(self):
        want = {r["id"] for n in ("verdicts", "combos") for r in ledger.rows(n) if {w[:5] for w in core.words(r["build"])} == {"lich", "mana", "stack"}}
        for name in ("Mana Stacking Lich", "lich-mana-stacker", "Lich mana stacker"):
            out = ask(build=name, limit=60)
            got = {m["id"] for m in out["data"]["matches"]}
            self.assertEqual(out["data"]["total"], len(want))
            self.assertLessEqual(got, want)
            self.assertIn("works", {m.get("result") for m in out["data"]["matches"]})
        near = ask(build="Lich mana stacker of doom")
        self.assertEqual(near["status"], "not_found")
        self.assertIn("Lich mana stacker", near["error"]["choices"])

    def test_filters(self):
        out = ask(verdict="rejected", kind="build", limit=60)["data"]
        self.assertEqual(out["total"], sum(r["verdict"] == "rejected" and r["kind"] == "build" for r in ledger.rows("verdicts")))
        dates = [m["date"] for m in out["matches"]]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertEqual(ask(pitch="x", build="y")["status"], "invalid")
        self.assertEqual(ask(offset=9999)["status"], "invalid")


class MadeUpLedger(unittest.TestCase):
    def ask(self, lines, **args):
        with tempfile.TemporaryDirectory() as tmp:
            for name, rows in lines.items():
                (Path(tmp) / f"{name}.jsonl").write_text("\n".join(r if isinstance(r, str) else json.dumps(r) for r in rows), encoding="utf-8")
            # The private folder too, or this copy's own rows would be read beside the made-up ones.
            with mock.patch.object(ledger, "DIR", Path(tmp)), mock.patch.object(ledger, "path", lambda name: Path(tmp) / "own" / f"{name}.jsonl"):
                return ask(**args)

    def test_newest_verdict_wins_through_a_chain(self):
        rows = [row("V-0001"), row("V-0002", notes="supersedes V-0001"), row("V-0003", verdict="liked", watch=["other"], notes="supersedes V-0002")]
        data = self.ask({"verdicts": rows, "combos": []}, pitch="zap")["data"]
        self.assertEqual({m["id"]: m["superseded_by"]["id"] for m in data["matches"]}, {"V-0001": "V-0003", "V-0002": "V-0003"})
        self.assertEqual(data["matches"][0]["superseded_by"]["outcome"], "liked")
        self.assertIn("0 against", data["summary"])

    def test_rows_that_supersede_each_other_end(self):
        rows = [row("V-0001", notes="supersedes V-0002"), row("V-0002", notes="supersedes V-0001")]
        self.assertEqual(self.ask({"verdicts": rows, "combos": []}, pitch="zap")["status"], "ok")

    def test_unreadable_row_is_reported(self):
        out = self.ask({"verdicts": [row("V-0001"), '{"id": "V-00'], "combos": []}, pitch="zap")
        self.assertEqual(out["data"]["ids"], ["V-0001"])
        self.assertIn("verdicts.jsonl:2", next(w["text"] for w in out["warnings"] if w["code"] == "partial_data"))

    def test_missing_ledger_is_not_no_clash(self):
        self.assertEqual(self.ask({"verdicts": [row("V-0001")]}, pitch="nothing")["status"], "unavailable")

    def test_a_copy_without_verdicts_still_checks_combinations(self):
        combo = {k: v for k, v in row("C-0001").items() if k not in ("subject", "kind", "verdict", "tags", "quote", "lesson")}
        out = self.ask({"combos": [combo | {"pieces": ["Zap", "Fork"], "claim": "c", "result": "broken", "why": "w"}]}, pitch="Zap with Fork")
        self.assertEqual((out["status"], out["data"]["ids"]), ("ok", ["C-0001"]))
        self.assertIn("No verdicts are saved", " ".join(w["text"] for w in out["warnings"]))  # a copy behind main has another warning first


if __name__ == "__main__":
    unittest.main()
