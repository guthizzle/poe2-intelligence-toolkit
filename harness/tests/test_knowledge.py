#!/usr/bin/env python3
"""Tests for harness/components/knowledge.py on the real files.

  python harness/tests/test_knowledge.py            all tests
  python harness/tests/test_knowledge.py --report   how many of the PR's real questions search_knowledge answers

Both question sets are only read here. Never tune anything on `unseen` (tools/tests/find_questions.json).
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import core, registry  # noqa: E402
from harness.components import knowledge as k  # noqa: E402
import find  # noqa: E402  (core puts tools/ on the path)
import game_index  # noqa: E402
from own_data import leave_out, needs  # noqa: E402

QUESTIONS = json.loads((core.ROOT / "tools/tests/find_questions.json").read_text(encoding="utf-8"))
ASKS = [q["ask"] for group in ("tuning", "unseen") for q in QUESTIONS[group]]
NEEDS_CONTEXT = "is the flask unused for much of this tree?"     # a known miss in the PR's tests too


def setUpModule():
    quiet = mock.patch.object(core, "copy_warnings", lambda: [])     # git takes 45 ms a call, and this file makes 1,000
    quiet.start()
    unittest.addModuleCleanup(quiet.stop)


def ask(tool: str, **args) -> dict:
    return registry.run(tool, args, log=False)


def codes(out: dict) -> set[str]:
    return {w["code"] for w in out["warnings"]}


def returned(out: dict) -> list[str]:
    return [h["ref"] for h in out["data"]["hits"]] + out["data"]["also_named"]


def rank(q: dict) -> int | None:
    """Place of the first right answer, scored as tools/tests/test_find.py does it."""
    out = ask("search_knowledge", query=q["ask"])
    if "filter" in q:
        use = out["data"]["use_instead"]
        if not use or use["tool"] != "filter_uniques":
            return None
        rows, _, _ = find.filter_uniques(new=use["args"]["new_in_1_0"], build=use["args"]["build"])
        return 1 if set(q["uniques"]) <= {u["name"] for u, _, _ in rows} else None
    refs = [r.lower() for r in returned(out)]
    if any(not any(want.lower() in ref for ref in refs) for want in q.get("also", [])):
        return None
    return next((i for i, ref in enumerate(refs, 1) if any(a.lower() in ref for a in q["answers"])), None)


def with_status(ref: str, **change):
    """Pretend that one page's front matter says something else."""
    real = find.Index.meta
    return mock.patch.object(find.Index, "meta", lambda self, row: real(self, row) | (change if row[1].split("#")[0] == ref else {}))


