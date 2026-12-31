#!/usr/bin/env python3
"""Tests for tools/find.py: can it find the answers to the owner's real questions, and does it say how far to trust them?

  python tools/tests/test_find.py            all tests
  python tools/tests/test_find.py --report   accuracy for both question sets, the speed, and what moved since the last saved run
  python tools/tests/test_find.py --report --save "what changed"    also add this run to find_benchmark.json

The questions and their answers are in find_questions.json. These run against the files in this copy, so a new page
that pushes a right answer out of the results fails here. No network.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import platform
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import find  # noqa: E402
import game_index  # noqa: E402
import passives_build  # noqa: E402
from own_data import leave_out, needs  # noqa: E402

QUESTIONS = json.loads((Path(__file__).parent / "find_questions.json").read_text(encoding="utf-8"))
BENCHMARK = Path(__file__).parent / "find_benchmark.json"
KNOWN_MISSES = {"is the flask unused for much of this tree?"}  # needs the conversation it was asked in
INDEX = find.Index()


def rank(q: dict) -> int | None:
    """Place of the first right answer in what the tool prints, or None."""
    if "filter" in q:
        rows, _, _ = find.filter_uniques(new=q["filter"]["new"], build=q["filter"]["build"])
        names = [u["name"] for u, _, _ in rows]
        return 1 if find.hint(q["ask"]) and set(q["uniques"]) <= set(names) else None
    refs = [r[1].lower() for r in INDEX.search(q["ask"])]
    if any(not any(want.lower() in ref for ref in refs) for want in q.get("also", [])):
        return None
    return next((i for i, ref in enumerate(refs, 1) if any(a.lower() in ref for a in q["answers"])), None)


def run(*args: str) -> tuple[int, str]:
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["find.py", *args]), mock.patch.object(find, "Index", lambda: INDEX), contextlib.redirect_stdout(out):
        code = find.main()
    return code, out.getvalue()


class Questions(unittest.TestCase):
    def check(self, group: str):
        for q in QUESTIONS[group]:
            with self.subTest(q["ask"]):
                if q["ask"] not in KNOWN_MISSES and not leave_out(f"question {q['ask']!r}", *q.get("needs", [])):
                    self.assertIsNotNone(rank(q), "the right answer is not in the results")

    def test_tuning_questions_find_their_answer(self):
        self.check("tuning")

    def test_unseen_questions_find_their_answer(self):
        self.check("unseen")

    @needs("keywords")
    def test_past_web_lookups_are_answered_here(self):
        self.check("lookups")


class Labels(unittest.TestCase):
    def test_library_label_gives_confidence_review_and_version(self):
        fm = {"confidence": "likely", "reviewed": "pending", "game_version": "1.0.0c", "status": "current"}
        def tag(**change):
            return find.label(find.meta("library", fm | change))
        self.assertEqual(tag(), "library, likely, unreviewed, 1.0.0c")
        self.assertIn("STALE", tag(status="stale"))
        self.assertIn(", reviewed,", tag(reviewed="2026-12-22 by Claude"))

    def test_every_library_match_is_labelled(self):
        for (tag,) in INDEX.db.execute("select label from t where kind = 'library'"):
            self.assertRegex(tag, r"^library, (confirmed|likely|unverified|[a-z ]+), (un)?reviewed, .*\d")

    def test_meta_gives_the_label_as_fields(self):
        row = INDEX.open("mechanics/bleed-sources")[0]
        fields = INDEX.meta(row)
        self.assertEqual(set(fields), {"kind", "confidence", "reviewed", "status", "game_version", "known_by"})
        self.assertEqual(find.label(fields), row[7])

    @needs("keywords")
    def test_unknown_version_and_missing_stats_are_said(self):
        self.assertIn(INDEX.open("keyword/detonator-skills")[0][7],  # from poe2db's page, or from the client itself (tools/get.py)
                      ("keyword, game data, version likely, 1.0.0c", "keyword, game data, 1.0.0c", "keyword, game data, 1.0.1"))
        self.assertIn(INDEX.open("keyword/necrotic-poison")[0][7], ("keyword, game data, 1.0.0c", "keyword, game data, 1.0.1"))
        for page in ("mechanics/bleed-sources", "mechanics/culling-strike"):   # the label follows the page's own line
            pending = "\nreviewed: pending" in (find.ROOT / "research" / "curated" / f"{page}.md").read_text(encoding="utf-8")
            self.assertEqual(INDEX.open(page)[0][7].split(", ")[2], "unreviewed" if pending else "reviewed")
        for name in find.filter_uniques(new=True)[2]:
            self.assertIn("UNEVALUATED", INDEX.open(f"unique/{find.slug(name)}")[0][7])

    def test_raw_never_outranks_the_page_made_from_it(self):
        kinds = [r[0] for r in INDEX.search("chance to poison sources")]
        self.assertEqual(kinds[0], "library")

    @needs("ladder")
    def test_only_the_newest_ladder_snapshot_unless_dated(self):
        def days(question: str) -> set[str]:
            return {m[1] for r in INDEX.search(question, 10, {"ladder"}) if (m := re.match(r"D-ladder/(\d{4}-\d\d-\d\d)/", r[1]))}
        every = {m[1] for (r,) in INDEX.db.execute("select ref from t") if (m := re.match(r"D-ladder/(\d{4}-\d\d-\d\d)/", r))}
        if len(every) < 2:
            self.skipTest("this copy has no two ladder snapshots")
        self.assertEqual(days("ladder overview ascendancy shares"), {max(every)})
        self.assertIn(min(every), days(f"ladder overview {min(every)}"))

    def test_refs_are_unique(self):
        total, distinct = INDEX.db.execute("select count(ref), count(distinct ref) from t").fetchone()
        self.assertEqual(total, distinct)


class Output(unittest.TestCase):
    def test_open_prints_only_the_section(self):
        code, out = run("--open", "mechanics/bleed#numbers")
        self.assertEqual(code, 0)
        self.assertIn("Base magnitude", out)
        self.assertNotIn("Worked example", out)

    def test_open_by_number_is_the_listed_match(self):
        ref = INDEX.search("Blink cooldown")[1][1]
        self.assertIn(ref, run("Blink cooldown", "--open", "2")[1])

    @needs("records")
    def test_open_one_ledger_row(self):
        out = run("--open", "V-0041")[1]
        self.assertIn("verdict: rejected", out)
        self.assertNotIn("V-0042", out)

    def test_long_sections_are_cut_and_say_so(self):
        ref = INDEX.db.execute("select ref from t order by length(body) desc limit 1").fetchone()[0]
        out = run("--open", ref)[1]
        self.assertLess(len(out), find.MAX_OUTPUT + 1000)
        self.assertIn("add --all", out)

    def test_results_stay_short(self):
        for q in QUESTIONS["tuning"] + QUESTIONS["unseen"]:
            self.assertLess(len(run(q["ask"])[1]), 5000, q["ask"])

    @needs("runs")
    def test_biggest_ledger_is_summed_up(self):
        out = run("--node", "Insightfulness")[1]
        self.assertIn("PoB runs", out)
        self.assertLess(len(out), 1500)

    def test_a_socket_only_an_anoint_reaches_says_what_fits_in(self):
        node = {"name": "Far Gift", "isJewelSocket": True, "stats": {1: "Grim Jewel Socket"}, "recipe": {1: "Fear", 2: "Greed", 3: "Ire"}}
        rows = passives_build.rows({"7": node, "8": {"name": "Plain", "isJewelSocket": True}})
        self.assertEqual([(r["name"], r["kind"], r["anoint"]) for r in rows], [("Far Gift", "jewel socket", ["Fear", "Greed", "Ire"])])
        words = [{"term": "Grim Jewel Sockets", "text": "No unique jewel\nfits."}, {"term": "Jewel", "text": "A gem."}]
        with mock.patch.object(find.db, "where", lambda path, name: rows[:1]), mock.patch.object(find.db, "rows", lambda path: words):
            self.assertEqual(find.node_text("far gift").splitlines(), [
                "Far Gift (jewel socket, 1 on the tree): Grim Jewel Socket; Anoint: Fear, Greed, Ire", "    Grim Jewel Sockets: No unique jewel fits."])

    def test_the_list_of_nodes_has_those_without_words_too(self):
        tree = {9: {"name": "Attribute", "isAttribute": True}, 3: {"name": "Fire Mastery", "isOnlyImage": True}, 5: {"name": "Seer", "ascendancyName": "Oracle", "isAscendancyStart": True}}
        self.assertEqual(passives_build.nodes(tree), [[3, "Fire Mastery", "picture", ""], [5, "Seer", "ascendancy start", "Oracle"], [9, "Attribute", "attribute", ""]])

    def test_wrong_ref_suggests_the_right_ones(self):
        code, out = run("--open", "mechanics/bleed#nope")
        self.assertEqual(code, 1)
        self.assertIn("mechanics/bleed#numbers", out)

    def test_kind_filter_finds_common_words(self):
        rows = INDEX.search("chaos", kinds={"decision"})
        self.assertTrue(rows)
        self.assertEqual({r[0] for r in rows}, {"decision"})

    def test_missing_data_is_named(self):
        self.assertEqual(find.missing_data(), "")
        with mock.patch.object(find, "ROOT", Path(__file__).parent), mock.patch.object(game_index, "ROOT", Path(__file__).parent):
            self.assertIn("data/uniques/uniques.jsonl", find.missing_data())
            with self.assertRaisesRegex(SystemExit, "missing or empty"):
                find.filter_uniques(["minion"])

    def test_no_match_says_so(self):
        self.assertEqual(run("zzqqxx")[0], 1)


class Uniques(unittest.TestCase):
    @needs("client items")
    def test_new_poison_and_chaos(self):
        rows, mechs, blank = find.filter_uniques(new=True, build="chayula poison build")
        self.assertEqual(set(mechs), {"poison", "chaos", "withered"})
        self.assertTrue(all(u["change_0_5_to_1_0"] == "new" for u, _, _ in rows))
        self.assertIn("The Flame of Hope", [u["name"] for u, _, _ in rows])
        self.assertIn("Requiem", blank)  # no published stats: reported, never dropped silently

    def test_defence_only_rows_come_last(self):
        flags = [d for _, _, d in find.filter_uniques(["chaos"], new=True)[0]]
        self.assertEqual(flags, sorted(flags))

    def test_unknown_mechanic_is_refused(self):
        with self.assertRaises(SystemExit):
            find.filter_uniques(["poisson"])


def report(save: str | None) -> None:
    runs = json.loads(BENCHMARK.read_text(encoding="utf-8")) if BENCHMARK.exists() else []
    before = runs[-1]["ranks"] if runs else {}
    ranks, scores = {}, {}
    for group in ("tuning", "unseen"):
        ranks[group] = {q["ask"]: rank(q) for q in QUESTIONS[group]}
        found = [r for r in ranks[group].values() if r]
        scores[group] = {"questions": len(ranks[group]), "shown": len(found), "top_3": sum(r <= 3 for r in found), "first": sum(r == 1 for r in found)}
        print(f"\n{group}: " + ", ".join(f"{k} {v}" for k, v in scores[group].items()))
        for ask, r in ranks[group].items():
            old = before.get(group, {}).get(ask, "new")
            print(f"  {r or 'MISS':>4}  {ask}" + ("" if old == r or not runs else f"   (was {old or 'MISS'})"))
    start = time.perf_counter()
    index = find.Index()
    built = time.perf_counter() - start
    asks = [q["ask"] for g in ("tuning", "unseen") for q in QUESTIONS[g]]
    start = time.perf_counter()
    for ask in asks:
        index.search(ask)
    each = (time.perf_counter() - start) / len(asks)
    speed = {"records": index.db.execute("select count(*) from t").fetchone()[0], "index_seconds": round(built, 2),
             "ms_per_question": round(each * 1000, 1), "bytes_per_question": sum(len(run(ask)[1].encode()) for ask in asks) // len(asks),
             "machine": f"{platform.system()}, Python {platform.python_version()}"}
    print("\n" + ", ".join(f"{k} {v}" for k, v in speed.items()))
    if save:
        runs.append({"date": time.strftime("%Y-%m-%d", time.gmtime()), "change": save, "scores": scores, "speed": speed, "ranks": ranks})
        BENCHMARK.write_text(json.dumps(runs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"saved as run {len(runs)} in {BENCHMARK.name}")


if __name__ == "__main__":
    if "--report" in sys.argv:
        sys.stdout.reconfigure(encoding="utf-8")
        report(sys.argv[sys.argv.index("--save") + 1] if "--save" in sys.argv else None)
    else:
        unittest.main()
