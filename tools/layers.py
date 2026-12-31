#!/usr/bin/env python3
"""Keeps storage, logic and the tools apart: which functions open a data file themselves, and which tools import each other in a circle.

  python tools/layers.py           what goes around the storage (tools/db.py, tools/records.py) today, and the circles
  python tools/layers.py found     every function that opens a data file, one a line, as AROUND in this file needs it

tools/check.py refuses a new one of either. Read facts with db.rows, db.where or db.game(), and what was saved with records.rows or records.connect.
A function that must open a file (it fills the tables, or reads something no table should hold) goes in FINE with the reason.
It sees a read in the function that names the folder, or that uses a constant of the file that does. A path handed in from elsewhere it doesn't see.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
READS = {"read_text", "read_bytes", "open", "read_all", "texts", "jsonl"}
STORAGE = re.compile(r"^data/|^data$|^research/raw")
FOLDERS = {"private", "data_dir", "ledger"}         # what tools/paths.py calls to reach the private folder
ENGINE = {"POB", "DEFAULT_SRC"}                     # Path of Building's own source files
# The storage itself, and what fills it: these read files because that is their job.
FILLS = {"db", "records", "record_keys", "datasets", "setup_toolkit", "get", "client_tables", "monsters", "gem_catalogue", "wombgift_tables", "atlas_trees", "browsed",
         "check", "layers", "land", "review_page", "trade_store", "runlog", "paths", "receipt", "pob_sync", "private_check"}


def parsed(root: Path) -> dict[str, ast.Module]:
    files = [*(root / "tools").glob("*.py"), *(root / "harness").rglob("*.py")]
    return {f.relative_to(root).as_posix(): ast.parse(f.read_text(encoding="utf-8")) for f in sorted(files) if "tests" not in f.parts}


def names_storage(node: ast.AST, constants: set[str]) -> bool:
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and STORAGE.match(n.value):
            return True
        word = n.attr if isinstance(n, ast.Attribute) else n.id if isinstance(n, ast.Name) else ""
        if word in FOLDERS and isinstance(n, ast.Attribute) or word in ENGINE or isinstance(n, ast.Name) and word in constants:
            return True
    return False


def around(trees: dict[str, ast.Module]) -> set[str]:
    """"<file>:<function>" for each function outside the storage that opens a data file itself."""
    out = set()
    for file, tree in trees.items():
        stem = Path(file).stem
        if stem in FILLS or stem.endswith(("_build", "_capture")):
            continue
        constants: set[str] = set()
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value and names_storage(node.value, constants):
                constants |= {n.id for t in (node.targets if isinstance(node, ast.Assign) else [node.target]) for n in ast.walk(t) if isinstance(n, ast.Name)}
        holders = [(f"{c.name}.", c.body) for c in tree.body if isinstance(c, ast.ClassDef)] + [("", tree.body)]
        for prefix, body in holders:
            for f in body:
                if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                calls = {n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id for n in ast.walk(f)
                         if isinstance(n, ast.Call) and isinstance(n.func, (ast.Attribute, ast.Name))}
                if calls & READS and names_storage(f, constants):
                    out.add(f"{file}:{prefix}{f.name}")
    return out


def imported(tree: ast.Module) -> ast.Module:
    """A file without what only runs when it is the command: another tool that imports it never gets there."""
    return ast.Module([n for n in tree.body if not (isinstance(n, ast.If) and "__main__" in ast.unparse(n.test))], [])


def circles(trees: dict[str, ast.Module]) -> list[tuple[str, ...]]:
    """Groups of tools that all import each other, directly or through others, the largest first. Imports inside functions count, those of the command's own last lines don't."""
    tools = {Path(f).stem: imported(t) for f, t in trees.items() if f.startswith("tools/")}
    to = {name: {x.split(".")[0] for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
                 for x in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""])} & set(tools) - {name} for name, tree in tools.items()}

    def reach(start: str) -> set[str]:
        seen, todo = set(), [start]
        while todo:
            new = to[todo.pop()] - seen
            seen |= new
            todo += new
        return seen
    far = {name: reach(name) for name in tools}
    return sorted({tuple(sorted(b for b in r if name in far[b])) for name, r in far.items() if name in r}, key=lambda c: (-len(c), c))


def problems(root: Path = ROOT) -> list[tuple[str, str]]:
    """(file, what is wrong) for what tools/check.py refuses."""
    trees = parsed(root)
    found, sizes = around(trees), [len(c) for c in circles(trees)]
    out = [(x.split(":")[0], f"{x.split(':')[1]}() opens a data file itself: read it through tools/db.py or tools/records.py (tools/layers.py says how)") for x in sorted(found - AROUND - set(FINE))]
    out += [("tools/layers.py", f"{x} no longer opens a data file: take it off the list") for x in sorted((AROUND | set(FINE)) - found)]
    if sum(sizes) > sum(CIRCLES) or sizes and sizes[0] > max(CIRCLES, default=0):
        out.append(("tools/layers.py", f"tools import each other in circles of {sizes}, and {list(CIRCLES)} was the most: move what both need into a file below them"))
    elif sizes != list(CIRCLES):
        out.append(("tools/layers.py", f"the circles of imports shrank to {sizes}: write that in CIRCLES, so they can't grow back"))
    return out


def main() -> int:
    trees = parsed(ROOT)
    found = around(trees)
    if sys.argv[1:] == ["found"]:
        print("\n".join(sorted(found - set(FINE))))
        return 0
    if sys.argv[1:]:
        print(__doc__)
        return 2
    print(f"{len(found - set(FINE))} functions open a data file themselves, {len(FINE)} more with a reason. Tools that import each other in a circle: "
          f"{', '.join(str(len(c)) for c in circles(trees)) or 'none'}")
    return 0


# May only shrink: a tool that is changed to read a table comes off.
AROUND: set[str] = {f"{file}:{name}" for file, functions in {
    "harness/components/builds.py": "gallery",
    "harness/components/item_mods.py": "sources_for",
    "harness/components/items.py": "filter_uniques pick short_tables",
    "tools/affix_check.py": "unique_jewel_sockets",
    "tools/build_view.py": "support_lines",
    "tools/campaign_kit.py": "Known.gem_text rows",
    "tools/charge_budget.py": "added",
    "tools/craft.py": "base_lines cmd_by_hand cmd_vaal holds saved_counts",
    "tools/craft_links.py": "category picks",
    "tools/craft_page.py": "blocks costs tiers",
    "tools/craft_rules.py": "adds clears essences essences_known opened",
    "tools/craft_sim.py": "game_version pool_file socketables",
    "tools/craft_targets.py": "best",
    "tools/exchange_feed.py": "sold_in",
    "tools/find.py": "data_records dataset_version filter_uniques hint node_summary node_text",
    "tools/flips.py": "fees load",
    "tools/gear_search.py": "socketables sockets",
    "tools/gem_fit.py": "_classes _pages _texts",
    "tools/loot_filter.py": "bases",
    "tools/mana_fight.py": "flask_of runs_itself",
    "tools/mana_fix.py": "support_gems",
    "tools/mods.py": "find_pool",
    "tools/obtainable.py": "ascendancies fed_by gem_ids limited_runes pool shared_runes tree unique_lines",
    "tools/owned.py": "marks worn",
    "tools/patch_effects.py": "known",
    "tools/prices.py": "base_names",
    "tools/rerun_builds.py": "main",
    "tools/route_finder.py": "Finder.__init__",
    "tools/shopping_list.py": "timeline",
    "tools/skill_brief.py": "in_pob ladder uncounted",
    "tools/skill_test.py": "gem_level_at gem_text",
    "tools/sources.py": "_named_ids _things",
    "tools/support_check.py": "lineage_levels",
    "tools/task.py": "times",
    "tools/top_gear.py": "searches targets",
    "tools/trade_link.py": "build default_league main unique_rolls",
    "tools/tree_path.py": "load_all",
    "tools/tree_weights.py": "read_ledger",
    "tools/wearers.py": "load",
    "tools/wombgifts.py": "page_data",
}.items() for name in functions.split()}
FINE: dict[str, str] = {
    "harness/components/fights.py:file_of": "the build itself is a file",
    "tools/accounts.py:second": "takes in a file of an older version once",
    "tools/build_data.py:refresh": "writes a page's file and compares it with the one there",
    "tools/build_view.py:read_file": "a result it worked out itself, with a fingerprint of what it was made from",
    "tools/builds.py:keep": "Path of Building as the calculator: the pin and its settings",
    "tools/craft_market.py:once": "a result it worked out itself, with a fingerprint of what it was made from",
    "tools/item_value.py:learned": "a result it worked out itself, with a fingerprint of what it was made from",
    "tools/item_value.py:line_worth": "a result it worked out itself, with a fingerprint of what it was made from",
    "tools/last_read.py:cmd_pack": "reads a file somebody hands to it",
    "tools/modifier_diff.py:main": "compares or carries over raw game files, before the tables are built",
    "tools/owned.py:add": "reads a file somebody hands to it",
    "tools/patch_effects.py:kept": "a method page, which is text",
    "tools/patch_effects.py:main": "reads a file somebody hands to it",
    "tools/pob_headless.py:setup": "Path of Building as the calculator: the pin and its settings",
    "tools/poe2db_gems.py:wanted": "compares or carries over raw game files, before the tables are built",
    "tools/price_page.py:engine": "writes a page's file and compares it with the one there",
    "tools/price_page.py:write": "writes a page's file and compares it with the one there",
    "tools/prices_refresh.py:refresh": "compares or carries over raw game files, before the tables are built",
    "tools/screen_reader.py:Reader.__init__": "settings and locks of this computer",
    "tools/screen_reader.py:only_one": "settings and locks of this computer",
    "tools/shopping_list.py:Planner.__init__": "the build itself is a file",
    "tools/task.py:start": "settings and locks of this computer",
    "tools/top_gear.py:cmd_add": "reads a file somebody hands to it",
    "tools/trade_paths.py:scan": "reads code, not data",
    "tools/tree_diff.py:main": "compares or carries over raw game files, before the tables are built",
    "tools/try_out.py:buff_lines": "Path of Building as the calculator: the pin and its settings",
    "tools/weights_carry.py:main": "compares or carries over raw game files, before the tables are built",
}
CIRCLES = (62, 21, 7, 2)   # how many tools each circle of imports holds

if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
