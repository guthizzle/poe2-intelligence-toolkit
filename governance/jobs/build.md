# Build jobs: new builds, trees, gear, supports, reviews

## Tools, and what each can't do

Run each as `python tools/<tool> ...`.

| Tool | For | Can't |
|---|---|---|
| `quick_build.py draft "<skill>"`, then `search`, `files` | **Start here for one loadout**: draft, `try_out.py`, search (`--quick` to compare). Repair its list only | Has no ideas: add yours first. No stages |
| `make_build.py plan.json -o <build.xml>` (`--example`, `--from <build.xml> --short`) | All stages from one short plan, the `.build` file; a changed copy | Chooses nothing. Not checked |
| `skill_test.py "<skill>"` | First look, before you pitch or drop a skill. `skill_brief.py`: its facts | A start, never a verdict. Quote it with the line it prints |
| `gear_search.py <build.xml> --loadout "<name>" -o <new.xml>` | All gear from nothing, 2 minutes. `--life 12000`: a goal. Level 90+: one ring and Kalandra's Touch; `--two-rings` for budget, league start | No prices. `--keep` slots whose job PoB doesn't show |
| `gear_tune.py <build.xml> --loadout "<name>" -o <new.xml>` | **Improve worn gear**, supports: your `--goal`, `--hold "speed <= 2"`. Not your own script | Same rolls. No new bases |
| `map_speed.py <build.xml>` | Travel speed | Blink, Rending Dash |
| `owned.py list` | **Gear they own: free** | Sync: P-gear-page |
| `characters.py list` | **The player's character** | Needs a browser |
| `upgrades.py <build.xml> --loadout "<name>"` | What to improve next, priced; `--budget 20` | Same limits; no gems or passives |
| `try_out.py <build.xml> --loadout "<name>" "gem: A > B" "item: Belt = Headhunter" ...` | Ideas side by side | Not if a support works |
| `blind_pick.py`; `situations.py` | **Last choice between whole trees, gear sets, builds**; gains lost standing still, at 5 m | Not single swaps |
| `--average <rule.py>` on `search`, gear, tree and `try_out.py` (`fight_average.py`) | **Damage that builds up or has gaps**: ranks by the fight, not the peak | The rule is your model: say so |
| `tree_weights.py optimise <build.xml> --loadout "<name>"` | The best tree and its picture, from its own or `--from-nothing` (`--points`) | Keeps resistances, Spirit, gear needs, mana, 90% of life (`--life-goal N`). Read "kept", "given back", "TAKEN", "not taken" (`--allow`). `--value`, `--also move=1`, `--skill`, `--bolts`, `--on`, `--ban` |
| `tree_weights.py stages <build.xml>` | All stages, only adding. `--best-at`, `--points 13,26,...` | Same. `--free-res`: campaign |
| `tree_weights.py supports <build.xml> --loadout "<name>"` | Every support, every slot | One swap at a time, one target. Judge the old one first |
| `tree_path.py node\|swap\|list`, `tree_picture.py` | Points; picture | Not worth |
| `build_numbers.py why\|slots\|compare\|table <build.xml>` | A number's sources; what items add; your numbers for all loadouts, skills | PoB only |
| `build_settings.py`, `share_code.py` | PoB settings; unread lines; share codes | `unread` skips gems |
| `Pob` in `tools/pob_headless.py` (`load`, `loadout`, `eval`, `swap`, `watch`) | Anything else | PoB only |
| `mana_fix.py <build.xml> --loadout "<name>"` | Mana fixes from gear, flasks, jewels | Never supports. Toads, charge spenders: `mana_fight.py` |
| `juice_boss.py ttk --pob <build.xml> --loadout "<name>" --element <type>` | Kill time and survival on a juiced boss | A ceiling |
| `mana_fight.py`, `charge_budget.py <build.xml>` | Mana over a giga boss fight; charges found and spent | Need `<build file>.fight.json` |
| `obtainable.py <build.xml>`, or `--allowed supports\|skills\|uniques\|bases\|notables` | Proof it exists in 1.0 | UNCONFIRMED: no data, so decide yourself |
| `mechanic.py "Frenzy Charge"`, `support_check.py --fits "<skill>"` | What gains, spends, scales it; what fits | Not their worth |
| `find.py --node "<passive>"`, `--uniques --new --for "<build>"` | A passive's past results; uniques that fit | Never open `ledgers/pob-deltas.jsonl` itself |
| `build_check.py <build.xml> [--loadout "<name>"]` | Its faults | Judge its warnings; a kept fault needs a reason in `<build file>.reasons.json`, naming what gives a line you typed into PoB (`gem/sunder`). Unproven: say CONDITIONAL, as the receipt does |
| `affix_check.py`, `support_check.py`, `levelling_tree.py`, `build_order_check.py` | Legal items; idle supports; stages; planner order | Not its worth |
| `ingame_build.py` | The in-game file | Shows no jewels |
| `shopping_list.py`, `build_view.py`; `campaign_kit.py` | Links, page, stash | Kit: no receipt; rest: one, or `--unchecked` |

`finish` runs the checks. Nothing to finish: `task.py stop "<why>"`.

## Rules

- **Before pitching:** run `event_pairs.py`, answer every past verdict `start` printed. Start a new build from its template in
  `ledgers/archetypes/` and that type's post-mortems. For a review or change, follow
  `research/curated/build-craft/review-checklist.md`: every gem has a job, judge supports by that job and not by
  single-target DPS, add before replacing, and never drop a gem without saying what now does its work.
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
  Life, mana (giga boss), numbers and passives never need a flask pressed. Lavianga's isn't.
- **Files:** never edit the player's own file or make one per variant. One "`<build>` - dev" copy holds every
  variant as a named loadout.
- **A helper agent** only in the background.
- **One in-game file per build**, first stage to finished version, no side variants. Keep a name already loaded.
- **Finished build:** the PoB dev file, its `.build` file, shopping list, and its entry in
  `build-gallery/gallery.json`, if there is one.

## Save what you learned (in the same turn)

`python tools/ledger.py add verdicts` for the player's verdict in their words; `add combos` for an interaction you checked,
**also one that failed**; `add predictions` for an in-game result against PoB's number; `add stat-prices` for a priced
upgrade. A build finished or dropped gets a post-mortem (`governance/templates/postmortem.md`) and improves its archetype.