class Search(unittest.TestCase):
    def test_find_py_still_has_what_is_used_here(self):
        self.assertEqual(find.Index.COLS, "kind, ref, title, head, body, path, line, label")
        self.assertEqual(set(k.KINDS), set(find.WEIGHT))

    def test_same_order_as_the_command_line(self):
        for q in ASKS + ["Blink cooldown", "Mageblood", "chaos", "poison"]:
            out = io.StringIO()
            with mock.patch.object(sys, "argv", ["find.py", q]), mock.patch.object(find, "Index", k.index), contextlib.redirect_stdout(out):
                find.main()
            printed = re.findall(r"^\d+\. (.+?)  \[", out.getvalue(), re.M)
            self.assertEqual(returned(ask("search_knowledge", query=q)), printed, q)

    def test_real_questions_find_their_answer(self):
        for group in ("tuning", "unseen"):
            misses = [q["ask"] for q in QUESTIONS[group] if q["ask"] != NEEDS_CONTEXT
                      and not leave_out(f"question {q['ask']!r}", *q.get("needs", [])) and rank(q) is None]
            self.assertLessEqual(len(misses), 1, misses)     # one new page must not block its own pull request

    def test_every_ref_opens(self):
        for q in ASKS:
            out = ask("search_knowledge", query=q)
            for ref in {*returned(out), *(s["ref"] for s in out["sources"])}:
                got = ask("read_source", ref=ref)
                self.assertEqual(got["status"], "ok", ref)
                self.assertEqual(got["data"]["ref"], ref)

    def test_each_hit_has_its_own_source(self):
        out = ask("search_knowledge", query="poison", limit=20)
        self.assertEqual([h["ref"] for h in out["data"]["hits"]], [s["ref"] for s in out["sources"]])
        self.assertIsNone(out["trust"])

    def test_pages_follow_on(self):
        seen, args = [], {"query": "poison", "limit": 20}
        for _ in range(3):
            out = ask("search_knowledge", **args)
            seen += [h["ref"] for h in out["data"]["hits"]]
            args = out["more"]["next"]["args"]
        self.assertEqual(seen, [r[1] for r in k.index().search("poison", len(seen))][:len(seen)])

    def test_labels(self):
        for kind in ("raw", "sorted"):
            out = ask("search_knowledge", query="chance to poison", kinds=[kind])
            self.assertEqual({s["kind"] for s in out["sources"]}, {kind})
            self.assertIn("verify_only", codes(out))
        self.assertEqual({s["confidence"] for s in ask("search_knowledge", query="Contagion", kinds=["gem"])["sources"]}, {"game-data"})
        gone = next(r for r in k.index().db.execute("select ref, title, meta from t where kind = 'gem'") if '"removed' in r[2])
        self.assertIn("not_obtainable", codes(ask("read_source", ref=gone[0])))

    def test_test_notes_never_look_measured(self):
        out = ask("search_knowledge", query="Mind over Matter halve remnant", kinds=["test"])
        self.assertEqual({s["confidence"] for s in out["sources"]}, {"unknown"})
        self.assertIn("get_test_results", next(w["text"] for w in out["warnings"] if w["code"] == "not_measured"))
        self.assertEqual(out["data"]["use_instead"], core.next_call("get_test_results", query="T-0002"))

    def test_points_to_the_better_tool(self):
        self.assertEqual(ask("search_knowledge", query="Mageblood")["data"]["use_instead"], core.next_call("get_item", name="Mageblood"))
        self.assertEqual(ask("search_knowledge", query="result of T-0036")["data"]["use_instead"]["args"], {"query": "T-0036"})

    def test_unrelated_question_is_flagged(self):
        out = ask("search_knowledge", query="who is the prime minister of france")
        self.assertIn("words_not_found", codes(out))
        self.assertEqual(out["data"]["words_not_found"], ["minister", "france"])
        self.assertNotIn("words_not_found", codes(ask("search_knowledge", query="fiery ground sources")))


class Trust(unittest.TestCase):
    def test_stale_page_is_flagged_and_says_not_current(self):
        with with_status("mechanics/bleed", status="stale"):
            outs = [ask("search_knowledge", query="bleed numbers", kinds=["library"]), ask("read_source", ref="mechanics/bleed#numbers"),
                    ask("read_source", ref="mechanics/bleed", whole_page=True), ask("get_mechanics", topic="bleed")]
        for out in outs:
            self.assertIn("stale", codes(out))
        hits = {h["ref"]: h["text"] for h in outs[0]["data"]["hits"]}
        texts = [t for ref, t in hits.items() if ref.split("#")[0] == "mechanics/bleed"] + [o["data"]["text"] for o in outs[1:3]]
        texts += [outs[3]["data"]["summary"], *outs[3]["data"]["sections"].values()]
        self.assertGreater(len(texts), 5)
        for t in texts:
            self.assertTrue(t.startswith("Not current: "), t[:40])

    def test_unreviewed_and_reviewed(self):
        for reviewed in ("unreviewed", "reviewed"):
            with with_status("mechanics/bleed", reviewed=reviewed):
                for out in (ask("read_source", ref="mechanics/bleed#numbers"), ask("get_mechanics", topic="bleed")):
                    self.assertIs(out["trust"]["reviewed"], reviewed == "reviewed")
                    self.assertEqual("unreviewed" in codes(out), reviewed == "unreviewed")
                    self.assertNotIn("approved", json.dumps(out))
        for name in ("search_knowledge", "get_mechanics"):
            self.assertIn("doesn't mean the owner approved", registry.tools()[name].description)

    def test_gap_is_only_claimed_when_all_was_read(self):
        calls = [("search_knowledge", {"query": "zzqqxx"}), ("get_mechanics", {"topic": "zzqqxx"}), ("read_source", {"ref": "zzqqxx"})]
        for tool, args in calls:
            out = ask(tool, **args)
            self.assertEqual(out["status"], "not_found", tool)
        self.assertIn("gap", ask("search_knowledge", query="zzqqxx")["error"]["message"])
        with mock.patch.object(find, "missing_data", lambda: "WARNING: not in this copy, so not searched: data/x"):
            for tool, args in calls:
                out = ask(tool, **args)
                self.assertEqual(out["status"], "unavailable", tool)
                self.assertNotIn("gap", out["error"]["message"])
                self.assertIn("source_unavailable", codes(out))
            self.assertIn("source_unavailable", codes(ask("search_knowledge", query="bleed")))

    def test_copy_without_a_library(self):
        self.addCleanup(k.index.cache_clear)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(find, "ROOT", Path(tmp)), mock.patch.object(game_index, "ROOT", Path(tmp)), \
                mock.patch.dict("os.environ", POE2_DATA_DIR=tmp), \
                mock.patch("records.rows", return_value=[]):  # nor a private folder with rows of its own
            k.index.cache_clear()
            out = ask("search_knowledge", query="bleed")
        self.assertEqual(out["status"], "unavailable")
        self.assertIn("research/curated", json.dumps(out["warnings"]))


