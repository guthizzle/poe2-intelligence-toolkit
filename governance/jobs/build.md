# Build jobs: new builds, trees, gear, supports, reviews

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/quick_build.py draft "<skill>"`, then `search`, `files` | **Start here for one loadout**: draft, round of `try_out.py`, search (`--quick` to compare). Repair only what its check lists | Has no ideas: yours go in before `search`. No stages |
| `python tools/make_build.py plan.json -o <build.xml>` (`--example`, `--from <build.xml> --short`) | All stages from one short plan, the `.build` file; a changed copy. Write no XML | Chooses nothing. Not checked |
| `python tools/skill_test.py "<skill>"` | First look, before you pitch or drop a skill. `skill_brief.py`: its facts | A start, never a verdict. Quote it with the line it prints |
| `python tools/gear_search.py <build.xml> --loadout "<name>" -o <new.xml>` | All gear, runes and anoint at once, 2 minutes. `--life 12000` for a goal. Level 90+: one ring and Kalandra's Touch; `--two-rings` for budget, league start | Middle rolls, no prices. `--keep` the slots whose job PoB doesn't show |
| `python tools/map_speed.py <build.xml>` | Travel speed | Blink, Rending Dash, running |
| `python tools/upgrades.py <build.xml> --loadout "<name>"` | What to improve next, priced; `--budget 20`: a 20 div plan | Same limits; no gems or passives |
| `python tools/try_out.py <build.xml> --loadout "<name>" "gem: A > B" "item: Belt = Headhunter" ...` | Ideas side by side | Not if a support works |
| `--average <rule.py>` on `search`, gear, tree and `try_out.py` (`fight_average.py`) | **Damage that builds up or has gaps**: ranks by the fight, not the peak | The rule is your model: say so |
| `python tools/tree_weights.py optimise <build.xml> --loadout "<name>"` | The best tree, from its own or `--from-nothing` (`--points`), in `--minutes 2` to 4 | Keeps resistances, Spirit, gear needs, mana, 90% of life. Read its "kept" and "given back" lines: PoB doesn't count all. `--value` for what it leaves out, `--bolts` for crossbows, `--on` for settings |
| `python tools/tree_weights.py stages <build.xml>` | All stages' trees, only adding | Same limits. Keeps each stage's gear |
| `python tools/tree_weights.py supports <build.xml> --loadout "<name>"` | Every support, every slot | One swap at a time, one target. Judge the old support's job first |
| `python tools/tree_path.py node\|swap\|list` | Cost in points | Not its worth |
| `python tools/build_numbers.py why\|slots\|compare <build.xml>` | A number's sources; what each item adds | PoB only |
| `python tools/build_settings.py`, `share_code.py` | PoB settings; unread lines; share codes | `unread` skips gems |
| `Pob` in `tools/pob_headless.py` (`load`, `loadout`, `eval`, `swap`) | Anything else | PoB only |
| `python tools/mana_fix.py <build.xml> --loadout "<name>"` | Mana fixes from gear, flasks, jewels | Never supports. Toads, charge spenders: `mana_fight.py` |
| `python tools/juice_boss.py ttk --pob <build.xml> --loadout "<name>" --element <type>` | Kill time and survival on a juiced boss | A ceiling |
| `python tools/mana_fight.py`, `charge_budget.py <build.xml>` | Mana over a giga boss fight; charges found and spent | Need `<build file>.fight.json` |
| `python tools/obtainable.py <build.xml>`, or `--allowed supports\|skills\|uniques\|bases\|notables` | Proof it exists in 1.0 | UNCONFIRMED: no data, so decide yourself |
| `python tools/mechanic.py "Frenzy Charge"`, `support_check.py --fits "<skill>"` | What gains, spends or scales it; every support that fits a skill | Not their worth |
| `python tools/event_pairs.py "<event>"`, `--for "<piece>"`, `--uncapped` | New combinations: what makes an event happen fast, beside what goes off on it | Reads words only: no proof that they work together or are strong |
| `python tools/find.py --node "<passive>"`, `--uniques --new --for "<build>"` | A passive's past results; uniques that fit | Never open `ledgers/pob-deltas.jsonl` itself |
| `python tools/build_check.py <build.xml> [--loadout "<name>"]` | All a build's faults | Judge its warnings; a kept fault needs a reason in `<build file>.reasons.json`, naming what gives a line you typed into PoB (`gem/sunder`). Unproven: say CONDITIONAL, as the receipt does |
| `python tools/affix_check.py`, `support_check.py`, `levelling_tree.py`, `build_order_check.py` | Legal items; idle supports; stages; planner order | Not its worth |
| `python tools/ingame_build.py` | The in-game file | Shows no jewels |
| `python tools/shopping_list.py`, `build_view.py` | Trade links, page | Need a receipt or `--unchecked "<why>"` |

`finish` runs the checks, then `build_data.py` (builds page).

## Rules

- **Before pitching:** answer every past verdict `start` printed. Start a new build from its template in
  `ledgers/archetypes/` and that type's post-mortems. For a review or change, follow
  `research/curated/build-craft/review-checklist.md`: every gem has a job, judge supports by that job and not by
  single-target DPS, add before replacing, and never drop a gem without saying what now does its work.
- **Build ideas start from events** (`event_pairs.py`), not from damage skills: pair what makes an event happen fast with what goes off
  on it without a cooldown. A weak skill, a downside or a hit on yourself can be the maker, so a past "too weak" doesn't rule it out.
- **PoB is a calculator, not proof** that something exists.
  Searches pick from `obtainable.py --allowed` and, for modifiers, the base's own pool (`tools/mods.py "<base>"`).
  Before quoting a number, apply `python tools/ledger.py corrections`.
- **Every loadout:** fire, cold and lightning resistance capped, always. At least 100% item rarity, ideally 150%. Endgame
  needs chaos resistance too, and mana that lasts a whole fight. Tick "Include in Full DPS" on every damage source the
  build really uses and nothing else, and report Full DPS.
- **No blocked supports**, and mana is never fixed by dropping a support (owner).
- **Bossing** is judged against the full-juice map boss, never PoB's boss preset (decision 0012).
- **Stages:** campaign acts 1-6, early maps, midgame, endgame, super high investment. Levelling trees only add, with at
  most one full respec, and take a mechanic only once the build can use it. Campaign gear is a twink set
  unless a league start was asked for.
- **Build feel:** say the mapping buttons of every loadout. `build_check.py` wants a reason for each beside the main skill.
  Life and mana should last the giga boss with no flask pressed; Lavianga's isn't pressed.
- **Files:** never edit the player's own file, and don't make a file per variant. One "`<build>` - dev" copy holds every
  variant as a named loadout; a new file is for a new build. Files go in the private `builds/`.
- **A helper agent** only in the background.
- **One in-game file per build**, first stage to finished version, no side variants. Keep a name already loaded.
- **Finished build:** the PoB dev file, its `.build` file, the shopping list, and its entry in the owner's
  `build-gallery/gallery.json`, if there is one.

## Save what you learned (in the same turn)

`python tools/ledger.py add verdicts` for the player's verdict in their words; `add combos` for an interaction you checked,
**also one that failed**; `add predictions` for an in-game result against PoB's number; `add stat-prices` for a priced
upgrade. A build finished or dropped gets a post-mortem (`governance/templates/postmortem.md`) and improves its archetype.
