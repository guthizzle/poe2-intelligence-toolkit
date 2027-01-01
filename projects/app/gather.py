#!/usr/bin/env python3
"""Puts the app's files, from this folder and the folders of its views, in one place to publish or test.

    python projects/app/gather.py <folder> [--without crafts builds]

--without leaves a view out: the app then shows the page named in `stand_ins` of the private menu.json for it.
Prints one line per file: the name to publish it under and its path.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "tools"))
import paths  # noqa: E402

SHELL = ["app/page/index.html", "app/page/first.js", "app/page/hanken.woff2", "app/page/app.css", "app/page/saved.js", "app/page/app.js", "app/page/tests.js", "app/page/tests.css"]
VIEWS = {
    "crafts": ["my-listings/page/listing.js", "craft-planner/app/listings.js", "craft-planner/app/listings-view.js", "craft-planner/app/listings.css", "craft-planner/rules.js", "craft-planner/sim.js", "craft-planner/app/keys.js", "craft-planner/app/plan.js", "craft-planner/app/weapon.js", "craft-planner/app/lookup.js", "craft-planner/app/bench.js", "craft-planner/app/screens.js", "craft-planner/app/screens.css", "craft-planner/app/crafts.js", "craft-planner/app/crafts.css"],
    "builds": ["builds-page/page/tree.js", "builds-page/page/builds.js", "builds-page/page/builds.css"],
    "wombgifts": ["wombgift-planner/app/womb-engine.js", "wombgift-planner/app/womb-map.js", "wombgift-planner/app/womb.js", "wombgift-planner/app/womb.css"],
    "atlas": ["atlas-trees/app/atlas.js", "atlas-trees/app/atlas.css"],
    "campaign": ["campaign-stash/app/campaign.js", "campaign-stash/app/campaign.css"],
    "gear": ["gear-page/app/gear.js", "gear-page/app/gear.css"],
    "money": ["money-report/app/route.js", "money-report/app/money.js", "money-report/app/money.css"],
    "prices": ["price-check/app/prices.js", "price-check/app/prices-worker.js", "price-check/app/prices.css"],
    "record": ["test-lab/app/page/recorder.js", "test-lab/app/page/recorder.css"],
    "data": ["database-viewer/page/data.js", "database-viewer/page/data.css"],
}


def gather(folder: Path, without=()) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    left_out = [Path(f).name for v in without for f in VIEWS[v]]
    out = []
    for name in [*SHELL, *(f for v, files in VIEWS.items() if v not in without for f in files)]:
        out.append(Path(shutil.copy(ROOT / name, folder / Path(name).name)))
    if "record" not in without:  # the recorder itself, which the page puts on the owner's PC
        out.append(Path(shutil.copy(ROOT / "test-lab/app/TestPool.cs", folder / "recorder.txt")))
    # Art made from the game's files isn't in Git: a tool puts it in the private folder.
    for view, kept, wanted, tool in (("builds", "tree", "*_*", "tree_art.py"), ("atlas", "atlas", "*.*", "atlas_trees.py page, then art"), ("campaign", "campaign", "art/*.webp", "campaign_kit.py art")):
        if view in without:
            continue
        art = sorted((paths.private("app") / kept).glob(wanted))
        (folder / kept).mkdir(exist_ok=True)
        out += [Path(shutil.copy(f, folder / kept / f.name)) for f in art]
        if not art:
            print(f"note: no art for {view} here, so it stays without pictures: python tools/{tool}", file=sys.stderr)
    if "prices" not in without:   # Python for the browser, which runs the estimate
        import price_page
        kept = paths.private("app", "price-engine") / price_page.PYODIDE[0]
        (folder / "pyodide").mkdir(exist_ok=True)
        out += [Path(shutil.copy(kept / f, folder / "pyodide" / f)) for f in price_page.ENGINE if (kept / f).exists()]
        if not (kept / price_page.ENGINE[0]).exists():
            print("note: no Python for the browser here, so Price check can't price: python tools/price_page.py", file=sys.stderr)
    page = folder / "index.html"
    text = page.read_text(encoding="utf-8")
    if "record" not in without and not re.search(r'id="claude-artifacts-manifest">[^<]*"full-access"', text):
        sys.exit('index.html lost its claude-artifacts-manifest line with "full-access": without it the installed app can never ask for access, and the recorder fails')
    for name in left_out:
        text = text.replace(f'<script src="{name}"></script>', "").replace(f'<link rel="stylesheet" href="{name}">', "")
    page.write_text(text, encoding="utf-8")
    return out


if __name__ == "__main__":
    import toolkit
    with toolkit.logged():
        p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        p.add_argument("folder", type=Path)
        p.add_argument("--without", nargs="*", default=[], choices=sorted(VIEWS))
        a = p.parse_args()
        for f in gather(a.folder, a.without):
            print(f.relative_to(a.folder).as_posix(), f.resolve())