class Read(unittest.TestCase):
    def whole(self, **args) -> tuple[str, int]:
        text, pages, call = "", 0, args
        while call:
            out = ask("read_source", **call)
            self.assertEqual(out["status"], "ok")
            self.assertEqual(out["data"]["offset"], len(text))
            text, pages = text + out["data"]["text"], pages + 1
            call = out["more"]["next"]["args"] if len(text) < out["data"]["chars"] else None
        return text, pages

    def test_long_text_loses_and_repeats_nothing(self):
        rows = k.index().db.execute("select ref, body from t where length(body) between 5000 and 60000 and kind != 'raw' "
                                    "order by length(body) desc limit 12").fetchall()
        for ref, body in rows:
            text, pages = self.whole(ref=ref)
            self.assertEqual(text, body, ref)
        self.assertGreater(self.whole(ref=rows[0][0])[1], 1)

    def test_hard_text_is_cut_to_size_without_loss(self):
        for text in ("x" * 20000, "é\n" * 9000, '"\\' * 9000, "a b" * 5000 + "\n" + "c" * 7000, "\n" * 7000):
            got, at = "", 0
            while at < len(text):
                part = k.piece(text, at)
                self.assertTrue(part)
                self.assertLessEqual(core.size(part), k.TEXT)
                got, at = got + part, at + len(part)
            self.assertEqual(got, text)

    def test_whole_page_has_every_section(self):
        text, _ = self.whole(ref="mechanics/bleed", whole_page=True)
        for r in k.index().open("mechanics/bleed"):
            self.assertIn(r[4], text)

    def test_raw_note_is_read_in_full(self):
        ref, path = k.index().db.execute("select ref, path from t where kind = 'raw' and ref not like '%#%' and length(body) < 60000 order by length(body) desc").fetchone()
        text, _ = self.whole(ref=ref)
        whole = (core.ROOT / path).read_text(encoding="utf-8")
        self.assertTrue(text.endswith(whole.rstrip()[-300:]))
        self.assertIn("verify_only", codes(ask("read_source", ref=ref)))

    def test_ids_inside_a_range(self):
        for n in range(1, 43):
            out = ask("read_source", ref=f"T-{n:04}")
            self.assertEqual(out["status"], "ok", n)
            self.assertIn("not_measured", codes(out))
        out = ask("read_source", ref="t-0003")
        self.assertTrue(out["data"]["ref"].startswith("T-0002..T-0008#t-0003-"))
        self.assertEqual(ask("read_source", ref=out["data"]["ref"])["data"], out["data"])
        self.assertEqual(ask("read_source", ref="T-0099")["status"], "not_found")

    def test_refs_are_never_paths(self):
        for ref in ("CLAUDE.md", "../../../etc/passwd", "/etc/passwd", "research/curated/mechanics/bleed.md", "%", "T-____"):
            self.assertEqual(ask("read_source", ref=ref)["status"], "not_found", ref)

    def test_wrong_section_suggests_the_right_ones(self):
        self.assertIn("mechanics/bleed#numbers", ask("read_source", ref="mechanics/bleed#nope")["error"]["choices"])

    @needs("ladder")
    def test_page_lists_its_sections(self):
        out = ask("read_source", ref="D-ladder/2026-12-20/archetypes")     # over 80 sections: the list is cut and says so
        self.assertLessEqual(core.size(out), core.BUDGET + 4000)
        self.assertEqual(ask(out["more"]["next"]["tool"], **out["more"]["next"]["args"])["status"], "ok")

    def test_an_offset_past_the_end_is_refused(self):
        self.assertEqual(ask("read_source", ref="mechanics/bleed", offset=10 ** 6)["status"], "invalid")


