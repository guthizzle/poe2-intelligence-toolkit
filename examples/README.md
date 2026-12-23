# Example builds

Made-up builds for trying the tools on. They are not tested in game and not recommendations.

| File | What it is |
|---|---|
| [spark-sorceress.xml](spark-sorceress.xml) | Spark and Orb of Storms Sorceress, no ascendancy: campaign, maps and endgame loadouts, each tree adding to the one before, elemental resistances capped. Its mana does not last. |
| [lightning-arrow-deadeye.xml](lightning-arrow-deadeye.xml) | One endgame loadout with a bow: an attack with projectiles. Gear from `gear_search.py`, tree from `tree_weights.py optimise --from-nothing`. 4 of 8 ascendancy points. |
| [arsonist-infernalist.xml](arsonist-infernalist.xml) | One endgame loadout whose damage comes from minions. Made the same way, with no ascendancy points. |

`numbers.jsonl` holds what Path of Building said about them last time. After a new PoB version, a patch or a change to
`tools/pob/server.lua`, `python tools/rerun_builds.py` runs them again and lists every number that moved over 1%. It does the same
for your own builds, whose numbers stay in your private folder. Say in the pull request why a number moved, then keep the new ones
with `--save`.

```
python tools/obtainable.py examples/spark-sorceress.xml
python tools/affix_check.py examples/spark-sorceress.xml
python tools/support_check.py examples/spark-sorceress.xml
python tools/levelling_tree.py examples/spark-sorceress.xml
python tools/build_view.py examples/spark-sorceress.xml -o page.html --unchecked "the example build"
python tools/pob_headless.py stats examples/spark-sorceress.xml --loadout "Maps (lvl 80)"
```

The first four print OK. The last one needs `python tools/setup_toolkit.py --engine`.
