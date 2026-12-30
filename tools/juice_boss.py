#!/usr/bin/env python3
"""Full-juice map boss model, and time-to-kill / survivability against it.

PoB can't model juice: no waystone or map mods, tablets, atlas tree or city
bonuses, and its delirium setting stops at 100% with pre-1.0 values. This tool
builds a 1.0 map boss with the juice applied, from client data and official
notes (every constant below carries its harness source id), then scores a PoB
build against it.

  python tools/juice_boss.py boss                       full-juice boss (both waystone cases)
  python tools/juice_boss.py boss --json                same, machine readable
  python tools/juice_boss.py boss --preset giga-juice   the hardest one: 18 map modifiers, 30 acting on the boss
  python tools/juice_boss.py ttk --pob <build.xml> --loadout "<name>"
                                                        DPS and defences of that loadout, live from PoB
  python tools/juice_boss.py ttk --pob <xml> --saved    the numbers saved in the file instead (no PoB needed)
  python tools/juice_boss.py ttk --dps 295000 --element fire --pob-enemy-res 50
  python tools/juice_boss.py ttk --pob <xml> --burst-dps 295000 --burst-seconds 6 --dps 150000

Model and caveats: research/curated/endgame/juiced-map-boss.md (sources S-0239).
Defaults are the "full-juice city" setup the owner asked for (2026-12-21): tier 16
waystone Vaal-corrupted to 10 mods, 4 rare tablets (3 Delirium + Irradiated,
city 4th slot), Delirium fog at 200%, the atlas difficulty choices and the
Doryani atlas master taken (S-0240, S-0241). Other presets: tier-5, tier-10, tier-15, giga-juice, full-juice-6mod,
citadel-pinnacle, no-juice. Mana over a whole fight: tools/mana_fight.py. Change a preset with --set key=value.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pob_headless import Pob, PobError  # noqa: E402

# ---------------------------------------------------------------------------
# Client constants (dat-export 11785c7, client 1.0.0.5.3), landed as R-0286.
# ---------------------------------------------------------------------------

# DefaultMonsterStats.MonsterLife / Damage by monster level (same values as
# PoB's data.monsterLifeTable / monsterDamageTable). [R-0286]
MONSTER_LIFE = {65: 6555, 66: 7079, 67: 7646, 68: 8257, 69: 8918, 70: 11148, 71: 11984,
                72: 12882, 73: 13849, 74: 14887, 75: 18609, 76: 20005, 77: 21505,
                78: 23118, 79: 24852, 80: 31065, 81: 31997, 82: 32956, 83: 33945, 84: 34963}
MONSTER_DAMAGE = {65: 219.11, 66: 226.03, 67: 233.12, 68: 240.40, 69: 247.86, 70: 255.52,
                  71: 263.37, 72: 271.42, 73: 279.68, 74: 288.14, 75: 288.14, 76: 296.82,
                  77: 305.72, 78: 314.84, 79: 324.19, 80: 333.78, 81: 343.60, 82: 353.67,
                  83: 364.00, 84: 374.58}
# MONSTER_DAMAGE 75 is the client row for DisplayLevel 75 (288.14); PoB's table index
# 75 gives the same value. [R-0286]

UNIQUE_LIFE_MORE = 28.00     # MonsterUnique2: monster_life_+%_final_from_rarity = 2800 [R-0286]
UNIQUE_DAMAGE_MORE = -0.35   # MonsterUnique5: monster_rarity_damage_+%_final = -35 [R-0286]
# Map boss MonsterVarieties.LifeMultiplier / DamageMultiplier over the 125 regular
# atlas-map bosses (towers, citadels, pinnacles, unique maps left out): median 250%
# and 250%, range 100-350% life. [R-0286]
BOSS_LIFE_MULT = {"median": 2.50, "max": 3.50, "min": 1.00}
BOSS_DAMAGE_MULT = {"median": 2.50, "max": 5.32, "min": 0.67}
MONSTER_MAX_RES = 75          # PoB data.monsterConstants base_maximum_all_resistances_% [R-0290]
MONSTER_CRIT_CHANCE = 5.0     # PoB enemyCritChance placeholder [R-0290]
MONSTER_CRIT_BONUS = 30.0     # PoB monsterConstants base_critical_hit_damage_bonus [R-0290]
PLAYER_ENDGAME_RES_PENALTY = -60  # already inside PoB's numbers; listed for reference [mechanics/resistances]

# Effectiveness (KeywordPopups "Monster Effectiveness"): every 2% increased
# Effectiveness gives 2% more Toughness; Toughness T% means damage taken / (1+T).
# Effectiveness adds no damage. [R-0286]

# ---------------------------------------------------------------------------
# Waystone mods (tier 16 pool, max rolls), data/item-mods pool
# waystones-map-key-highest, stat ids from Mods.csv. [R-0038, R-0286]
#   eff_more = the mod's "Monsters have X% more Effectiveness" bonus line
#   (map_monster_potency_+%_final_from_map).
# ---------------------------------------------------------------------------
WAYSTONE_MODS = {
    # prefixes
    "Painful":      {"slot": "prefix", "monster_damage_inc": 24},
    "Tough":        {"slot": "prefix", "monster_life_more": 30},
    "Penetrating":  {"slot": "prefix", "ele_pen": 16},
    "Shattering":   {"slot": "prefix", "armour_break_pct": 45},
    "Profane":      {"slot": "prefix", "extra_chaos": 24},
    "Frostbitten":  {"slot": "prefix", "extra_cold": 24},
    "Infernal":     {"slot": "prefix", "extra_fire": 24, "eff_more": 16},
    "Thunderous":   {"slot": "prefix", "extra_lightning": 24},
    "Fleeting":     {"slot": "prefix", "monster_speed_inc": 15},
    "Impacting":    {"slot": "prefix", "stun_buildup_inc": 110, "eff_more": 13},
    "Puncturing":   {"slot": "prefix", "bleed_chance": 25, "eff_more": 13},
    "Destructive":  {"slot": "prefix", "crit_chance_inc": 300, "crit_bonus": 30},
    "Venomous":     {"slot": "prefix", "poison_chance": 40},
    "Precise":      {"slot": "prefix", "accuracy_inc": 50},
    # suffixes
    "of Hexwarding":     {"slot": "suffix", "curse_effect_less": 50},
    "of the Prism":      {"slot": "suffix", "ele_res": 40},
    "of Exposure":       {"slot": "suffix", "player_max_res": -10},
    "of Sleet":          {"slot": "suffix", "ground": "chilled"},
    "of Flames":         {"slot": "suffix", "ground": "ignited", "eff_more": 15},
    "of Shocking":       {"slot": "suffix", "ground": "shocked"},
    "of Overpowering":   {"slot": "suffix", "ailment_application_inc": 130},
    "of Enduring":       {"slot": "suffix", "armoured": True},
    "of Evasion":        {"slot": "suffix", "evasive": True},
    "of Buffering":      {"slot": "suffix", "es_of_life": 25},
    "of the Unwavering": {"slot": "suffix", "ailment_threshold_inc": 79, "eff_more": 13},
    "of Obstruction":    {"slot": "suffix", "crit_taken_less": 30},
    "of Erosion":        {"slot": "suffix", "curse": "Elemental Weakness"},
    "of Enfeebling":     {"slot": "suffix", "curse": "Enfeeble", "eff_more": 16},
    "of Slowing":        {"slot": "suffix", "curse": "Temporal Chains"},
    "of Drought":        {"slot": "suffix", "flask_charges_less": 35},
    "of Fatigue":        {"slot": "suffix", "cdr_less": 30},
    "of Smothering":     {"slot": "suffix", "recovery_less": 40},
    # desecrated (Abyss) suffix, optional: players deal no damage 3 s of every 10 s
    "of Cycling":        {"slot": "desecrated", "no_damage_uptime": 0.30},
    # mana siphoning ground: 1200 a minute = 20% of maximum mana a second while you stand in it (that it is a % is inferred
    # from the buff's stat), 10 patches per 100 tiles [R-0643]
    "of Siphoning":      {"slot": "desecrated", "mana_drain_ground": 20},
}

# ---------------------------------------------------------------------------
# The same modifiers on waystones of lower tiers (max rolls), for the six that the plain tier presets use. [D-item-mods, pools waystones-map-key-low, -medium and -high]
BANDS = {
    "tier-5": {"Tough": 14, "Painful": 9, "Penetrating": 8, "of the Prism": 24, "of Exposure": -4, "of Buffering": 25},
    "tier-10": {"Tough": 19, "Painful": 14, "Penetrating": 11, "of the Prism": 29, "of Exposure": -6, "of Buffering": 25},
    "tier-15": {"Tough": 25, "Painful": 19, "Penetrating": 14, "of the Prism": 34, "of Exposure": -8, "of Buffering": 25},
}

# ---------------------------------------------------------------------------
# Modifiers the boss itself rolls: the rare monster pool, without what is barred from bosses. [R-0643]
# One per family, and every aura is one family, so a boss has at most one aura.
# ---------------------------------------------------------------------------
BOSS_MODS = {
    "Siphons Mana and Deals Lightning Damage": {"family": "aura", "mana_drain_ring": 40},
    "Siphons Flask Charges":       {"family": "aura", "flask_siphon": "3 flask and charm charges every 3 s within 3.6 m"},
    "Prevents Recovery Above 50%": {"family": "aura", "recovery_note": "no life or Energy Shield recovery above 50%"},
    "Temporal Bubble":             {"family": "aura", "recovery_note": "in the bubble: 25% slower, 60% reduced cooldown recovery"},
    "Hinder Aura":                 {"family": "aura", "recovery_note": "you are Hindered near it"},
    "Haste Aura":                  {"family": "aura", "monster_speed_inc": 25},
    "Extra Physical Damage Aura":  {"family": "aura", "monster_physical_inc": 40},
    "Energy Shield Aura":          {"family": "aura", "es_of_life": 30},
    "Elemental Resistance Aura":   {"family": "aura", "ele_res": 35},
    "Enraged":              {"family": "enrage", "damage_taken_less": 33, "monster_damage_inc": 30, "monster_speed_inc": 25},
    "Crit Resistant":       {"family": "crit-resistant", "crit_taken_less": 80},
    "Extra Energy Shield":  {"family": "energy-shield", "es_of_life": 25},
    "Extra Fire Damage":      {"family": "extra-fire", "extra_fire": 40},
    "Extra Cold Damage":      {"family": "extra-cold", "extra_cold": 40},
    "Extra Lightning Damage": {"family": "extra-lightning", "extra_lightning": 40},
    "Extra Chaos Damage":     {"family": "extra-chaos", "extra_chaos": 40},
    "Hasted":               {"family": "hasted", "monster_speed_inc": 30},
    "Extra Crits":          {"family": "extra-crits", "crit_chance_inc": 300},
    "Fire Resistant":       {"family": "fire-resistant", "res_fire": 50, "max_res_fire": 10},
    "Cold Resistant":       {"family": "cold-resistant", "res_cold": 50, "max_res_cold": 10},
    "Lightning Resistant":  {"family": "lightning-resistant", "res_lightning": 50, "max_res_lightning": 10},
    "Chaos Resistant":      {"family": "chaos-resistant", "res_chaos": 50},
}
# Modifiers a corrupted or cleansed area adds: counted as map modifiers, top rolls. [R-0643]
AREA_MODS = {
    "Vital":         {"monster_life_final": 60, "monster_damage_final": -20},
    "Deadly":        {"monster_life_final": -20, "monster_damage_final": 30},
    "Monster Level": {"level": 1},
}

# ---------------------------------------------------------------------------
# Tablets, atlas masters, citadel bosses (S-0240, S-0241).
# ---------------------------------------------------------------------------
TABLET_TYPES = ("Delirium", "Breach", "Ritual", "Abyss", "Expedition", "Temple",
                "Irradiated", "Overseer")          # EndgameMapTablets bases [R-0291]
# 0.5.3: Delirium fog scaling halved; "Delirium Tablets now scale the effect of the
# Delirium Fog when using multiple Tablets ... When using three Delirium Tablets the
# scaling will be at its previous value." [R-0301] Fraction of the pre-0.5.3 scaling by
# Delirium tablet count; 2 tablets = 0.75 is a linear inference.
DELIRIUM_TABLET_SCALING = {0: 0.5, 1: 0.5, 2: 0.75, 3: 1.0}
# Atlas masters (AtlasClassPassives, one option per tier) [R-0292]:
#  Doryani Evolutionary Pressure: +2% increased Effectiveness per explicit map mod;
#          Improved Calibration: +25% final effect of prefix (or suffix) map mods.
#  Hilda Lethal Adaptation: unique monsters +40% increased Effectiveness if modified
#          (boss needs an extra modifier: of Contest, Cruel Hegemony).
#  Jado Unexpected Missions: corrupted waystones +1 additional mod.
MASTERS = ("none", "doryani", "hilda", "jado")
# Citadel bosses (MonsterVarieties, area level 80) [R-0292]: life / damage multipliers.
# "Pinnacle of Power" citadel bosses have double Effectiveness [R-0292].
CITADEL_BOSSES = {"jamanra": (6.08, 2.00), "geonor": (2.97, 2.80), "geonor-wolf": (4.59, 2.80),
                  "doryani": (2.97, 3.00), "doryanis-triumph": (4.59, 4.50)}

# ---------------------------------------------------------------------------
# Presets.
# ---------------------------------------------------------------------------
_FULL = {
    "about": "T16 waystone Vaal-corrupted to 10 mods (5+5); 4 rare tablets in a city (3 Delirium, "
             "1 Irradiated), each with Challenger's and of Undertaking; Delirium fog 200%; atlas: "
             "The Journey Ahead: Effectiveness, Matriarch's Power, Patriarch's Power, Divine Power + "
             "Environment of the Exceptional (rare tablets), History of the Precursors: Cartography; "
             "atlas master Doryani (Evolutionary Pressure, Improved Calibration on prefixes).",
    "area_level": 80,            # tier 16 [endgame/atlas-and-waystones]
    "tablet_list": ["Delirium", "Delirium", "Delirium", "Irradiated"],  # 3 slots (1/3/6 mods) + city slot [R-0286]
    "boss": "map",               # map | citadel-<name> (jamanra, geonor, geonor-wolf, doryani, doryanis-triumph)
    "pinnacle_of_power": False,  # citadel boss at Pinnacle of Power: x2 Effectiveness [R-0292]
    "boss_life_mult": "median",
    "boss_damage_mult": "median",
    "corrupted": True,           # Vaal "add mods" outcome: up to 5 prefixes + 5 suffixes [R-0294, R-0295]
    "waystone": ["Tough", "Painful", "Penetrating", "Infernal", "Impacting",
                 "of the Prism", "of Exposure", "of Buffering", "of Enfeebling", "of Flames"],
    "undertaking": 4,            # tablets with "Map has 1 additional random Modifier" [R-0291]
    "extra_random_mods": 0,      # corruption/cleansed (Cataclysm's Wake, Volatile Connection), Corrupted Beacon +1..2 [R-0291, R-0292]
    "challengers_per_tablet": 15,  # "Monsters have (10-15)% increased Effectiveness" [R-0291]
    "tablet_effect_inc": 20 - 25,  # Matriarch's Power +5%/tablet x4; city -25% [R-0271]
    "map_mod_effect_inc": 3 * 4,   # Patriarch's Power +3% per tablet [R-0271]
    "atlas_effectiveness_inc": 25, # The Journey Ahead: Effectiveness [R-0271]
    "atlas_master": "doryani",
    "calibration": "prefix",       # Doryani Improved Calibration target: prefix | suffix [R-0292]
    "deliriousness": 200,          # fog bank cap 200% [R-0304, R-0305]; map bosses "always 100%" [R-0304]
    "delirium_toughness_per_100_full": 1.0,  # upper bound: player's x2 at 100% is pre-0.5.0, before an unstated cut [R-0289, R-0301]; unverified
    "delirium_damage_inc_per_100_full": 30,  # PoB's pre-1.0 30% [R-0290]; unverified
    "powerful": False,             # Overseer / Powerful Map Boss: POWERFUL_LIFE times the life, no client numbers [R-0292]
    "desecrated": [],              # e.g. ["of Cycling"] (replaces a mod: desecration never adds one [R-0292])
    "players": 1,                  # MonsterUnique10: +85% life per extra player [R-0286]
}
POWERFUL_LIFE = 2.0                # one Powerful boss, measured in a tier 13 map [S-0611]
# What only a harder juice than the default has. Empty in every other preset.
_NONE = {
    "added_mods": [],              # the random extra map mods by name, instead of an average (they use up undertaking + extra_random_mods)
    "area_mods": [],               # corrupted / cleansed area modifiers (Cataclysm's Wake, Volatile Connection) [R-0292]
    "boss_mods": [],               # modifiers on the boss itself, from BOSS_MODS
    "delirium_ability": 0,         # a Delirium ability on the boss (one family, so at most 1): counted, no numbers published
    "beacon_effectiveness_inc": 0, # Corrupted Precursor Beacon, 10-15% [R-0643]
    "eff_lines": "multiply",       # "more Effectiveness" lines: multiply (harsh) | add [S-0239]
    "band": "",                    # "tier-5", "tier-10", "tier-15": the waystone's modifiers with that tier's values (BANDS)
    "buffering_share": 1.0,        # share of the "life as extra ES" the boss really gets: 1 (harsh) or 0.12 [S-0239]
}
_FULL.update(_NONE)
# The readings of the three unproven inputs that make the boss weakest [S-0239].
LOW_END = {"delirium_toughness_per_100_full": 0.5, "eff_lines": "add", "buffering_share": 0.12}
PRESETS = {
    "full-juice-city": dict(_FULL),
    # The most a city map can have: 10 waystone + 4 of Undertaking + 2 Corrupted Precursor Beacon + 2 corrupted-area = 18.
    # On the boss: 4 of Contest + 1 beacon + 1 Delirium ability = 6. Lines on tablets, beacon and fog that act on it: 6. [S-0553]
    "giga-juice": dict(_FULL, about="The hardest city map that can be made: 10-mod waystone, 4 of Undertaking, a Corrupted Precursor "
                       "Beacon (+2 map mods, +1 boss mod, 15% Effectiveness), a corrupted area with 2 modifiers, of Contest on all 4 "
                       "tablets; tablets, atlas, fog and master as full-juice-city.",
                       extra_random_mods=2,
                       added_mods=["Puncturing", "of the Unwavering", "Destructive", "Fleeting", "of Drought", "of Smothering"],
                       area_mods=["Vital", "Monster Level"],
                       boss_mods=["Siphons Mana and Deals Lightning Damage", "Enraged", "Crit Resistant", "Extra Energy Shield",
                                  "Extra Chaos Damage"],
                       delirium_ability=1, beacon_effectiveness_inc=15),
    "full-juice-6mod": dict(_FULL, about="Same, but an uncorrupted 6-mod waystone and no atlas master.",
                            corrupted=False, atlas_master="none",
                            waystone=["Tough", "Painful", "Penetrating", "of the Prism", "of Exposure", "of Buffering"]),
    "citadel-pinnacle": dict(_FULL, about="Jamanra (Copper Citadel, 608% life) at Pinnacle of Power, full juice.",
                             boss="citadel-jamanra", pinnacle_of_power=True),
    "no-juice": dict(_FULL, about="Same T16 boss with no waystone mods, tablets, atlas or delirium.",
                     tablet_list=[], corrupted=False, waystone=[], undertaking=0, challengers_per_tablet=0,
                     tablet_effect_inc=0, map_mod_effect_inc=0, atlas_effectiveness_inc=0,
                     atlas_master="none", deliriousness=0),
}

# What a map stage of a build is judged against (tools/build_stages.py): a rare waystone of its highest tier and nothing else.
for _name, _tier in (("tier-5", 5), ("tier-10", 10), ("tier-15", 15)):
    PRESETS[_name] = dict(PRESETS["no-juice"], about=f"Tier {_tier} map: a rare waystone with the six modifiers that hurt most; no tablets, atlas passives or Delirium.",
                          area_level=64 + _tier, waystone=list(BANDS[_name]), band=_name)

ELEMENTS = ("fire", "cold", "lightning", "chaos", "physical")


def _undertaking_picks(chosen: list[str], n: int, case: str) -> list[str]:
    """The n random extra map mods from tablets' of Undertaking.

    "worst": the n remaining waystone mods that add the most boss toughness
    (Effectiveness), ties broken by life/damage. "expected" is handled as an
    average in build_boss, not as picks.
    """
    if n <= 0:
        return []
    pool = [k for k, v in WAYSTONE_MODS.items() if v["slot"] in ("prefix", "suffix") and k not in chosen]
    pool.sort(key=lambda k: (-WAYSTONE_MODS[k].get("eff_more", 0),
                             -WAYSTONE_MODS[k].get("monster_life_more", 0),
                             -WAYSTONE_MODS[k].get("monster_damage_inc", 0), k))
    return pool[:n]


def build_boss(p: dict, case: str = "expected") -> dict:
    """Return the juiced boss for preset p. case: expected | worst (random extra map mods)."""
    known = {n: {k: BANDS[p["band"]].get(n, v) if k not in ("slot", "eff_more") else v for k, v in m.items()} for n, m in WAYSTONE_MODS.items()} if p["band"] else WAYSTONE_MODS
    tablets = list(p["tablet_list"])
    n_tab = len(tablets)
    lvl = p["area_level"] + (1 if "Irradiated" in tablets else 0)   # Irradiated: +1 monster level [R-0291]
    lvl += sum(AREA_MODS[m].get("level", 0) for m in p["area_mods"])
    lvl = min(lvl, max(MONSTER_LIFE))
    master = p["atlas_master"]
    mme = 1 + p["map_mod_effect_inc"] / 100          # Patriarch's Power: all map mods
    tab = 1 + p["tablet_effect_inc"] / 100           # tablet mod magnitude

    def mod_mult(name: str) -> float:
        m = mme
        if master == "doryani" and known[name]["slot"] == p["calibration"]:
            m *= 1.25                                 # Improved Calibration, final [R-0292]
        return m

    chosen = list(p["waystone"]) + list(p.get("desecrated", [])) + list(p["added_mods"])
    n_random = min(int(p["undertaking"]), n_tab) + int(p.get("extra_random_mods", 0))  # one of Undertaking per tablet
    n_random = max(0, n_random - len(p["added_mods"]))
    own = [BOSS_MODS[m] for m in p["boss_mods"]]
    area = [AREA_MODS[m] for m in p["area_mods"]]
    extra = _undertaking_picks(chosen, n_random, case) if case == "worst" else []
    names = chosen + extra
    mods = [known[m] for m in names]

    def total(key):
        return sum(known[n].get(key, 0) * mod_mult(n) for n in names) + sum(m.get(key, 0) for m in own)

    # expected value of each random extra mod over the remaining pool
    exp_mod = {}
    if case == "expected" and n_random > 0:
        pool = [k for k, v in known.items() if v["slot"] in ("prefix", "suffix") and k not in chosen]
        for key in ("eff_more", "monster_life_more", "monster_damage_inc", "ele_res", "es_of_life",
                    "extra_fire", "extra_cold", "extra_lightning", "extra_chaos", "monster_speed_inc",
                    "crit_taken_less", "ailment_threshold_inc"):
            exp_mod[key] = sum(known[k].get(key, 0) * mod_mult(k) for k in pool) / len(pool) * n_random

    def tot(key):
        return total(key) + exp_mod.get(key, 0)

    # --- life and toughness -------------------------------------------------
    if p["boss"].startswith("citadel-"):
        life_mult, dmg_mult_boss = CITADEL_BOSSES[p["boss"][len("citadel-"):]]
    else:
        life_mult, dmg_mult_boss = BOSS_LIFE_MULT[p["boss_life_mult"]], BOSS_DAMAGE_MULT[p["boss_damage_mult"]]
    life_more = 1 + tot("monster_life_more") / 100
    players = 1 + 0.85 * (p["players"] - 1)
    life = MONSTER_LIFE[lvl] * (1 + UNIQUE_LIFE_MORE) * life_mult * life_more * players
    if p["powerful"]:
        life *= POWERFUL_LIFE
    for m in area:
        life *= 1 + m.get("monster_life_final", 0) / 100
    es = life * tot("es_of_life") / 100 * p["buffering_share"]   # "gain X% of maximum Life as Extra maximum ES"

    n_map_mods = len(names)
    if case == "expected":
        n_map_mods += n_random
    eff_inc = n_tab * p["challengers_per_tablet"] * tab + p["atlas_effectiveness_inc"] + p["beacon_effectiveness_inc"]
    if master == "doryani":
        eff_inc += 2 * n_map_mods                      # Evolutionary Pressure [R-0292]
    if master == "hilda":
        eff_inc += 40                                  # Lethal Adaptation, if the boss is modified [R-0292]
    eff_more = 1.0
    for n in names:
        if known[n].get("eff_more"):
            eff_more *= 1 + known[n]["eff_more"] * mod_mult(n) / 100
    if p["eff_lines"] == "add":
        eff_more = 1 + tot("eff_more") / 100
    elif exp_mod.get("eff_more"):
        # n random mods, each with expected bonus e/n
        eff_more *= (1 + exp_mod["eff_more"] / n_random / 100) ** n_random
    if p.get("pinnacle_of_power"):
        eff_more *= 2.0                                # Pinnacle of Power: double Effectiveness [R-0292]
    effectiveness = (1 + eff_inc / 100) * eff_more
    n_deli = sum(1 for t in tablets if t == "Delirium")
    deli_scale = DELIRIUM_TABLET_SCALING[min(n_deli, 3)]
    tough_per_100 = p["delirium_toughness_per_100_full"] * deli_scale
    dmg_per_100 = p["delirium_damage_inc_per_100_full"] * deli_scale
    delirium_tough = 1 + tough_per_100 * p["deliriousness"] / 100
    toughness = effectiveness * delirium_tough      # damage taken = 1 / toughness
    for m in own:
        toughness /= 1 - m.get("damage_taken_less", 0) / 100     # Enraged
    ehp = (life + es) * toughness

    # --- resistances ----------------------------------------------------------
    added_res = tot("ele_res")

    def boss_res(base):
        cap = max(MONSTER_MAX_RES, base)
        return min(cap, base + added_res)
    # what the boss gets on top of its own resistance, and its cap, per element (a "Fire Resistant" boss differs by element)
    res_by = {e: {"added": round((0 if e == "chaos" else added_res) + total("res_" + e), 1), "cap": MONSTER_MAX_RES + total("max_res_" + e)}
              for e in ("fire", "cold", "lightning", "chaos")}

    # --- damage dealt -------------------------------------------------------
    dmg_mult = dmg_mult_boss
    inc = tot("monster_damage_inc") + dmg_per_100 * p["deliriousness"] / 100
    extra_as = {e: tot("extra_" + e) for e in ("fire", "cold", "lightning", "chaos")}
    crit_chance = min(100.0, MONSTER_CRIT_CHANCE * (1 + total("crit_chance_inc") / 100))
    crit_bonus = MONSTER_CRIT_BONUS + total("crit_bonus")
    base_hit = MONSTER_DAMAGE[lvl] * dmg_mult * (1 + UNIQUE_DAMAGE_MORE)
    dmg_final = math.prod(1 + m.get("monster_damage_final", 0) / 100 for m in area)
    juiced_hit = base_hit * (1 + inc / 100) * dmg_final
    phys_inc = total("monster_physical_inc")

    debuffs = []
    for m, name in zip(mods, names):
        for key, text in (("player_max_res", "{v:+.0f}% maximum player resistances"),
                          ("recovery_less", "{v:.0f}% less life and ES recovery rate"),
                          ("cdr_less", "{v:.0f}% less cooldown recovery rate"),
                          ("flask_charges_less", "{v:.0f}% reduced flask charges gained"),
                          ("curse_effect_less", "{v:.0f}% less curse effect on monsters"),
                          ("crit_taken_less", "monsters take {v:.0f}% reduced extra damage from crits"),
                          ("armour_break_pct", "monsters break armour equal to {v:.0f}% of physical damage dealt"),
                          ("accuracy_inc", "monsters have {v:.0f}% increased accuracy"),
                          ("monster_speed_inc", "monsters have {v:.0f}% increased attack, cast and movement speed"),
                          ("ele_pen", "monster damage penetrates {v:.1f}% elemental resistances"),
                          ("no_damage_uptime", "you deal no damage {v:.0%} of the time (3 s of every 10 s)")):
            if m.get(key):
                v = m[key] * (mod_mult(name) if key != "no_damage_uptime" else 1)
                debuffs.append(f"{name}: " + text.format(v=abs(v) if key not in ("player_max_res",) else v))
        if m.get("curse"):
            debuffs.append(f"{name}: periodically cursed with {m['curse']} (magnitude unknown, T-0032)")
        if m.get("ground"):
            debuffs.append(f"{name}: patches of {m['ground']} ground")
    mana = {"ring_drain_pct_s": total("mana_drain_ring"), "ground_drain_pct_s": total("mana_drain_ground"),
            "blocks_recovery": bool(total("mana_drain_ring") or total("mana_drain_ground")),
            "flask_siphon": any(m.get("flask_siphon") for m in own),
            "flask_charges_less_pct": round(total("flask_charges_less"), 1)}
    if mana["ring_drain_pct_s"]:
        debuffs.append(f"boss aura: {mana['ring_drain_pct_s']}% of maximum mana drained a second and no mana recovery, only near the edge of its ring "
                       "and in the circles it throws; standing next to the boss is safe")
    if mana["ground_drain_pct_s"]:
        debuffs.append(f"of Siphoning: patches that drain about {mana['ground_drain_pct_s']}% of maximum mana a second and stop mana recovery")
    for n, m in zip(p["boss_mods"], own):
        for key in ("flask_siphon", "recovery_note"):
            if m.get(key):
                debuffs.append(f"boss, {n}: {m[key]}")
    if case == "expected" and n_random:
        debuffs.append(f"{n_random} random extra map mods (of Undertaking etc.): averaged over the pool")

    n_area = len(area)
    lines = (n_tab if p["challengers_per_tablet"] else 0) + bool(p["beacon_effectiveness_inc"]) + bool(p["deliriousness"])
    count = {"map": n_map_mods + n_area, "on_the_boss": len(own) + int(p["delirium_ability"]), "other_lines_on_the_boss": lines}
    count["all"] = sum(count.values())
    low_end = None
    if any(p[k] != v for k, v in LOW_END.items()):
        low_end = build_boss({**p, **LOW_END}, case)["effective_hp"]

    return {
        "case": case,
        "monster_level": lvl,
        "boss": p["boss"], "tablets": tablets, "atlas_master": master,
        "map_mods": n_map_mods + n_area,
        "modifiers": count, "modifier_names": {"waystone": list(p["waystone"]) + list(p.get("desecrated", [])), "added": list(p["added_mods"]) + extra,
                                               "area": list(p["area_mods"]), "boss": list(p["boss_mods"])},
        "delirium_tablet_scaling": deli_scale,
        "extra_mods": extra,
        "life": round(life), "energy_shield": round(es),
        "effectiveness": round(effectiveness, 3),
        "effectiveness_increased_pct": round(eff_inc, 1),
        "effectiveness_more": round(eff_more, 3),
        "delirium_toughness": round(delirium_tough, 3),
        "toughness": round(toughness, 3),
        "damage_taken_mult": round(1 / toughness, 4),
        "effective_hp": round(ehp), "effective_hp_low_end": low_end,
        "added_ele_res": round(added_res, 1),
        "res_examples": {"0 base": boss_res(0), "45 base": boss_res(45), "90 base": boss_res(90)},
        "res_by_element": res_by,
        "ailment_threshold_mult": round(1 + tot("ailment_threshold_inc") / 100, 3),
        "crit_damage_taken_less_pct": round(min(100, tot("crit_taken_less")), 1),
        "base_hit_reference": round(base_hit), "juiced_hit_reference": round(juiced_hit),
        "damage_inc_pct": round(inc, 1), "damage_final_mult": round(dmg_final, 3), "physical_damage_inc_pct": round(phys_inc, 1),
        "extra_damage_as_pct": {k: round(v, 1) for k, v in extra_as.items()},
        "ele_pen_pct": round(total("ele_pen"), 1),
        "speed_inc_pct": round(tot("monster_speed_inc"), 1),
        "crit_chance_pct": round(crit_chance, 1), "crit_bonus_pct": round(crit_bonus, 1),
        "player_max_res": round(total("player_max_res"), 1),
        "life_recovery_less_pct": round(total("recovery_less"), 1),
        "no_damage_uptime": max([m.get("no_damage_uptime", 0) for m in mods] + [0]),
        "mana": mana,
        "debuffs": debuffs,
        "unknowns": [f"a Powerful Map Boss counts as {POWERFUL_LIFE:g} times the life, measured on one boss [S-0611]" if p["powerful"] else
                     "Overseer tablet / Powerful Map Boss combat bonus: not in here; --powerful counts the one that was measured",
                     "delirium toughness and damage per % deliriousness (server side; best evidence used), "
                     "and the 2-tablet scaling step (linear inference)",
                     "whether the map boss is at 200% or 100% deliriousness in Trial of Madness fog",
                     "magnitudes of map curses (Elemental Weakness, Enfeeble, Temporal Chains)",
                     "whether 'more Effectiveness' lines multiply (modelled) or add, and whether ES from of Buffering "
                     "uses full life (modelled) or base life: with the delirium inputs these make effective HP and TTK "
                     "a ceiling, possibly about double the real value (S-0239)"],
    }


# ---------------------------------------------------------------------------
# PoB build reading
# ---------------------------------------------------------------------------

def read_live(path: Path, loadout: str | None) -> dict:
    """The same numbers and settings from PoB itself, for one loadout (default: the one active in the file)."""
    with Pob() as pob:
        info = pob.load(path)
        if loadout:
            if loadout not in pob.loadouts():
                sys.exit(f"{path.name} has no loadout '{loadout}'; it has {', '.join(pob.loadouts()) or 'none'}")
            info = pob.loadout(loadout)
        c = info["context"]
        return {**pob.saved_form(), "from": f"live from PoB: {loadout or 'the loadout active in the file'}, "
                                            f"level {c['level']} {c['ascendancy'] or c['class']}, {c['main_skill']}"}


def read_saved(path: Path) -> dict:
    """Numbers as last saved in the file. They can be of another loadout, and settings of all loadouts are mixed."""
    text = path.read_text(encoding="utf-8", errors="replace")
    stats = {m.group(1): float(m.group(2)) for m in
             re.finditer(r'<PlayerStat stat="([A-Za-z]+)" value="([-0-9.eE+]+)"', text)}
    inputs = {m.group(1): m.group(2) for m in
              re.finditer(r'<Input name="([A-Za-z]+)" (?:string|number|boolean)="([^"]*)"', text)}
    return {"stats": stats, "inputs": inputs,
            "from": "SAVED numbers from the file, which may belong to another loadout or an older version of it"}


def pob_enemy_res(inputs: dict, element: str) -> float:
    key = {"fire": "enemyFireResist", "cold": "enemyColdResist",
           "lightning": "enemyLightningResist", "chaos": "enemyChaosResist"}.get(element)
    if key and key in inputs:
        return float(inputs[key])
    boss = inputs.get("enemyIsBoss", "Pinnacle")   # PoB default list index 3 = Pinnacle [R-0290]
    if element == "chaos":
        return 0.0
    return {"None": 0.0, "Boss": 30.0, "Pinnacle": 50.0, "Uber": 50.0}.get(boss, 50.0)


def ttk(boss: dict, a, pob: dict | None) -> dict:
    st = pob["stats"] if pob else {}
    dps = a.dps if a.dps else st.get("FullDPS") or st.get("CombinedDPS") or st.get("TotalDPS")
    if not dps:
        sys.exit("need --dps or a PoB export with FullDPS/CombinedDPS")
    el = a.element
    pen = a.pen
    if el == "physical":
        res_mult = 1.0
        res_note = "physical: no resistance; set the boss's armour in PoB (Armoured map mod)"
    else:
        rp = a.pob_enemy_res if a.pob_enemy_res is not None else pob_enemy_res(pob["inputs"] if pob else {}, el)
        base = a.boss_base_res
        by = boss["res_by_element"][el]
        cap = max(by["cap"], base)
        rj = min(cap, base + by["added"])
        # penetration stops at 0 and never touches negative res (PoB calcPenResist)
        f = lambda r: 1 - (max(0.0, r - pen) if r > 0 else r) / 100
        res_mult = f(rj) / f(rp)
        res_note = f"boss {el} res {rj:.0f}% vs PoB's {rp:.0f}% (pen {pen:.0f}%)"
    crit_mult = 1.0
    cc, cm = st.get("CritChance", 0) / 100, st.get("CritMultiplier", 1)
    if cc and cm > 1 and boss["crit_damage_taken_less_pct"]:
        less = boss["crit_damage_taken_less_pct"] / 100
        crit_mult = (1 + cc * (cm - 1) * (1 - less)) / (1 + cc * (cm - 1))
    uptime = 1 - boss["no_damage_uptime"]
    scale = res_mult * crit_mult * uptime / boss["toughness"]
    hp = boss["life"] + boss["energy_shield"]

    def time_to(hp_left, rate, burst_rate, burst_s):
        if burst_rate and burst_s:
            done = burst_rate * burst_s
            if done >= hp_left:
                return hp_left / burst_rate
            return burst_s + (hp_left - done) / rate
        return hp_left / rate

    t = time_to(hp, dps * scale, (a.burst_dps or 0) * scale, a.burst_seconds or 0)
    if pob and not a.dps and not st.get("FullDPS"):
        res_note += "; nothing is ticked for Full DPS, so this is the main skill alone"
    out = {**({"numbers": pob["from"]} if pob else {}), "pob_dps": round(dps), "effective_dps": round(dps * scale), "res_note": res_note,
           "res_mult": round(res_mult, 3), "crit_mult": round(crit_mult, 3), "uptime": uptime,
           "boss_hp": round(hp), "ttk_s": round(t, 1), "ttk_exact_s": t, "verdict":
           "easy" if t <= a.easy_s else ("slow" if t <= a.slow_s else "too slow")}

    # --- survivability ------------------------------------------------------
    if pob:
        surv = {}
        for t_ in ("Physical", "Fire", "Cold", "Lightning", "Chaos"):
            mh = st.get(t_ + "MaximumHitTaken")
            if not mh:
                continue
            r = st.get(t_ + "Resist", 0) if t_ != "Physical" else 0
            ratio = 1.0
            if t_ in ("Fire", "Cold", "Lightning"):
                r_after = min(r, 75 + boss["player_max_res"]) - boss["ele_pen_pct"]
                ratio = (1 - r_after / 100) / (1 - r / 100)
            elif t_ == "Chaos":
                r_after = min(r, 75 + boss["player_max_res"])
                ratio = (1 - r_after / 100) / (1 - r / 100)
            juiced_max_hit = mh / ratio
            if taken := (getattr(a, "taken", None) or {}).get(t_):   # PoB worked it out against this boss, damage taken as another type included
                juiced_max_hit, ratio = taken, mh / taken
            # juice multiplier on a boss hit of this type: increased damage (waystone + delirium)
            # and, for elements, the extra-as-that-element share. Crits add the crit bonus.
            mult = (1 + boss["damage_inc_pct"] / 100) * boss["damage_final_mult"]
            if t_ != "Physical":
                mult *= 1 + boss["extra_damage_as_pct"].get(t_.lower(), 0) / 100
            crit = 1 + boss["crit_bonus_pct"] / 100
            surv[t_] = {"pob_max_hit": round(mh), "max_hit_in_juice": round(juiced_max_hit),
                        "res_and_pen_factor": round(ratio, 3), "juice_damage_mult": round(mult, 3),
                        "biggest_unjuiced_hit_survived": round(juiced_max_hit / mult),
                        "biggest_unjuiced_crit_survived": round(juiced_max_hit / mult / crit),
                        "shrink_vs_pob": round(mh / (juiced_max_hit / mult), 2)}
        out["survival"] = surv
        out["skills_survived"] = skills_survived(boss, {k: v["max_hit_in_juice"] for k, v in surv.items()})
        out["life"] = st.get("Life"); out["es"] = st.get("EnergyShield"); out["pob_ehp"] = st.get("TotalEHP")
    return out


# Rows of PoB's Full DPS list that add up damage over time of every skill, and name none of them.
TOTALS = {"Necrotic Poison DPS", "Full Impale DPS", "Full Decay DPS", "Full DoT DPS", "Full Culling DPS"}


LEECH_CAP = 40_000     # a hit leeches as if it did no more than this [keyword/life-leech]


def leeched(m: dict, parts: list[dict], boss: dict, skill: str) -> dict:
    """PoB's numbers with leech as this boss leaves it. Leech is a share of the damage dealt, and a juiced boss takes many times less of it, so PoB's hits
    over the cap shrink to hits far under it. What a hit gives by itself (on_hit) stays. parts: Pob.parts()'s; skill: the one that hits."""
    row = max((r for r in parts if r["name"] == skill and r["plain"] > 0), key=lambda r: r["plain"], default=None)
    if not row or boss["damage_taken_mult"] >= 1:
        return m
    crit = min(1.0, row["crit"] / 100)
    of = lambda k: (1 - crit) * min(LEECH_CAP, row["plain"] * k) + crit * min(LEECH_CAP, row["crit_hit"] * k)  # noqa: E731
    left = of(boss["damage_taken_mult"]) / of(1.0)
    return {**m, **{f"{res}_leech": (own := min(m[f"{res}_leech"], m.get(f"{res}_on_hit") or 0.0)) + (m[f"{res}_leech"] - own) * left for res in ("life", "mana")}}


