#!/usr/bin/env python3
"""Run the harness's test suites side by side and say how many tests each one really ran.

  python tools/tests/run.py            the quick suites (4 minutes on 4 cores, standard library only)
  python tools/tests/run.py video      the suites that make and measure fake videos (about a minute)
  python tools/tests/run.py browser    the trade extension in a real Chromium against a pretend site (about two minutes)
  python tools/tests/run.py pob        the suites that need Path of Building (about a minute, after tools/pob_headless.py setup)
  python tools/tests/run.py local      the suites that need the owner's build files, Path of Building and the mcp package
  python tools/tests/run.py all        all five
  python tools/tests/run.py --suite "receipts" [--suite "tool gaps"]     only these, from any group
  python tools/tests/run.py --list     the suites and their groups
  python tools/tests/run.py --all-data leave no test out, for a copy that should have its own data

A test that needs data a fresh copy doesn't have (your prices and records, or client tables; tools/tests/own_data.py) is
left out there, and the last lines say how many. With --all-data it runs and fails instead.

The video suites need `pip install -r tools/tests/requirements.txt` and the tesseract program.
A suite fails when it exits with an error, runs no tests, or skips any: a missing package must not look like a pass.
The browser suite needs node with playwright and its Chromium.
GitHub runs quick (on Windows too), video and browser on every change, and pob when the PoB files change. It can't run local, so run that before
merging a change to get_build or the MCP server. A new test file goes in SUITES.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# What a suite prints for the tests it ran, by the way it is started.
COUNTS = {
    "unittest": r"^Ran (\d+) tests? in",
    "pytest": r"\b(\d+) passed\b",
    "lines": r"^PASS ",                 # one line per passed test
    "files": r"^(\d+) test files, 0 problems$",
}
LEFT_OUT = re.compile(r"^LEFT OUT .*\(needs (.+)\)$", re.M)
SKIPPED = re.compile(r"^SKIP\b.*|\bskipped=\d+|\b\d+ (?:skipped|deselected|xfailed)\b", re.M)

# name, group, how it reports, file
SUITES = [
    ("search", "quick", "unittest", "tools/tests/test_find.py"),
    ("uptimes", "quick", "unittest", "tools/tests/test_uptimes.py"),
    ("enablers with payoffs", "quick", "unittest", "tools/tests/test_packages.py"),
    ("blind jobs", "quick", "unittest", "tools/tests/test_blind.py"),
    ("table model", "quick", "unittest", "tools/tests/test_table_model.py"),
    ("gem pages", "quick", "unittest", "tools/tests/test_gem_page.py"),
    ("layers", "quick", "unittest", "tools/tests/test_layers.py"),
    ("version check", "quick", "unittest", "tools/tests/test_toolkit.py"),
    ("commands page", "quick", "unittest", "tools/tests/test_commands.py"),
    ("memory notes", "quick", "unittest", "tools/tests/test_notes_check.py"),
    ("tool gaps", "quick", "unittest", "tools/tests/test_gaps.py"),
    ("deep dives", "quick", "unittest", "tools/tests/test_deep_dive.py"),
    ("prompts and rules by step", "quick", "unittest", "tools/tests/test_job_guide.py"),
    ("skill facts", "quick", "unittest", "tools/tests/test_skill_brief.py"),
    ("step timer", "quick", "unittest", "tools/tests/test_metrics.py"),
    ("private log", "quick", "unittest", "tools/tests/test_runlog.py"),
    ("receipts", "quick", "unittest", "tools/tests/test_receipt.py"),
    ("modifier differences", "quick", "unittest", "tools/tests/test_modifier_diff.py"),
    ("approvals", "quick", "unittest", "tools/tests/test_approvals.py"),
    ("item legality", "quick", "unittest", "tools/tests/test_affix_check.py"),
    ("listings", "quick", "unittest", "tools/tests/test_listings.py"),
    ("item value", "quick", "unittest", "tools/tests/test_item_value.py"),
    ("trade links", "quick", "unittest", "tools/tests/test_trade_link.py"),
    ("price check pack", "quick", "unittest", "tools/tests/test_price_page.py"),
    ("sold items", "quick", "unittest", "tools/tests/test_sold.py"),
    ("another AI model", "quick", "unittest", "tools/tests/test_try_model.py"),
    ("exchange feed", "quick", "unittest", "tools/tests/test_exchange_feed.py"),
    ("currency flips", "quick", "unittest", "tools/tests/test_flips.py"),
    ("trade service", "quick", "unittest", "tools/tests/test_trade.py"),
    ("trade browser", "browser", "unittest", "tools/tests/test_trade_browser.py"),
    ("listing add-on", "browser", "unittest", "tools/tests/test_listing_addon.py"),
    ("browsed listings", "quick", "unittest", "tools/tests/test_browsed.py"),
    ("own listings page", "browser", "lines", "projects/my-listings/tests/test_my_listings_page.py"),
    ("builds view", "browser", "lines", "projects/builds-page/tests/test_builds_view.py"),
    ("atlas tab", "browser", "lines", "projects/atlas-trees/tests/test_atlas_trees_page.py"),
    ("campaign tab", "browser", "lines", "projects/campaign-stash/tests/test_campaign_page.py"),
    ("gear tab", "browser", "lines", "projects/gear-page/tests/test_gear_page.py"),
    ("price check tab", "browser", "lines", "projects/price-check/tests/test_prices_page.py"),
    ("money tab", "browser", "lines", "projects/money-report/tests/test_money_page.py"),
    ("wombgifts tab", "browser", "lines", "projects/wombgift-planner/tests/test_wombgift_planner.py"),
    ("database section", "browser", "lines", "projects/database-viewer/tests/test_database_viewer.py"),
    ("companion app", "browser", "lines", "projects/app/tests/test_app_page.py"),
    ("item recorder", "browser", "lines", "projects/test-lab/tests/test_recorder_page.py"),
    ("upgrade ranking", "quick", "unittest", "tools/tests/test_ledger_value.py"),
    ("first-run setup", "quick", "unittest", "tools/tests/test_setup.py"),
    ("data commands", "quick", "unittest", "tools/tests/test_get.py"),
    ("game database", "quick", "unittest", "tools/tests/test_db.py"),
    ("records database", "quick", "unittest", "tools/tests/test_records.py"),
    ("keys to bases and modifiers", "quick", "unittest", "tools/tests/test_item_links.py"),
    ("asking prices", "quick", "unittest", "tools/tests/test_asking_prices.py"),
    ("shopping list", "quick", "unittest", "tools/tests/test_shopping_list.py"),
    ("price of a whole set", "quick", "unittest", "tools/tests/test_set_price.py"),
    ("database page", "quick", "unittest", "tools/tests/test_database_page.py"),
    ("job watch", "quick", "unittest", "tools/tests/test_job_watch.py"),
    ("private data check", "quick", "unittest", "tools/tests/test_private_check.py"),
    ("empty copy", "quick", "unittest", "tools/tests/test_fresh_copy.py"),
    ("craft planner page", "browser", "lines", "projects/craft-planner/tests/test_craft_planner_page.py"),
    ("craft rules", "quick", "unittest", "tools/tests/test_craft_rules.py"),
    ("craft routes", "quick", "unittest", "tools/tests/test_craft.py"),
    ("money route", "quick", "unittest", "tools/tests/test_money_route.py"),
    ("route finder data", "quick", "unittest", "tools/tests/test_craft_sim.py"),
    ("two accounts", "quick", "unittest", "tools/tests/test_accounts.py"),
    ("owned gear", "quick", "unittest", "tools/tests/test_owned.py"),
    ("owned set", "quick", "unittest", "tools/tests/test_owned_set.py"),
    ("own characters", "quick", "unittest", "tools/tests/test_characters.py"),
    ("own listings", "quick", "unittest", "tools/tests/test_my_listings.py"),
    ("build stages", "quick", "unittest", "tools/tests/test_build_stages.py"),
    ("affinities", "quick", "unittest", "tools/tests/test_affinities.py"),
    ("hideout decorations", "quick", "unittest", "tools/tests/test_decorations.py"),
    ("hideout layouts", "quick", "unittest", "tools/tests/test_hideout.py"),
    ("atlas trees", "quick", "unittest", "tools/tests/test_atlas_trees.py"),
    ("Path of Building tables", "quick", "unittest", "tools/tests/test_pob_facts.py"),
    ("passive tree points", "quick", "unittest", "tools/tests/test_tree_path.py"),
    ("review checks", "quick", "unittest", "tools/tests/test_review_checks.py"),
    ("resistance runes", "quick", "unittest", "tools/tests/test_res_runes.py"),
    ("unique jewels", "quick", "unittest", "tools/tests/test_unique_jewels.py"),
    ("Time-Lost jewels", "quick", "unittest", "tools/tests/test_time_lost.py"),
    ("small passives", "quick", "unittest", "tools/tests/test_small_passives.py"),
    ("build places", "quick", "unittest", "tools/tests/test_build_place.py"),
    ("levelling trees", "quick", "unittest", "tools/tests/test_levelling_tree.py"),
    ("campaign stash", "quick", "unittest", "tools/tests/test_campaign_kit.py"),
    ("loot filter", "quick", "unittest", "tools/tests/test_loot_filter.py"),
    ("wombgift data", "quick", "unittest", "tools/tests/test_wombgifts.py"),
    ("last reader", "quick", "unittest", "tools/tests/test_last_read.py"),
    ("text numbers", "quick", "unittest", "tools/tests/test_text_numbers.py"),
    ("review causes", "quick", "unittest", "tools/tests/test_review_causes.py"),
    ("fair comparisons", "quick", "unittest", "tools/tests/test_fair_compare.py"),
    ("time and effort", "quick", "unittest", "tools/tests/test_effort_review.py"),
    ("questions tab", "quick", "unittest", "tools/tests/test_owner_questions.py"),
    ("app menu", "quick", "unittest", "tools/tests/test_app_menu.py"),
    ("tests tab", "quick", "unittest", "tools/tests/test_owner_tests.py"),
    ("money report", "quick", "unittest", "tools/tests/test_money.py"),
    ("price error", "quick", "unittest", "tools/tests/test_price_error.py"),
    ("top gear", "quick", "unittest", "tools/tests/test_top_gear.py"),
    ("small wrong answers", "quick", "unittest", "tools/tests/test_wrong_answers.py"),
    ("0.5 comparison pin", "quick", "unittest", "tools/tests/test_pob_sync.py"),
    ("passive tree picture", "quick", "unittest", "tools/tests/test_tree_picture.py"),
    ("blind picks", "quick", "unittest", "tools/tests/test_blind_pick.py"),
    ("passive tree pages", "quick", "unittest", "tools/tests/test_tree_pages.py"),
    ("uniques", "quick", "unittest", "tools/tests/test_uniques.py"),
    ("monsters", "quick", "unittest", "tools/tests/test_monsters.py"),
    ("stonefist gloves", "quick", "unittest", "tools/tests/test_stonefist.py"),
    ("gem parts", "quick", "unittest", "tools/tests/test_gem_parts.py"),
    ("gem names", "quick", "unittest", "tools/tests/test_gem_names.py"),
    ("ladder snapshots", "quick", "unittest", "tools/tests/test_ladder.py"),
    ("dataset sources", "quick", "unittest", "tools/tests/test_datasets.py"),
    ("fight simulation", "quick", "unittest", "tools/tests/test_fights.py"),
    ("burns that compound", "quick", "unittest", "tools/tests/test_held_burns.py"),
    ("pack clearing", "quick", "unittest", "tools/tests/test_pack_clear.py"),
    ("boss and mana fight", "quick", "unittest", "tools/tests/test_juice_boss.py"),
    ("idea scores", "quick", "unittest", "tools/tests/test_idea_score.py"),
    ("fail fast", "quick", "unittest", "tools/tests/test_fail_fast.py"),
    ("skill facts from PoB", "pob", "unittest", "tools/tests/test_skill_brief_pob.py"),
    ("made gear", "pob", "unittest", "tools/tests/test_make_gear.py"),
    ("gear search", "pob", "unittest", "tools/tests/test_gear_search.py"),
    ("gear tuning", "pob", "unittest", "tools/tests/test_gear_tune.py"),
    ("formulas", "quick", "unittest", "tools/tests/test_formula.py"),
    ("search aims", "quick", "unittest", "tools/tests/test_aims.py"),
    ("trees per weapon set", "pob", "unittest", "tools/tests/test_tree_sets.py"),
    ("average over a fight", "pob", "unittest", "tools/tests/test_fight_average.py"),
    ("rerun the final check", "quick", "unittest", "tools/tests/test_recheck.py"),
    ("travel speed", "pob", "unittest", "tools/tests/test_map_speed.py"),
    ("map times", "quick", "unittest", "tools/tests/test_map_times.py"),
    ("bone reveals", "quick", "unittest", "tools/tests/test_reveals.py"),
    ("boss kills", "quick", "unittest", "tools/tests/test_boss_kills.py"),
    ("outcomes", "quick", "unittest", "tools/tests/test_outcomes.py"),
    ("whole crafts", "quick", "unittest", "tools/tests/test_whole_crafts.py"),
    ("crafting rolls", "quick", "unittest", "tools/tests/test_rolls.py"),
    ("screen reader", "quick", "unittest", "tools/tests/test_screen_reader.py"),
    ("upgrades", "pob", "unittest", "tools/tests/test_upgrades.py"),
    ("listed set", "quick", "unittest", "tools/tests/test_listed_set.py"),
    ("spirit setups", "pob", "unittest", "tools/tests/test_spirit_setups.py"),
    ("landing pages", "quick", "unittest", "tools/tests/test_land.py"),
    ("prices", "quick", "unittest", "tools/tests/test_prices.py"),
    ("gem fit", "quick", "unittest", "tools/tests/test_gem_fit.py"),
    ("typed lines", "quick", "unittest", "tools/tests/test_sources.py"),
    ("evidence labels", "quick", "unittest", "tools/tests/test_known_by.py"),
    ("build page", "quick", "unittest", "tools/tests/test_build_view.py"),
    ("builds page data", "quick", "unittest", "tools/tests/test_build_data.py"),
    ("saved builds", "quick", "unittest", "tools/tests/test_saved_builds.py"),
    ("passive tree art", "quick", "unittest", "tools/tests/test_tree_art.py"),
    ("page reviews", "quick", "unittest", "tools/tests/test_review_page.py"),
    ("rerun builds", "quick", "unittest", "tools/tests/test_rerun_builds.py"),
    ("saved results after a patch", "quick", "unittest", "tools/tests/test_weights_carry.py"),
    ("what a patch touches", "quick", "unittest", "tools/tests/test_patch_effects.py"),
    ("test runner", "quick", "unittest", "tools/tests/test_run.py"),
    *((f"agent tools: {part}", "quick", "unittest", f"harness/tests/test_{part}.py") for part in (
        "core", "contract", "market", "builds", "verdicts", "item_mods", "knowledge", "items", "ingame_tests", "crafts", "asking", "worn_gear", "mcp", "review")),
    ("test-lab test files", "quick", "files", "projects/test-lab/tests/test_pool.py"),
    ("test-lab", "video", "lines", "projects/test-lab/tests/test_testlab.py"),
    ("sprint timing", "video", "pytest", "projects/test-lab/tests/test_sprint_speed.py"),
    ("blink timing", "video", "pytest", "projects/test-lab/tests/test_blink_rate.py"),
    ("burst meter", "video", "lines", "projects/burst-meter/tests/test_synthetic.py"),
    ("example builds are legal", "pob", "unittest", "tools/tests/test_examples.py"),
    ("PoB numbers", "pob", "unittest", "tools/tests/test_pob.py"),
    ("in-game file", "pob", "unittest", "tools/tests/test_ingame_build.py"),
    ("build from a plan", "pob", "unittest", "tools/tests/test_make_build.py"),
    ("quick skill test", "pob", "unittest", "tools/tests/test_skill_test.py"),
    ("quick build", "pob", "unittest", "tools/tests/test_quick_build.py"),
    ("one build check", "pob", "unittest", "tools/tests/test_build_check.py"),
    ("mechanics and supports", "pob", "unittest", "tools/tests/test_mechanic.py"),
    ("the limits and what breaks them", "pob", "unittest", "tools/tests/test_limits.py"),
    ("the engine of a skill", "pob", "unittest", "tools/tests/test_engine.py"),
    ("the engine put in", "pob", "unittest", "tools/tests/test_engine_in.py"),
    ("the pieces of an engine", "pob", "unittest", "tools/tests/test_engine_pieces.py"),
    ("combinations by event", "pob", "unittest", "tools/tests/test_event_pairs.py"),
    ("ailments", "pob", "unittest", "tools/tests/test_ailments.py"),
    ("fight simulation on a build", "pob", "unittest", "tools/tests/test_fights_pob.py"),
    ("charge budget", "pob", "unittest", "tools/tests/test_charge_budget.py"),
    ("where numbers come from", "pob", "unittest", "tools/tests/test_build_numbers.py"),
    ("build settings and share codes", "pob", "unittest", "tools/tests/test_build_settings.py"),
    ("tree search", "pob", "unittest", "tools/tests/test_tree_search.py"),
    ("agent tools: live builds", "pob", "unittest", "harness/tests/test_live_builds.py"),
    ("agent tools: real builds", "local", "unittest", "harness/tests/test_real_builds.py"),
    ("agent tools: MCP client", "local", "unittest", "harness/tests/test_mcp_client.py"),
]


def judge(kind: str, code: int, out: str) -> tuple[int, str]:
    """How many tests ran, and what is wrong ("" when the suite passed)."""
    found = re.findall(COUNTS[kind], out, re.M)
    ran = len(found) if kind == "lines" else int(found[-1]) if found else 0
    if code:
        return ran, f"exit code {code}"
    skip = SKIPPED.search(out)
    if skip:
        return ran, f"skipped tests: {skip[0].strip()}"
    return ran, "" if ran else "ran no tests"


def run(suite: tuple[str, str, str, str]) -> tuple[int, str, str, float]:
    _, _, kind, path = suite
    cmd = [sys.executable, *(["-m", "pytest", "-q"] if kind == "pytest" else []), path]
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as empty:        # no open job: a blind one hides pages that tests look for
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "POE2_LOG": "0", "POE2_VERSION_CHECK": "0", "POE2_TURN": "off", "POE2_POB_SETUP": "0",
               "POE2_JOB_FILE": str(Path(empty) / "job.json")}
        done = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
    return *judge(kind, done.returncode, done.stdout), done.stdout, time.monotonic() - start


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("group", nargs="?", default="quick", choices=["quick", "video", "browser", "pob", "local", "all"])
    ap.add_argument("--list", action="store_true", help="print the suites and stop")
    ap.add_argument("--all-data", action="store_true", help="leave no test out for missing data")
    ap.add_argument("--suite", action="append", default=[], metavar="NAME", help="only this suite; can be given more than once")
    args = ap.parse_args(argv)
    if unknown := set(args.suite) - {s[0] for s in SUITES}:
        ap.error(f"no suite called {', '.join(sorted(unknown))}; --list shows them")
    if args.all_data:
        os.environ["POE2_ALL_TESTS"] = "1"
    if args.list:
        for name, group, _, path in SUITES:
            print(f"{group:6} {name:26} {path}")
        return 0
    todo = [s for s in SUITES if (s[0] in args.suite if args.suite else args.group in (s[1], "all"))]
    failed, left_out = 0, []
    with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
        for suite, (ran, wrong, out, secs) in zip(todo, pool.map(run, todo)):
            failed += bool(wrong)
            left_out += LEFT_OUT.findall(out)
            print(f"{'FAIL' if wrong else 'ok':4} {suite[0]:26} {ran:3} tests  {secs:5.1f} s" + (f"  {wrong}" if wrong else ""), flush=True)
            if wrong:
                print(out.rstrip() + "\n")
    if left_out:
        print(f"{len(left_out)} tests left out: this copy doesn't have the {', '.join(sorted({w for x in left_out for w in x.split(', ')}))} they need")
    print(f"{failed} of {len(todo)} suites failed" if failed else f"all {len(todo)} suites passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