class Mechanics(unittest.TestCase):
    def test_topics_find_their_page(self):
        pages = {"bleed": "mechanics/bleed", "Bleeding": "mechanics/bleed", "culling strike": "mechanics/culling-strike",
                 "energy shield": "mechanics/energy-shield", "item rarity": "items/item-rarity", "freeze": "mechanics/buildup-and-stun",
                 "flasks": "mechanics/flasks-charms", "evasion": "mechanics/evasion-deflection", "spirit": "mechanics/spirit-reservation", "MoM": "mechanics/damage-taken-order"}
        for topic, page in pages.items():
            out = ask("get_mechanics", topic=topic)
            self.assertEqual(out["data"]["page"], page, topic)
            self.assertTrue(out["data"]["sections"], topic)
        self.assertNotIn("partial_data", codes(ask("get_mechanics", topic="bleed")))
        self.assertIn("partial_data", codes(ask("get_mechanics", topic="freeze")))
        self.assertIn("freeze", ask("get_mechanics", topic="freeze")["data"]["sections"])

    def test_a_gem_or_unique_is_sent_to_get_item(self):
        for name in ("Swift Affliction II", "rapid attacks ii", "Widowhail"):
            out = ask("get_mechanics", topic=name)
            self.assertEqual((out["status"], out["error"]["retry"]["tool"]), ("not_found", "get_item"), name)

    @needs("keywords")
    def test_game_text_and_sources(self):
        out = ask("get_mechanics", topic="bleed")
        self.assertEqual(out["data"]["game_text"]["ref"], "keyword/bleeding")
        self.assertEqual([s["ref"] for s in out["sources"]][:2], ["mechanics/bleed", "keyword/bleeding"])

    @needs("records")
    def test_corrections_that_bear_on_the_topic(self):
        def ids(topic):
            return {p["id"] for p in ask("get_mechanics", topic=topic)["data"]["pob_corrections"]}
        self.assertIn("PV-0001", ids("spark"))
        self.assertLessEqual({"PV-0017", "PV-0022"}, ids("flask charges"))
        self.assertNotIn("PV-0001", ids("bleed"))

    def test_section(self):
        out = ask("get_mechanics", topic="bleed", section="How it works")
        self.assertEqual(list(out["data"]["sections"]), ["how-it-works"])
        out = ask("get_mechanics", topic="bleed", section="nope")
        self.assertEqual(out["status"], "invalid")
        self.assertIn("numbers", out["error"]["choices"])

    def test_every_page_and_ref(self):
        """Every library page answers inside the size limit, and every ref in the answer opens."""
        refs = set()
        for ref, title in k.index().db.execute("select ref, title from t where kind = 'library' and head = '' and ref not like 'meta/%'").fetchall():
            out = ask("get_mechanics", topic=title)
            self.assertEqual(out["status"], "ok", ref)
            self.assertNotIn("[cut here]", json.dumps(out), ref)
            d = out["data"]
            refs |= {s["ref"] for s in out["sources"]} | {s["ref"] for s in d["other_sections"]} | set(d["related"])
        for ref in refs:
            self.assertEqual(ask("read_source", ref=ref)["status"], "ok", ref)


def report() -> None:
    for group in ("tuning", "unseen"):
        ranks = [(rank(q), q["ask"]) for q in QUESTIONS[group]]
        found = [r for r, _ in ranks if r]
        print(f"{group}: right source {len(found)}/{len(ranks)}, first {sum(r == 1 for r in found)}, top 3 {sum(r <= 3 for r in found)}; "
              f"missed: {[a for r, a in ranks if not r]}")


if __name__ == "__main__":
    report() if "--report" in sys.argv else unittest.main()