def live_ttk(pob: Pob, info: dict, boss: dict, easy_s: float = 10, slow_s: float = 20) -> dict | None:
    """ttk() for the loadout PoB is on, with PoB itself working out the damage against this boss's resistances, penetration
    and exposure included, so no element has to be named. info: what load or loadout gave. "damage_skill" is the skill that deals
    the most. None when PoB gives the loadout no damage."""
    res = {e: min(v["cap"], v["added"]) for e, v in boss["res_by_element"].items()}
    fight = pob.with_settings({f"enemy{e.capitalize()}Resist": v for e, v in res.items()})
    if fight["dps"] <= 0:
        return None
    saved = pob.saved_form()
    # Crit numbers must be those of the skill that deals the damage: PoB can be on another one, such as a crossbow's reload.
    main = info["context"]["main_skill"]
    dealt = {}
    for x in pob.view()["sources"]:
        if not x.get("source") and x["name"] not in TOTALS:
            dealt[x["name"]] = dealt.get(x["name"], 0) + x["dps"] * x["count"]
    top = max(dealt, key=dealt.get, default=main)
    if boss["crit_damage_taken_less_pct"] and top != main:
        try:
            pob.show(top)
            stats = pob.saved_form()["stats"]
            saved["stats"] = {**saved["stats"], **{k: stats.get(k, 0) for k in ("CritChance", "CritMultiplier")}}
        finally:
            pob.show(main)
    # A physical hit partly taken as fire meets the boss's penetration too, so PoB works out the biggest hits with it and with the lowered maximum.
    hurt = pob.with_settings({**{f"enemy{e}Pen": boss["ele_pen_pct"] for e in ("Fire", "Cold", "Lightning")},
                              **({"customMods": f"{boss['player_max_res']:+g}% to all maximum Resistances"} if boss["player_max_res"] else {})})
    taken = {t: hurt.get(f"{'phys' if t == 'Physical' else t.lower()}_max_hit") for t in ("Physical", "Fire", "Cold", "Lightning", "Chaos")}
    args = argparse.Namespace(taken=taken, dps=fight["dps"], burst_dps=None, burst_seconds=None, element="physical", pen=0, pob_enemy_res=None,
                              boss_base_res=0, easy_s=easy_s, slow_s=slow_s)
    return {**ttk(boss, args, {**saved, "from": "live"}), "damage_skill": top}


