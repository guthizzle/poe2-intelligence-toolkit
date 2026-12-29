# Build jobs: new builds, trees, gear, supports, reviews

## Tools, and what each can't do

Run each as `python tools/<tool> ...`, on one loadout with `--loadout "<name>"`.

| Tool | For | Can't |
|---|---|---|
| `builds.py list`, `show <build>` | **Every build made here**, numbers that hold. Save `status`, `withdraw`, `tested` | PoB only |
| `quick_build.py draft "<skill>"`, then `search`, `files` | **Start here for one loadout**: draft, `try_out.py`, search (`--quick` to compare). Repair its list only | Has no ideas: add yours first. No stages |
| `make_build.py plan.json -o <build.xml>` (`--example`, `--from <build.xml> --short`) | All stages from one plan, the `.build` file; a changed copy | Chooses nothing |
| `skill_test.py "<skill>"` | First look before you pitch or drop one. `skill_brief.py`: its facts | A start, no verdict |
| `gear_search.py <build.xml> -o <new.xml>` | All gear from nothing. Level 90+: one ring and Kalandra's Touch; `--two-rings`| No prices |
| `gear_tune.py <build.xml> -o <new.xml>` | **Improve worn gear**, supports, `--bases`, `--corruptions` | Same rolls |
| **Every search** (`aims.py`): `--keep "tree: Act 4"`, `--ban`, `--goal "dps * area"`, `--hold "move >= 1.3"` | Keep part, better the rest||
| `tree_sets.py <build.xml>` | Map, boss passives||
| `map_speed.py <build.xml>` | Travel speed | Blink, Rending Dash |
| `owned.py list` | **Gear they own: free** | Sync: P-gear-page |
| `characters.py list` | **Their character** | |
| `upgrades.py <build.xml>` | What to improve next; `--budget 20`; `--target`: a build, in order | No keystones, radius jewels |
| `spirit_setups.py <build.xml> --want "<aura>"` | What the Spirit fits, paid how | PoB only |
| `try_out.py <build.xml> "gem: A > B" ...` | Ideas side by side; `--apply` keeps one | Whether supports work |
| `blind_pick.py`; `situations.py` | **Final choice: trees, gear, builds**; standing still | Swaps |
| `fights.py play <build.xml>` | **What PoB can't count**: triggers, bleed, echoes, hits a cast. No own script | A model |
| `--average sim` on `search`, gear, tree, `try_out.py` | **Ranks by that fight** | Else a rule file (`fight_average.py`) |
| `tree_weights.py optimise <build.xml>` | The best tree and its picture, from its own or `--from-nothing` (`--points`) | Keeps resistances, Spirit, gear needs, mana, 90% of life. Read "kept","TAKEN", "not taken" (`--allow`). `--value`, `--skill`, `--bolts`, `--on` |
| `tree_weights.py stages <build.xml>` | All stages, only adding. `--best-at`, `--points 13,26,...` | Same. `--free-res`: campaign |
| `tree_weights.py supports <build.xml>` | Every support, every slot | One swap at a time. Judge the old one first |
| `tree_path.py` (`reach`: a radius jewel in every socket), `tree_picture.py` | Points; picture | Not worth |
| `build_numbers.py why\|slots\|compare\|table <build.xml>` | A number's sources; what items add; your numbers for all loadouts, skills | PoB only |
| `build_settings.py`, `share_code.py` | Settings; unread lines; codes | `unread` skips gems |
| `Pob` in `tools/pob_headless.py` (`load`, `loadout`, `eval`, `swap`, `watch`) | Anything else | PoB only |
| `mana_fix.py <build.xml>` | Mana fixes | Toads, charge spenders: `mana_fight.py` |
| `juice_boss.py ttk --pob <build.xml> --element <type>` | Juiced boss kill time, survival | A ceiling |
| `boss_kills.py show`, `gap` | **Real boss damage** | Only their fights |
| `mana_fight.py`, `charge_budget.py`, `ailments.py <build.xml>` | Mana, charges; ailments **both ways** | Plan: `fights.py plan` |
| `obtainable.py <build.xml>`, `"Comet"`, or `--allowed supports\|skills\|uniques\|bases\|notables` | Proof it exists in 1.0 | UNCONFIRMED: decide yourself |
| `mechanic.py "Frenzy Charge"`, `support_check.py --fits "<skill>"` | What gains, spends, scales it; what fits | Not their worth |
| `find.py --node "<passive>"`, `--uniques --new --for "<build>"` | A passive's text, past results; uniques that fit | |
| `build_check.py <build.xml> [--loadout "<name>"]` | Its faults. **What the class, level or tree can't use fails for good** | Any other needs a reason in `<build file>.reasons.json`, naming what gives a typed line (`gem/sunder`). Unproven: say CONDITIONAL |
| `affix_check.py`, `support_check.py`, `levelling_tree.py`, `build_order_check.py` | Legal items; idle supports; stages; planner order | Not its worth |
| `ingame_build.py` | The in-game file | Shows no jewels |
| `shopping_list.py`, `build_view.py`; `campaign_kit.py`, `loot_filter.py` | Links, page; stash, filter | Last two: no receipt |

`finish` runs the checks. Nothing to finish: `task.py stop "<why>"`.

## Rules

- **Before pitching:** run `event_pairs.py`, answer every past verdict `start` printed. Start from its template in
  `ledgers/archetypes/` and that type's post-mortems. For a review or change, follow
  `research/curated/build-craft/review-checklist.md`: every gem has a job, judge supports by that job and not by
  single-target DPS, add before replacing, and never drop a gem without saying what now does its work.
- **PoB is a calculator, not proof** that something exists.
  Searches pick from `obtainable.py --allowed` and, for modifiers, the base's own pool (`tools/mods.py "<base>"`).
  Before quoting a number, apply `python tools/ledger.py corrections`.
- **Every loadout:** fire, cold and lightning resistance capped, always. At least 100% item rarity, ideally 150%. Endgame
  needs chaos resistance too, and mana for a whole fight. Tick "Include in Full DPS" on every damage source the
  build really uses and nothing else, and report Full DPS.
- **No blocked supports**, and never drop a support for mana.
- **Bossing** is judged against the full-juice map boss, never PoB's boss preset (decision 0012).
- **Stages:** campaign acts 1-6, early maps, midgame, endgame, super high investment. Levelling trees only add, with at
  most one full respec or what `--respec "65=<passive>"` names in every stage tool, and take a mechanic once the build can use it. Campaign gear is a twink set
  unless asked for a league start.
- **Build feel:** say the mapping buttons of every loadout. `build_check.py` wants a reason for each beside the main skill.
  Life, mana (giga boss), numbers and passives never need a flask pressed. Lavianga's isn't.
- **Files:** never edit the player's own file or make one per variant. One "`<build>` - dev" copy holds every
  variant as a named loadout.
- **A helper agent** only in the background.
- **One in-game file per build**, first stage to finished, no side variants. Keep a name already loaded.
- **Finished build:** the PoB dev file, its `.build` file, shopping list, its page's words
  (`builds.py entry`, `save`) and status.

## Save what you learned (in the same turn)

The player's verdict in their words: `builds.py status --said`. With `python tools/ledger.py`: `add combos` for an interaction
you checked, **also one that failed**; `add predictions` for a game result against PoB; `add stat-prices`. A build finished or dropped gets a post-mortem (`governance/templates/postmortem.md`) and improves its archetype.