def skills_survived(boss: dict, max_hits: dict) -> dict:
    """The biggest boss skill survived from full, as a % of its plain hit, by the skill's own damage type.

    Unlike the per-type numbers this adds up everything one hit carries: its own damage and all the extra damage gained from it."""
    if len(max_hits) < 5:
        return {}
    out = {}
    for t_ in max_hits:
        inc = boss["damage_inc_pct"] + (boss["physical_damage_inc_pct"] if t_ == "Physical" else 0)
        hit = boss["base_hit_reference"] * (1 + inc / 100) * boss["damage_final_mult"]
        share = {t_: 1.0}
        for e, v in boss["extra_damage_as_pct"].items():
            share[e.capitalize()] = share.get(e.capitalize(), 0) + v / 100
        used = sum(hit * v / max_hits[k] for k, v in share.items())
        out[t_] = {"pct": round(100 / used), "crit_pct": round(100 / used / (1 + boss["crit_bonus_pct"] / 100))}
    return out


def apply_sets(p: dict, sets: list[str]) -> dict:
    p = dict(p)
    for s in sets or []:
        k, _, v = s.partition("=")
        if k not in p:
            sys.exit(f"unknown preset key {k}; keys: {', '.join(p)}")
        if isinstance(p[k], list):
            p[k] = [x.strip() for x in v.split(",") if x.strip()]
        elif isinstance(p[k], bool):
            p[k] = v.lower() in ("1", "true", "yes")
        elif isinstance(p[k], (int, float)):
            p[k] = float(v)
        else:
            p[k] = v
    for m in p["waystone"] + p.get("desecrated", []) + p["added_mods"]:
        if m not in WAYSTONE_MODS:
            sys.exit(f"unknown waystone mod {m!r}")
    for key, known in (("boss_mods", BOSS_MODS), ("area_mods", AREA_MODS)):
        for m in p[key]:
            if m not in known:
                sys.exit(f"unknown {key} {m!r}; one of {', '.join(known)}")
    families = [BOSS_MODS[m]["family"] for m in p["boss_mods"]]
    if len(set(families)) < len(families):
        sys.exit("two boss modifiers of one family: a boss has one of each, and only one aura")
    if p["eff_lines"] not in ("multiply", "add"):
        sys.exit("eff_lines one of multiply, add")
    # Waystone limits: 3 prefixes + 3 suffixes; a Vaal "add mods" outcome allows 5 + 5;
    # Jado's Unexpected Missions adds 1 more to a corrupted waystone [R-0286, R-0292, R-0294].
    cap = 5 if p["corrupted"] else 3
    for slot in ("prefix", "suffix"):
        n = sum(1 for m in p["waystone"] if WAYSTONE_MODS[m]["slot"] == slot)
        if n > cap + (1 if p["corrupted"] and p["atlas_master"] == "jado" else 0):
            sys.exit(f"{n} {slot}es on the waystone; limit {cap} ({'corrupted' if p['corrupted'] else 'set corrupted=true for 5'})")
    if len(p["waystone"]) > 2 * cap + (1 if p["corrupted"] and p["atlas_master"] == "jado" else 0):
        sys.exit("too many waystone mods")
    if len(p["tablet_list"]) > 4:
        sys.exit("at most 4 tablets (3 slots + the city slot)")
    for t in p["tablet_list"]:
        if t not in TABLET_TYPES:
            sys.exit(f"unknown tablet {t!r}; one of {', '.join(TABLET_TYPES)}")
    if p["atlas_master"] not in MASTERS:
        sys.exit(f"atlas_master one of {', '.join(MASTERS)}")
    if p["boss"] != "map" and p["boss"][len("citadel-"):] not in CITADEL_BOSSES:
        sys.exit(f"boss: map or citadel-<{'|'.join(CITADEL_BOSSES)}>")
    return p


def fmt_boss(b: dict, nojuice: dict | None) -> str:
    L = [f"Case: {b['case']} random extra mods" + (f" -> {', '.join(b['extra_mods'])}" if b['extra_mods'] else ""),
         f"  {b['boss']} boss, monster level {b['monster_level']}; {b['map_mods']} map mods, {b['modifiers']['on_the_boss']} on the boss, "
         f"{b['modifiers']['other_lines_on_the_boss']} more lines that act on it = {b['modifiers']['all']}; tablets: "
         f"{', '.join(b['tablets']) or 'none'} (Delirium scaling x{b['delirium_tablet_scaling']}); master {b['atlas_master']}",
         f"  life {b['life']:,}  +ES {b['energy_shield']:,}",
         f"  effectiveness x{b['effectiveness']} ({b['effectiveness_increased_pct']}% increased, x{b['effectiveness_more']} more)"
         f"  delirium toughness x{b['delirium_toughness']}",
         f"  total toughness x{b['toughness']}  (takes {b['damage_taken_mult']*100:.1f}% damage)",
         f"  effective HP {b['effective_hp']:,}" + (f"  = x{b['effective_hp']/nojuice['effective_hp']:.1f} the unjuiced boss ({nojuice['effective_hp']:,})" if nojuice else "")
         + (f"; low end {b['effective_hp_low_end']:,}" if b["effective_hp_low_end"] else ""),
         f"  elemental res +{b['added_ele_res']}% (boss with 0 / 45 / 90 base: {b['res_examples']['0 base']:.0f} / {b['res_examples']['45 base']:.0f} / {b['res_examples']['90 base']:.0f})",
         f"  damage: {b['damage_inc_pct']}% increased (table hit {b['base_hit_reference']:,} -> {b['juiced_hit_reference']:,}, reference only); extra as "
         + ", ".join(f"{k} {v}%" for k, v in b['extra_damage_as_pct'].items() if v)
         + f"; pen {b['ele_pen_pct']}%; speed +{b['speed_inc_pct']}%; crit {b['crit_chance_pct']}% for +{b['crit_bonus_pct']}%",
         "  player debuffs:"] + [f"    - {d}" for d in b["debuffs"]]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("boss", "ttk"):
        s = sub.add_parser(name)
        s.add_argument("--preset", default="full-juice-city", choices=sorted(PRESETS))
        s.add_argument("--set", action="append", help="override a preset key, e.g. deliriousness=100")
        s.add_argument("--powerful", action="store_true", help=f"a Powerful map boss (Overseer): {POWERFUL_LIFE:g} times the life, measured on one [S-0611]")
        s.add_argument("--case", choices=("expected", "worst", "both"), default="both")
        s.add_argument("--json", action="store_true")
    t = sub.choices["ttk"]
    t.add_argument("--pob", type=Path, help="PoB build export (.xml), read live through PoB (tools/pob_headless.py setup)")
    t.add_argument("--loadout", help="the loadout to judge (default: the one active in the file)")
    t.add_argument("--saved", action="store_true", help="use the numbers saved in the file instead of asking PoB")
    t.add_argument("--dps", type=float, help="sustained DPS (default: PoB FullDPS)")
    t.add_argument("--burst-dps", type=float)
    t.add_argument("--burst-seconds", type=float)
    t.add_argument("--element", choices=ELEMENTS, default="fire", help="main damage type")
    t.add_argument("--pen", type=float, default=0, help="your penetration %% (same in PoB and here)")
    t.add_argument("--pob-enemy-res", type=float, help="enemy res PoB used (default: from the export)")
    t.add_argument("--boss-base-res", type=float, default=0,
                   help="the boss's own res to your element (most map bosses 0; 45 or 90 if resistant)")
    t.add_argument("--easy-s", type=float, default=10, help="TTK counted as easy (s)")
    t.add_argument("--slow-s", type=float, default=20, help="TTK counted as slow but OK (s)")
    a = ap.parse_args(argv)

    p = apply_sets({**PRESETS[a.preset], "powerful": a.powerful}, a.set)
    cases = ("expected", "worst") if a.case == "both" else (a.case,)
    if len(p["added_mods"]) >= min(p["undertaking"], len(p["tablet_list"])) + p["extra_random_mods"]:
        cases = cases[:1]     # every modifier is named, so nothing is left to roll
    bosses = [build_boss(p, c) for c in cases]
    nojuice = build_boss(PRESETS["no-juice"], "expected")
    if a.cmd == "boss":
        if a.json:
            print(json.dumps({"preset": a.preset, "settings": p, "bosses": bosses, "no_juice": nojuice}, indent=1))
            return
        print(f"Preset {a.preset}: {p['about']}")
        for b in bosses:
            print(fmt_boss(b, nojuice))
        print("Unknowns: " + "; ".join(bosses[0]["unknowns"]))
        return
    if a.loadout and (a.saved or not a.pob):
        ap.error("--loadout needs --pob and live numbers, so not --saved")
    try:
        pob = (read_saved(a.pob) if a.saved else read_live(a.pob, a.loadout)) if a.pob else None
    except PobError as e:
        sys.exit(f"{e}")
    res = [{"boss": b["case"], **ttk(b, a, pob)} for b in bosses]
    res.append({"boss": "no-juice", **ttk(nojuice, a, pob)})
    if a.json:
        print(json.dumps(res, indent=1))
        return
    if pob:
        print(pob["from"])
    for r in res:
        print(f"[{r['boss']}] TTK {r['ttk_s']} s ({r['verdict']}): PoB DPS {r['pob_dps']:,} -> {r['effective_dps']:,} "
              f"effective vs {r['boss_hp']:,} HP; {r['res_note']}; crit x{r['crit_mult']}")
        if r.get("survival") and r["boss"] != "no-juice":
            for k, v in r["survival"].items():
                print(f"    {k:9s} PoB max hit {v['pob_max_hit']:>7,}; in juice it only survives a boss hit that would be "
                      f"{v['biggest_unjuiced_hit_survived']:>7,} unjuiced ({v['biggest_unjuiced_crit_survived']:,} if it crits): "
                      f"x{v['shrink_vs_pob']} smaller")
            if r["skills_survived"]:
                print("    biggest boss skill survived with everything it carries, as % of its plain hit (if it crits): "
                      + ", ".join(f"{k} {v['pct']}% ({v['crit_pct']}%)" for k, v in r["skills_survived"].items()))


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
