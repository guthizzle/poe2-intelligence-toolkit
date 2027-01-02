#!/usr/bin/env python3
"""Find better gear for a loadout: rare modifiers, bases, runes, plain jewels, the amulet's passive and uniques, all at once.

  python tools/gear_search.py build.xml --loadout "Full juice (lvl 95)" -o better.xml
  python tools/gear_search.py build.xml --loadout "..." -o better.xml --budget 40          the whole set for 40 divines
  python tools/gear_search.py build.xml --loadout "Act 4 (lvl 50)" -o better.xml --campaign --slot-ilvl "Boots=35"
  python tools/gear_search.py build.xml --loadout "..." -o better.xml --keep "item: Weapon 1, Belt" --keep "modifier: Boots = movement speed" --ilvl 75 --max-divines 20

It rebuilds every rare from its base's own modifier pool, then swaps one modifier at a time, over all slots, until nothing helps.
A resistance can move from a ring to the boots when that frees a better modifier. PoB measures every try, on every core. It takes
one to three minutes; --minutes limits it.

WEAK START: from level 90 it first puts on the gear of whichever saved endgame build does most here (--no-lend: doesn't; weapons only of the
kind worn), as one slot at a time never gets from bare gear to a good set. Every slot is then searched as usual, so a rare of that build stays only
where nothing that rolls normally comes close. On full juice and super investment a resistance rune is taken only while a cap is short (tools/res_runes.py). A rune that opens modifiers of its own (Kolr's Hunt) is tried with them. A rare typed without rune sockets gets the ones an orb can add.

What it keeps: fire, cold and lightning resistance at 75%, chaos at --chaos, rarity at --rarity, the attributes the build needs,
Spirit, mana that lasts a juiced boss fight with the pool and flask it has (--mana endless: that never runs down), and three quarters of the life it got back a second. Between builds that keep those it prefers damage, then movement speed and effective life.

What it takes from the game: only modifiers that roll normally at --ilvl (no essence, desecrated or corrupted ones), at the
middle of their range, 3 prefixes and 3 suffixes (2 and 2 on a jewel). A lower --ilvl gives cheaper gear: 75 leaves out most top
tiers. Uniques and runes cost at most --max-divines each by saved prices; what has no saved price is allowed and named.

MONEY: --budget 40 fits the set to 40 divines. Uniques, runes and anoints count at their saved price, rares at item_value.py's rough one, and what
the loadout wears now at nothing. It then gives up, piece by piece, what does least for its price: lower tiers, a cheaper rune, the item worn now.
What nobody has priced is left out and named. Without --budget no rare is priced.

CAMPAIGN: --campaign searches what a character finds or a vendor sells: at most 4 modifiers on a rare (--max-mods), no higher than its own level,
no anoint, no goal for rarity or chaos resistance, and uniques and runes under a twentieth of a divine. --slot-ilvl "Boots=35, Belt=20" caps a slot, in any search.

CHOSEN LINES: no two copies of Heart of the Well, Prism of Belief, Megalomaniac or Pale Sovereign's Demand are alike. The search says what each would do
with its best line, its best two and so on; --pick-lines 1 wears them with one named line, the copy a trade search can find. It also tries them in a jewel socket a few passives away, paid for with the
weakest branches. --chosen-only says just that about the gear as it is worn, in a minute.

CORRUPTION: --corruptions worn tries the other enchantments on corrupted items, uniques too; --corruptions all also a first corruption on the rest.
--legacies tries every Legacy on a Mageblood. Both show the item to look for: neither can be chosen in game, and neither has a price.

RINGS: from level 90 it searches one ring and wears Kalandra's Touch opposite, because a second ring as good is never worth its
price. --two-rings searches both: for a budget or league start build. So does --max-divines below what Kalandra's Touch costs.

It leaves alone: jewels with a radius, flasks, charms, gems, the tree, an item whose own skill the build uses (a sceptre's aura with
supports in it), and whatever you --keep: an item, its base, one of its
modifiers, runes or the anoint (tools/aims.py; --ban, --goal and --hold work here too). It sees only what PoB counts, so a unique you chose
for something PoB doesn't show belongs in --keep. Life or a cost PoB leaves out, such as a life flask's: --extra-life, below 0 for a cost. A good set is improved from where it stands by tools/gear_tune.py, which often adds a little to a set found from a weak start too. Tree first, gear first? Run this, the tree, then this again
with --quick.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import re
import sys
import tempfile
import time
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import job_guide  # noqa: E402
import affix_check  # noqa: E402
import aims  # noqa: E402
import builds  # noqa: E402
import craft_rules  # noqa: E402
import db  # noqa: E402
import fight_average  # noqa: E402
import juice_boss  # noqa: E402
import make_build  # noqa: E402
import mana_fight  # noqa: E402
import mana_fix  # noqa: E402
import metrics  # noqa: E402
import obtainable  # noqa: E402
import pob_facts  # noqa: E402
import prices  # noqa: E402
import records  # noqa: E402
import res_runes  # noqa: E402
import skill_test  # noqa: E402
import small_passives  # noqa: E402
import tree_path  # noqa: E402
import unique_copies  # noqa: E402
from affix_check import worn_mods  # noqa: E402
from formula import BadFormula  # noqa: E402
from pob_headless import PobError  # noqa: E402
from unique_copies import every_legacy, legacies, untagged, with_legacies  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RARE = ("Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Belt", "Amulet", "Ring 1", "Ring 2")
ARMOUR = ("Helmet", "Body Armour", "Gloves", "Boots")
NAME = "Searched"     # what the new rares are called
SHORTLIST = 14        # modifiers of a slot that stay in the running
ALWAYS = re.compile(r"Resistance|Rarity of Items|to (Strength|Dexterity|Intelligence|all Attributes)|maximum Life$|maximum Mana$|Movement Speed|Spirit", re.I)
CARRY = re.compile(r"Resistance|Rarity of Items|to (Strength|Dexterity|Intelligence|all Attributes)", re.I)  # needs that any slot can fill
THIN = 1.2            # how hard effective life under the least one counts, beside the 0.35 it always has
SURE = {"fight": 1, "careful": 0.5}   # how much of what a fight counts on of pool and flasks (fight_setting counted_on)
KALANDRA, ENDGAME = "Kalandra's Touch", 90
PLENTY = 1.3          # times the goal: effective life past this hardly counts
RECOVERY = 0.75       # of the life the build got back a second: effective life says nothing of a build that bleeds itself dry
FELT = 0.03           # of the score: what a jewel with chosen lines must add to be named
FURTHER = 6           # points away at most, a jewel socket such a jewel is tried in
PAY_WITH = 8          # single branches tried as the price of that socket, the weakest first
WORTH = 0.003         # a smaller gain in score isn't worth a change
UNIQUES_DEEP = 6      # uniques that get the rest of the gear fitted around them
MARTIAL = {"Bow", "Crossbow", "Spear", "Warstaff", "Talisman", "One Hand Mace", "Two Hand Mace", "One Hand Sword", "Two Hand Sword", "One Hand Axe",
           "Two Hand Axe", "Claw", "Dagger", "Flail"}


# --- what counts as better -----------------------------------------------------
def recovery(m: dict) -> float:
    """Life back a second while fighting, after what the build itself drains (Berserk's rage, Blood Magic)."""
    return m["life_regen"] + m["life_leech"] - m["life_cost_ps"] + mana_fix.EXTRA["life"]


def toughness(m: dict, need: dict) -> float:
    """What effective life counts beside its usual 0.35: more while it is under the goal, hardly at all once there is plenty."""
    goal = need.get("life", 0)
    if not goal or m["ehp"] <= 0:
        return 0.0
    return -THIN * mana_fix.math.log(max(1.0, goal / m["ehp"])) - 0.3 * mana_fix.math.log(max(1.0, m["ehp"] / (PLENTY * goal)))


def aimed(m: dict | None, need: dict) -> dict | None:
    """The numbers with the caller's own goal in the place of Full DPS (need["aims"]: tools/aims.py)."""
    return {**m, "dps": need["aims"].value(m)} if m and need.get("aims") and need["aims"].own_goal else m


def power(m: dict | None, need: dict) -> float:
    """The score without what other gear can still supply."""
    m = aimed(m, need)
    if not m or m["dps"] <= 0:
        return -1e9
    return mana_fix.math.log(m["dps"]) + 0.5 * mana_fix.math.log(max(m["move"], 0.1)) + 0.35 * mana_fix.math.log(max(m["ehp"], 1)) + toughness(m, need)


def lasting(m: dict, need: dict) -> dict:
    """The numbers with what the pool and flask add to its mana during a boss fight."""
    return {**m, "mana_regen": m["mana_regen"] + mana_fight.spare(m, need.get("fight"))}


def score(m: dict | None, need: dict) -> float:
    """mana_fix's score (damage, movement speed, effective life, and what a loadout must keep), with chaos resistance and Spirit."""
    m = aimed(m, need)
    if not m:
        return -1e9
    s = mana_fix.score(lasting(m, need), {"spirit": 0, "rarity": need["rarity"]})
    s += toughness(m, need) - (need["aims"].cost(m) if need.get("aims") else 0)
    s -= 0.02 * max(0, need["chaos"] - m["chaos_res"])
    s -= 0.002 * max(0, need["recovery"] - recovery(m))
    if any(m[a] < m[f"req_{a}"] for a in ("str", "dex", "int")):
        s -= 2.0  # no gain in damage pays for gear or gems the character can't use
    return s - (3.0 - 0.02 * m["spirit_unreserved"] if m["spirit_unreserved"] < 0 else 0)


def lacks(m: dict, need: dict) -> list[str]:
    """What a loadout must keep and doesn't."""
    out = [f"{n} resistance {m[k]:.0f}%" for n, k in (("fire", "fire_res"), ("cold", "cold_res"), ("lightning", "lightning_res")) if m[k] < 75]
    out += [f"chaos resistance {m['chaos_res']:.0f}%"] if m["chaos_res"] < need["chaos"] else []
    out += [f"rarity {m['rarity']:.0f}%"] if round(m["rarity"]) < need["rarity"] else []
    out += [f"{m[a]:.0f} {a} of {m['req_' + a]:.0f}" for a in ("str", "dex", "int") if m[a] < m["req_" + a]]
    out += [f"Spirit {m['spirit_unreserved']:.0f}"] if m["spirit_unreserved"] < 0 else []
    out += [f"life recovery {recovery(m):.0f} a second of {need['recovery']:.0f}"] if recovery(m) < 0.98 * need["recovery"] - 1 else []
    out += [f"effective life {m['ehp']:,.0f} of {need['life']:,.0f}"] if m["ehp"] < 0.98 * need.get("life", 0) else []
    full = lasting(m, need)
    out += [f"mana {mana_fix.mana_net(full):.0f} a second"] if mana_fix.mana_net(full) < 0 else []
    out += [f"life {mana_fix.life_net(m):.0f} a second"] if mana_fix.life_net(m) < 0 else []
    return out + (list(need["aims"].short(m)) if need.get("aims") else [])


# --- what a corruption or a Mageblood can give -----------------------------------


@lru_cache(None)
def corruption_mods() -> list[dict]:
    return [m for m in db.rows(ROOT / "data/item-mods/mods.jsonl") if m["generation_type"] == "corrupted" or "upgraded_corruption_mod" in m["mod_tags"]]


@lru_cache(None)
def other_corruptions(raw: str, first: bool = False, best: bool = False) -> tuple[str, ...]:
    """The corruption enchantments this item, rare or unique, could have in the place of the one it has; with first also for one that isn't corrupted
    yet. An upgraded one (Orb of Sacrifice) only where the item has one already."""
    lines = [x.strip() for x in raw.strip().split("\n")]
    pools = {p for p in obtainable.bases().get(lines[2] if len(lines) > 2 else "", []) if p}
    at = enchanted(raw)
    if not pools or len(at) > 1 or "Mirrored" in lines or not first and "Corrupted" not in lines or not any(x.startswith("Implicits:") for x in lines):
        return ()
    old = untagged(lines[at[0]]) if at else ""
    upgraded = bool(at and affix_check.upgraded_corruption([lines[at[0]]], pools))
    texts = [rolled(m["text"], best) for m in corruption_mods() if pools & set(m["pools"] or []) and ("upgraded_corruption_mod" in m["mod_tags"]) <= upgraded]
    return tuple(dict.fromkeys(t[0] for t in texts if len(t) == 1 and t[0] != old))


def enchanted(raw: str) -> list[int]:
    """Which lines are a corruption's: not a rune's, an anoint's or a unique's own."""
    lines = [x.strip() for x in raw.strip().split("\n")]
    known = {k for p in obtainable.bases().get(lines[2] if len(lines) > 2 else "", []) if p for k in affix_check.enchantments().get(p, {})}
    return [i for i, x in enumerate(lines) if "{enchant}" in x and "{rune}" not in x and "Allocates " not in x and obtainable.shape(untagged(x))[0] in known]


def without_corruption(raw: str) -> str:
    """The item as it was before it got its corruption enchantment."""
    lines, at = [x.strip() for x in raw.strip().split("\n")], enchanted(raw)
    if at:
        i = next(i for i, x in enumerate(lines) if x.startswith("Implicits:"))
        lines[i] = f"Implicits: {int(lines[i].split(':')[1]) - 1}"
        del lines[at[0]]
    return "\n".join(x for x in lines if x != "Corrupted")


def with_corruption(raw: str, line: str) -> str:
    """The item corrupted with this enchantment, in the place of the one it has."""
    lines, at = [x.strip() for x in raw.strip().split("\n")], enchanted(raw)
    if at:
        lines[at[0]] = "{enchant}" + line
    else:
        i = next(i for i, x in enumerate(lines) if x.startswith("Implicits:"))
        lines[i:i + 1] = [f"Implicits: {int(lines[i].split(':')[1]) + 1}", "{enchant}" + line]
    return "\n".join(x for x in lines if not x.startswith("Unique ID:")) + ("" if "Corrupted" in lines else "\nCorrupted")


def other_legacies(raw: str, changed: int = 2) -> list[tuple[str, ...]]:
    """Every set of Legacies that differs from this Mageblood's in at most so many: two, as a pair of one kind raises them all. Four is every set there is."""
    now = legacies(raw)
    out = {now} if now else set()
    for _ in range(changed):
        out |= {tuple(sorted((*x[:i], new, *x[i + 1:]))) for x in out for i in range(len(x)) for new in every_legacy()}
    return sorted(out - {now})


# --- an item -------------------------------------------------------------------
def fixed(raw: str, slot: str, want: aims.Aims) -> tuple | None:
    """The modifiers of this item that stay, as they are worn. None when the whole item has to: one of them can't be put on another."""
    if not any(w.kind in ("modifier", "base") for w in want.keep):
        return ()
    names = [re.sub(r"\{[^}]*\}", "", x) for x in raw.split("\n")]
    said = any(want.line_stays(slot, x) for x in names)
    made = worn_mods(raw)
    if not made:
        return None if said or want.base_stays(slot) else ()
    lines, _, mods = made
    stay = tuple({"text": m["text"], "as_is": tuple(lines[i] for i in m["lines"]), "generation_type": m["side"], "groups": list(m["groups"]), "family": "", "ilvl": 1}
                 for m in mods if any(want.line_stays(slot, re.sub(r"\{[^}]*\}", "", lines[i])) for i in m["lines"]))
    return stay if stay or not said else None


class Worn:
    """An item in a slot. One that can change has its base, runes, anoint and modifiers apart; any other is only its text."""

    def __init__(self, raw: str = "", base: dict | None = None, runes: tuple = (), anoint: str = "", mods: tuple = (), corruption: str = "", most: int = 6, grants: str = ""):
        """grants: the line of the skill its base gives, when the build uses that skill."""
        self.raw, self.base, self.runes, self.anoint, self.mods, self.corruption, self.most, self.grants = raw, base, runes, anoint, mods, corruption, most, grants

    def but(self, **k) -> Worn:
        return Worn(**{"base": self.base, "runes": self.runes, "anoint": self.anoint, "mods": self.mods, "corruption": self.corruption, "most": self.most, "grants": self.grants, **k})

    def room(self, mod: dict, without: int | None = None) -> bool:
        """Whether this modifier fits beside the others."""
        rest = [m for i, m in enumerate(self.mods) if i != without]
        side = sum(m["generation_type"] == mod["generation_type"] for m in rest)
        return len(rest) < self.most and side < (2 if self.base["item_class"] == "Jewel" else 3) + more_allowed(self.base)[mod["generation_type"]] and not {g for m in rest for g in m["groups"]} & set(mod["groups"])


class Rares(mana_fix.Gear):
    """mana_fix's modifier families, with jewels."""

    def __init__(self, ilvl: int, turned: set[str] = frozenset(), desecrated: bool = False, crafted: bool = False):
        """crafted: what only an essence or alloy puts on an item as well, marked "crafted": an item has one of those at most."""
        super().__init__(ilvl, turned)
        if crafted:
            rows = {m["id"]: m for m in db.rows(ROOT / "data/item-mods/mods.jsonl") if m["generation_type"] in ("prefix", "suffix") and m["ilvl"] <= ilvl}
            for pool, has in self.families.items():
                seen = [r for found in obtainable.pool(pool).values() for r in found]
                rolls = {r[3] for r in seen if r[0] != "essence"}
                has += [{**rows[i], "crafted": True} for i in sorted({r[3] for r in seen if r[0] == "essence"} - rolls) if i in rows]
        for m in db.rows(ROOT / "data/item-mods/mods.jsonl"):
            if desecrated and m["domain"] == "desecrated" and m["generation_type"] in ("prefix", "suffix") and m["ilvl"] <= ilvl:
                for pool in m["pools"] or []:
                    self.families.setdefault(pool, []).append(m)
            if m["domain"] != "misc" or m["generation_type"] not in ("prefix", "suffix") or m["ilvl"] > ilvl:
                continue
            for pool in m["pools"] or []:
                if pool.startswith("jewels-") and (m.get("weight_in_pool") or {}).get(pool, 1) != 0:
                    self.families.setdefault(pool, []).append(m)
        self.bases |= {b["name"]: b for b in db.where(ROOT / "data/item-bases/bases.jsonl", item_class="Jewel", release_state="released")}


def more_allowed(base: dict) -> dict[str, int]:
    """How many more or fewer prefixes and suffixes this base allows: an Absent Amulet one fewer of each."""
    text = "\n".join(i["text"] for i in base.get("implicits") or [])
    return {side: sum(int(n) for n in re.findall(rf"([+-]\d+) {side.title()} Modifiers? allowed", text)) for side in ("prefix", "suffix")}


@lru_cache(None)
def shell(pob, base: str, runes: tuple, anoint: str, grants: str = "") -> str:
    """PoB's text for the item without its modifiers. grants: the one line that says which skill it gives, in place of all its base could give."""
    raw = pob.item_text(base=base, name=NAME, runes=list(runes))["raw"].strip()
    if grants:
        lines = raw.split("\n")
        at, rest = next(i for i, x in enumerate(lines) if x.startswith("Implicits:")), [x for x in lines if "Grants Skill:" not in x]
        rest[at] = f"Implicits: {int(lines[at].split(':')[1]) - (len(lines) - len(rest)) + 1}"
        raw = "\n".join([*rest[:at + 1], grants, *rest[at + 1:]])
    if anoint:
        lines = raw.split("\n")
        at = next(i for i, x in enumerate(lines) if x.startswith("Implicits:"))
        lines[at:at + 1] = [f"Implicits: {int(lines[at].split(':')[1]) + 1}", "{enchant}Allocates " + anoint]
        raw = "\n".join(lines)
    return raw


@lru_cache(None)
def rolled(text: str, best: bool = False) -> tuple[str, ...]:
    return tuple((mana_fix.best if best else mana_fix.middle)(text).split("\n"))


@lru_cache(None)
def sockets() -> dict[str, int]:
    """{base: augment sockets it can have without corruption}: one, or two on body armour and two-handed weapons [crafting/currency#quality-sockets-gems].
    PoB's own limit counts the two a corruption and the like can add."""
    return {r["name"]: max(0, r["sockets"] - 2) for r in pob_facts.rows("bases") if r["sockets"] is not None}


@lru_cache(None)
def socketables() -> list[tuple[str, str, str, int]]:
    """(name, target, limit, level) of every rune, idol, soul core and eye whose drawback PoB counts."""
    rows = []
    for name, target, limit, level, grants in db.game().execute("select name, target, coalesce(wear_limit, ''), coalesce(level, 0), grants from socketable where obtainable != 'no' order by rowid"):
        if "destroys the item" not in grants and "do not apply" not in grants:  # Amanamu's Gaze switches off the boots' own speed, and PoB adds the two up
            rows.append((name, target, limit, level))
    return rows


@lru_cache(None)
def openers() -> set[str]:
    """The runes that let an item roll modifiers of their own."""
    return {n for (n,) in db.game().execute("select name from socketable where grants like '%can roll % modifiers%'")}


@lru_cache(None)
def opened(pool: str, rune: str, ilvl: int) -> list[dict]:
    """The best tier of each modifier that rolls on this kind of item only while the rune is in it, marked "needs": the rune."""
    found = db.game().execute("select grants from socketable where name = ? and grants like '%can roll % modifiers%'", (rune,)).fetchone()
    if not found:
        return []
    way = f"{re.search(r'can roll (.+?) modifiers', found[0], re.I)[1].lower()} tag"
    ids = {i for (i,) in db.game().execute("select modifier_id from pool_addition where pool = ? and way = ?", (pool, way))}
    best: dict[tuple, dict] = {}
    for m in db.rows(ROOT / "data/item-mods/mods.jsonl"):
        if m["id"] in ids and m["generation_type"] in ("prefix", "suffix") and m["ilvl"] <= ilvl:
            key = m["generation_type"], m["family"]
            if key not in best or m["ilvl"] > best[key]["ilvl"]:
                best[key] = {**m, "needs": rune}
    return list(best.values())


def rune_names(base: dict, level: int = 100) -> list[str]:
    """What fits this item's sockets and can be used at this character level."""
    return sorted({n for n, target, _, needs in socketables() if needs <= level and craft_rules.socket_fits(target, base["item_class"], base["class_name"])})


@lru_cache(None)
def anointable() -> set[str]:
    """The notables that have an anoint recipe; the rest can't be instilled."""
    return {r["name"] for r in db.rows(ROOT / "data/passives-1_0/passives.jsonl") if r.get("anoint")} & set(obtainable.allowed("notables"))


@lru_cache(None)
def limits() -> dict[str, str]:
    """{a rune worn once on the whole character: the kind it shares that limit with, such as Ancient Augment, or its own name}."""
    return {w: limit.removeprefix("1").strip() or n for n, _, limit, _ in socketables() if limit for w in (n, n.replace("ö", "o"))}   # PoB writes Mjölner without the dots


def copy_slot(items: dict[str, str], level: int | None, keep: set[str]) -> str:
    """The ring slot that gets Kalandra's Touch, or '' when both rings are their own: {slot: item text}, the slots that stay."""
    if (level or 0) < ENDGAME or {"Ring 1", "Ring 2"} & keep:
        return ""
    return "Ring 1" if KALANDRA in items.get("Ring 1", "") else "Ring 2"


def slot_caps(text: str) -> dict[str, int]:
    """--slot-ilvl "Boots=35, Belt=20" as {slot: item level}."""
    out = {}
    for part in (x.strip() for x in (text or "").split(",") if x.strip()):
        m = re.fullmatch(r"(.+?)\s*=\s*(\d+)", part)
        slot = m and next((s for s in RARE if s.lower() == m[1].lower()), None)
        if not slot:
            raise BadFormula(f"--slot-ilvl: {part!r}. Write a slot and its item level, such as \"Boots=35\"; the slots are {', '.join(RARE)}")
        out[slot] = int(m[2])
    return out


def rares_have_prices() -> bool:
    import item_value
    return item_value.learned()[1] is not None


@contextlib.contextmanager
def prices_read_once():
    """While this is open, item_value.value() doesn't look for newly saved prices at every item: a search prices a hundred of them."""
    import item_value
    import quick_sale
    import wearers
    with records.once(), contextlib.ExitStack() as undo:
        for module, name in ((item_value, "learned"), (item_value, "orb_prices"), (quick_sale, "saved"), (wearers, "counts")):
            read = getattr(module, name)
            undo.callback(setattr, module, name, read)
            setattr(module, name, lambda found=read(): found)
        yield


# --- the search ------------------------------------------------------------------
LATER = {"corruptions": "", "lend": False, "legacies": False, "budget": None, "price_worn": False, "campaign": False, "slot_ilvl": "", "max_mods": 6, "pick_lines": 0}   # options that tools built on Search needn't know
TRIFLE = 0.05     # divines: what a campaign character can pay for a unique or a rune
CHEAPER = (75, 60, 45)   # the item levels whose tiers a rare falls back to when the set costs too much
PRICED = 4        # cheaper versions of one slot and kind (runes, fewer modifiers, lower tiers) that are priced at a time
VAAL_PARTS = 4    # results of a Vaal Orb that guides call equally likely; one of them is an enchantment
AFFORD = 120      # seconds more that fitting the set to a budget may take


class Search:
    used: dict[str, str] = {}       # {slot: the skill the build uses that this item grants}

    def __init__(self, build: Path, loadout: str, a: argparse.Namespace):
        for name, usual in LATER.items():
            if name not in vars(a):
                setattr(a, name, usual)
        self.build, self.loadout = build, loadout
        self.aims = aims.of(a)
        self.life_from = self.unpriced = ""
        self.a, self.need = a, {"rarity": a.rarity, "chaos": a.chaos, "life": a.life, "aims": self.aims}
        self.end = time.time() + 60 * a.minutes
        self.w = mana_fix.Workers(min(os.cpu_count() or 2, 8), str(build), loadout, None)
        self.pob, self.gear, self.book = self.w.pobs[0], Rares(a.ilvl, obtainable.turned_in(build, loadout)), prices.Book()
        self.caps, self.by_level = slot_caps(a.slot_ilvl), {a.ilvl: self.gear}
        if a.campaign:
            a.ilvl = min(a.ilvl, self.w.level or a.ilvl)
        if a.life is None:      # nobody said: a finished build aims for the owner's minimum, not for all damage
            a.life = (builds.least("effective life") or 0) if (self.w.level or 0) >= ENDGAME and not a.campaign else 0
            self.life_from = f"Aiming for at least {a.life:,.0f} effective life, the owner's minimum for a finished build (--life 0 for none)" if a.life else ""
            self.need["life"] = a.life
        self.w.watch(self.aims.skills)
        self.first = self.now = self.w.base
        self.aims.check(self.first, self.pob.view().get("custom"))
        self.need["recovery"] = max(0.0, RECOVERY * recovery(self.now))
        self.need["fight"] = mana_fight.outlook(self.pob, self.w.info, SURE[a.mana], a.boss) if a.mana in SURE else None
        self.best, self.said, self.unpriced = score(self.now, self.need), [], set()
        self.offers: list[str] = []
        self.dear = False                   # --price-worn: what it wore at the start costs more than --budget
        self.no_price: set[str] = set()     # slots whose piece nobody has priced, whatever it is changed to
        self.worn: dict[str, Worn] = {}
        self.short: dict[str, list[dict]] = {}
        self.illegal: set[str] = set()  # slots that can't stay as they are
        for i in self.pob.view()["items"]:
            slot, raw = i["slot"], self.pob.describe()["items"][i["slot"]] if not self.worn else self.texts[i["slot"]]
            if not self.worn:
                self.texts = self.pob.describe()["items"]
            self.worn[slot] = Worn(raw)
        have = self.had = {s: x.raw for s, x in self.worn.items()}
        self.free = {} if a.price_worn else self.had      # what costs nothing, because it is worn already
        self.aims.refuse_missing(items=have)
        keep = self.aims.slots(have)
        self.stay = {s: fixed(raw, s, self.aims) for s, raw in have.items()}   # {slot: its modifiers that stay}
        keep |= {s for s, x in self.stay.items() if x is None}
        self.instead: dict[str, list[Worn]] = {}  # {slot: cheaper rares for a piece taken whole from another build}
        self.best_gear = not a.campaign and res_runes.minmaxed(loadout, self.w.level or 0)
        self.used = {}  # {slot: the skill the build uses that this item grants}: another base there would take the skill away, so only its modifiers change
        self.pob_main = ""
        for g in self.pob.describe()["groups"]:
            if g["main"] and g.get("source", "").startswith("Item:"):
                self.pob_main = g.get("slot")
            if g.get("slot") in RARE and g.get("source", "").startswith("Item:") and g["enabled"] and g["gems"] and (g["main"] or g["full_dps"] or len(g["gems"]) > 1 or one_of_many(self.worn[g["slot"]].raw)):
                self.used[g["slot"]] = g["gems"][0]["name"]
        keep |= {s for s in self.used if "UNIQUE" in self.worn[s].raw or self.worn[s].raw.count("Grants Skill:") != 1 or self.pob_main == s}
        self.held = keep & set(self.used)
        self.open = [s for s in self.worn if s not in keep and (s in RARE or s.startswith("Jewel ") and not re.search("Radius|Sinister Jewel socket", self.worn[s].raw))]
        self.illegal |= {s for s in self.open if cannot_exist(self.worn[s].raw, self.gear.turned)}
        self.copy = "" if a.two_rings or not self.cheap_unique(KALANDRA) else copy_slot({s: x.raw for s, x in self.worn.items()}, self.w.level, keep | {s for s in have if self.stay[s] or self.base_stays(s)})
        if self.copy:
            self.open = [s for s in self.open if s != self.copy]
            self.illegal.discard(self.copy)
            if KALANDRA not in self.worn.get(self.copy, Worn()).raw:
                self.take({self.copy: Worn(self.pob.item_text(unique=KALANDRA)["raw"])})

    def base_stays(self, slot: str) -> bool:
        return slot in self.used or self.aims.base_stays(slot)

    # measuring
    def text(self, x: Worn) -> str:
        if x.raw:
            return x.raw
        raw = "\n".join([shell(self.pob, x.base["name"], x.runes, x.anoint, x.grants), *(line for m in x.mods for line in m.get("as_is") or rolled(m["text"], self.a.best_rolls))])
        return with_corruption(raw, x.corruption) if x.corruption else raw

    def tries(self, changes: list[dict[str, Worn]]) -> list[float]:
        def items(c):
            return {"items": [{"slot": s, "raw": self.text(x)} for s, x in c.items()]}
        self.got = self.w.map([items(c) for c in changes])
        return [score(m, self.need) for m in self.got]

    def take(self, change: dict[str, Worn]) -> None:
        self.now = self.w.apply({"items": [{"slot": s, "raw": self.text(x)} for s, x in change.items()]})
        self.worn.update(change)
        self.best = score(self.now, self.need)

    def better(self, changes: list[dict[str, Worn]]) -> bool:
        """Make the best of these changes, if it beats what is worn."""
        got = self.tries(changes) if changes else []
        if not got or max(got) <= self.best + WORTH:
            return False
        self.take(changes[got.index(max(got))])
        return True

    @property
    def late(self) -> bool:
        return time.time() > self.end

    # one slot
    def level_of(self, slot: str) -> int:
        """The item level this slot's gear may have."""
        return min(self.a.ilvl, self.caps.get(slot, self.a.ilvl))

    def rares(self, ilvl: int) -> Rares:
        if ilvl not in self.by_level:
            self.by_level[ilvl] = Rares(ilvl, self.gear.turned)
        return self.by_level[ilvl]

    def families(self, slot: str, x: Worn) -> list[dict]:
        return [m for m in self.rolls(x, self.level_of(slot)) if not self.aims.no("modifier", m["text"], slot)]

    def rolls(self, x: Worn, ilvl: int) -> list[dict]:
        """What this item can roll at this item level, with what a rune in it opens."""
        return [*self.rares(ilvl).families.get(x.base["mod_pool"], []), *(m for r in sorted(set(x.runes)) for m in opened(x.base["mod_pool"], r, ilvl))]

    def shortlist(self, slot: str, x: Worn) -> list[dict]:
        """The slot's best modifiers, without those whose rune isn't in it any more."""
        return [m for m in self.short[slot, x.base["mod_pool"]] if m.get("needs", "") in ("", *x.runes)]

    def rebuild(self, slot: str, x: Worn) -> tuple[float, Worn]:
        """The item from nothing: the best modifier beside those already on it, six times over. Sets the slot's shortlist."""
        x = x.but(mods=self.stay.get(slot) or ())
        rows = [m for m in self.families(slot, x) if x.room(m)]
        alone = self.tries([{slot: x.but(mods=(*x.mods, m))} for m in rows])
        order = [m for _, m in sorted(zip(alone, rows), key=lambda p: -p[0])]
        short = order[:SHORTLIST] + [m for m in order[SHORTLIST:] if ALWAYS.search(m["text"])]
        best = -1e9 if rows else self.tries([{slot: x}])[0]
        while True:
            fits = [m for m in short if x.room(m)]
            if not fits:
                break
            got = self.tries([{slot: x.but(mods=(*x.mods, m))} for m in fits])
            best = max(got)
            x = x.but(mods=(*x.mods, fits[got.index(best)]))
        self.short[slot, x.base["mod_pool"]] = short
        return best, x

    def nearest(self, name: str) -> dict | None:
        """The base a rare can have in place of this one, which none can: the same kind and modifiers, of the highest level the character can wear."""
        row = next(iter(db.where(ROOT / "data/item-bases/bases.jsonl", name=name)), None) or {}
        return max((b for b in self.gear.bases.values() if b["mod_pool"] == row.get("mod_pool") and b["item_class"] == row.get("item_class") and b["drop_level"] <= (self.w.level or 100)),
                   key=lambda b: b["drop_level"], default=None)

    def start(self, slot: str) -> Worn | None:
        """The slot's item as one that can change: its own base, runes and anoint, no modifiers yet."""
        raw = self.worn[slot].raw
        lines = [x.strip() for x in raw.strip().split("\n")]
        base = self.gear.bases.get(lines[2]) if len(lines) > 2 else None
        if not base and len(lines) > 2 and "RARE" in lines[0] and lines[2] in obtainable.never_rare():
            base = self.nearest(lines[2])   # a unique's own base, left on a rare by a build that wore the unique
            self.illegal.add(slot)
        if not base or not self.gear.families.get(base["mod_pool"]):
            return None
        anoint = next((m[1] for x in lines if (m := re.search(r"\}Allocates (.+)$", x))), "")
        runes, once = [], self.once(slot)
        if self.a.no_corrupted and "Corrupted" in lines and "UNIQUE" not in lines[0]:
            self.illegal.add(slot)
        for r in (x[6:] for x in lines if x.startswith("Rune: ") and x != "Rune: None"):
            if self.best_gear and r in res_runes.given() and not self.aims.runes_stay(slot):
                r = self.defence(base) or r      # its modifiers are chosen with that socket free, so they bring the resistance
            if limits().get(r) in once:  # a copied item brought a rune the character may wear once
                r = next(n for n in rune_names(base) if n not in limits())
                self.illegal.add(slot)
            once.add(limits().get(r, ""))
            runes.append(r)
        if not self.aims.runes_stay(slot) and (more := sockets().get(base["name"], 0) - len(runes)) > 0:   # typed without them: an orb adds them
            free = self.best_gear and self.defence(base) or next((n for n in rune_names(base, self.w.level or 100) if n not in limits() and not self.aims.no("rune", n) and self.cheap("runes", n)), None)
            runes += [free] * more if free else []
        grants = next((x for x in lines if "Grants Skill:" in x), "") if slot in self.used else ""
        return Worn(base=base, anoint=anoint, runes=tuple(runes), most=self.a.max_mods, grants=grants)

    def defence(self, base: dict) -> str:
        """The Iron Rune for this item, or another defensive one where none fits."""
        names = [n for n in res_runes.defensive(base["item_class"], base["class_name"], self.w.level or 100) if not self.aims.no("rune", n) and self.cheap("runes", n)]
        return next((n for n in names if "Iron" in n), names[0] if names else "")

    def no_rune(self, name: str) -> bool:
        """Whether this rune isn't to be tried: one for resistance in the best gear while the caps hold without it (the owner, 2027-01-01)."""
        return self.aims.no("rune", name) or self.best_gear and not res_runes.needed(name, self.now, self.a.chaos)

    def once(self, slot: str, i: int = -1) -> set[str]:
        """The once-only kinds of rune worn elsewhere than in this socket (without i: than on this item)."""
        return {limits()[r] for s, y in self.worn.items() for j, r in enumerate(y.runes or re.findall(r"^Rune: (.+)$", y.raw, re.M))
                if r in limits() and (s != slot or i not in (-1, j))}

    def bases(self, slot: str, x: Worn) -> list[Worn]:
        """The item on its own base, and on the two other bases of its kind that do most for the build."""
        level = min(self.w.level or 100, self.caps.get(slot, 100))
        others = [] if self.base_stays(slot) else [b for b in self.gear.bases.values() if b["item_class"] == x.base["item_class"] and b is not x.base and (not self.stay.get(slot) or b["mod_pool"] == x.base["mod_pool"]) and b["drop_level"] <= level
                  and self.gear.families.get(b["mod_pool"])]
        tried = []
        for b in others:
            try:
                shell(self.pob, b["name"], x.runes, x.anoint)
                tried.append(x.but(base=b))
            except PobError:
                continue  # PoB lacks the base, or a rune doesn't work on it
        got = self.tries([{slot: t} for t in tried])
        return [x, *(t for _, t in sorted(zip(got, tried), key=lambda p: -p[0])[:0 if self.a.quick else 2])]

    def fit(self, slot: str) -> None:
        """Swap one modifier of the slot at a time while it helps."""
        x = self.worn[slot]
        while not x.raw and not self.late:
            rows = self.shortlist(slot, x)
            if not self.better([{slot: x.but(mods=tuple(m if j == i else y for j, y in enumerate(x.mods)))}
                                for i in range(len(x.mods)) if "as_is" not in x.mods[i] for m in rows if m not in x.mods and x.room(m, i)]):
                return
            x = self.worn[slot]

    def carry(self) -> bool:
        """Move a needed line (a resistance, rarity, an attribute) to another slot, when what takes its place is worth more."""
        live = [s for s in self.open if not self.worn[s].raw and not s.startswith("Jewel")]
        changes = []
        for a in live:
            x = self.worn[a]
            for i, need in enumerate(x.mods):
                if "as_is" in need or not CARRY.search(need["text"]):
                    continue
                into = [m for m in self.shortlist(a, x) if m not in x.mods and x.room(m, i)][:3]
                for b in (s for s in live if s != a):
                    y = self.worn[b]
                    same = next((m for m in self.shortlist(b, y) if m["family"] == need["family"]), None)
                    if not same or same in y.mods:
                        continue
                    changes += [{a: x.but(mods=tuple(m if j == i else z for j, z in enumerate(x.mods))),
                                 b: y.but(mods=tuple(same if j == k else z for j, z in enumerate(y.mods)))}
                                for m in into for k in range(len(y.mods)) if "as_is" not in y.mods[k] and not CARRY.search(y.mods[k]["text"]) and y.room(same, k)]
        return self.better(changes)

    def cheap(self, key: str, name: str) -> bool:
        row = self.book.rows.get(f"{key}/{name}".lower())
        paid = self.bill_of_rune(name) if key == "runes" else self.book.price(row["key"]) if row else float("inf")
        if paid < float("inf"):
            return paid <= self.a.max_divines
        if self.a.campaign or self.a.budget is not None:
            return False
        self.unpriced.add(name)
        return True

    def opens(self, x: Worn, i: int) -> bool:
        """Whether a modifier on this item rolls only while the rune in this socket is there ("Can roll Chronomancy modifiers")."""
        if x.runes[i] not in openers():
            return False
        shut = lambda y: len(obtainable.check_item(self.text(y)))  # noqa: E731
        return shut(x.but(runes=(*x.runes[:i], *x.runes[i + 1:]))) > shut(x)

    def runes(self, slot: str) -> None:
        x = self.worn[slot]
        for i in range(0 if self.aims.runes_stay(slot) else len(x.runes)):
            if self.opens(x, i):
                continue
            once = self.once(slot, i)
            options = []
            for n in rune_names(x.base, self.w.level or 100):
                if limits().get(n) in once or n == x.runes[i] or self.no_rune(n) or not self.cheap("runes", n):
                    continue
                new = x.but(runes=(*x.runes[:i], n, *x.runes[i + 1:]))
                try:
                    self.text(new)
                    options.append({slot: new})
                except PobError:
                    continue
            if self.better(options):
                x = self.worn[slot]
        self.open_up(slot)

    def open_up(self, slot: str) -> None:
        """Try each rune that opens modifiers of its own together with the best one or two of them: alone it does next to nothing (2027-01-02: Kolr's Hunt)."""
        x, options = self.worn[slot], []
        for i in range(0 if self.aims.runes_stay(slot) else len(x.runes)):
            for n in openers() & set(rune_names(x.base, self.w.level or 100)) - set(x.runes):
                if self.opens(x, i) or limits().get(n) in self.once(slot, i) or self.no_rune(n) or not self.cheap("runes", n):
                    continue
                new, rows = x.but(runes=(*x.runes[:i], n, *x.runes[i + 1:])), [m for m in opened(x.base["mod_pool"], n, self.level_of(slot)) if not self.aims.no("modifier", m["text"], slot)]
                for _ in range(2):
                    ways = [new.but(mods=(*new.mods, m)) for m in rows if new.room(m)]
                    ways += [new.but(mods=tuple(m if j == k else y for j, y in enumerate(new.mods))) for k, was in enumerate(new.mods) if "as_is" not in was and "needs" not in was for m in rows if m not in new.mods and new.room(m, k)]
                    if not ways or self.late:
                        break
                    got = self.tries([{slot: w} for w in ways])
                    new = ways[got.index(max(got))]
                    options.append({slot: new})
        if self.better(options):
            x, key = self.worn[slot], (slot, self.worn[slot].base["mod_pool"])
            self.short[key] = [*(m for m in self.short.get(key, []) if "needs" not in m), *(m for r in x.runes for m in opened(key[1], r, self.level_of(slot)) if not self.aims.no("modifier", m["text"], slot))]

    def anoint(self) -> None:
        """The best notable an anoint can give: only those with a recipe."""
        x = self.worn.get("Amulet")
        if x and not x.raw and "Amulet" in self.open and not self.aims.anoint_stays():
            nodes, taken = make_build.tree_data()["nodes"], {n["name"] for n in self.pob.view()["nodes"]}
            names = {n["name"] for i in tree_path.main_graph(nodes) for n in [nodes[i]] if n.get("isNotable")
                     and not self.aims.names_passive(i, "\n".join([n["name"], *tree_path.stats(n)]), ban=True)}
            self.better([{"Amulet": x.but(anoint=n)} for n in sorted(names & anointable() - taken)])

    def uniques(self) -> None:
        """Try each unique with the gear as it is; fit the other slots round the best few, and keep one that ends up ahead."""
        hands = {"Weapon 1": "", "Weapon 2": "", **{i["slot"]: i["type"] for i in self.pob.view()["items"]}}
        rows = []
        for name, slot, kind in skill_test.uniques(self.w.level or 0):
            if slot in self.open and slot in self.worn and not self.stay.get(slot) and not self.base_stays(slot) and not self.aims.no("item", name) and name.lower() not in self.worn[slot].raw.lower():
                try:
                    change = skill_test.put_on(self.pob, name, slot, kind, hands)
                except PobError:
                    continue
                if len(change) == 1:
                    raw = change[0]["raw"]
                    rows.append((name, slot, self.right_copy(slot, raw) if legacies(raw) else raw))
        self.tries([{s: Worn(raw)} for _, s, raw in rows])
        # what resistances and rarity it costs, other slots may give back: rank by the rest
        plain = [power(m, self.need) for m in self.got]
        bar = power(self.now, self.need)
        done = 0
        for p, (name, slot, raw) in sorted(zip(plain, rows), key=lambda r: -r[0]):
            if done >= UNIQUES_DEEP or p <= bar + WORTH or self.late:
                break
            if not self.cheap_unique(name, raw):
                continue
            done += 1
            before, was = dict(self.worn), self.best
            self.take({slot: Worn(raw)})
            for s in self.open:
                if s != slot:
                    self.fit(s)
            self.carry()
            if self.best <= was + WORTH:
                self.take({s: x for s, x in before.items() if x is not self.worn[s]})
                if abs(self.best - was) > WORTH:
                    self.reopen()

    def right_copy(self, slot: str, raw: str) -> str:
        """The Mageblood to try: any Legacies with --legacies, else the copy that does most here of those really for sale."""
        if self.a.legacies:
            return self.best_legacies(slot, raw)
        if not (sets := unique_copies.copies(raw)):
            return raw
        got = [power(m, self.need) for m in self.w.map([{"items": [{"slot": slot, "raw": x}]} for x in sets])]
        return sets[got.index(max(got))]

    def best_legacies(self, slot: str, raw: str) -> str:
        """A Mageblood with the Legacies that do most beside the gear as it is, whatever other slots must still mend."""
        best = power(self.w.map([{"items": [{"slot": slot, "raw": raw}]}])[0], self.need)
        while not self.late:
            sets = other_legacies(raw)
            got = [power(m, self.need) for m in self.w.map([{"items": [{"slot": slot, "raw": with_legacies(raw, x)}]} for x in sets])]
            if not got or max(got) <= best + WORTH:
                break
            best, raw = max(got), with_legacies(raw, sets[got.index(max(got))])
        return raw

    def corrupt(self) -> None:
        """The corruption enchantment that does most on each item, and the Legacies of a Mageblood."""
        for slot in self.open:
            x = self.worn[slot]
            raw = self.text(x)
            if self.a.legacies and not self.late:
                for changed in (2, 4):       # pairs first, as often as one helps, then every set of four once: about 2,400
                    while not self.late and self.better([{slot: Worn(with_legacies(raw, p))} for p in other_legacies(raw, changed)]):
                        raw = self.text(x := self.worn[slot])
            if self.a.corruptions and not self.late:
                lines = [c for c in other_corruptions(raw, self.a.corruptions == "all", self.a.best_rolls) if not self.aims.no("modifier", c, slot)]
                if not any(self.aims.line_stays(slot, untagged(raw.strip().split("\n")[i])) for i in enchanted(raw)):
                    self.better([{slot: Worn(with_corruption(raw, c)) if x.raw else x.but(corruption=c)} for c in lines])

    def pick_lines(self, name: str) -> tuple[str, list[tuple[str, str, dict]]] | None:
        """(slot, [(the line added, jewel, PoB's numbers) with its best line, its best two, ...]) for a unique jewel whose lines differ from copy to copy, each line the one
        that does most beside the gear as it is. It goes where it is worn, or in the place of the jewel that does least. None when no jewel may go."""
        raw = self.pob.item_text(unique=name)["raw"]
        if self.a.best_rolls:
            raw = raw.replace("{range:0.5}", "{range:1}")
        free = [s for s in self.open if s.startswith("Jewel ") and not self.stay.get(s) and not self.base_stays(s)
                and not any(n in self.text(self.worn[s]) for n in unique_copies.PICKED if n != name)]
        if not free or self.aims.no("item", name):
            return None
        beside = {s: Worn(x) for s, x in affix_check.tagged({s: self.text(w) for s, w in self.worn.items()}).items()} if name == "Pale Sovereign's Demand" else {}
        empty = self.tries([{s: Worn(unique_copies.with_lines(raw, []))} for s in free])
        slot = next((s for s in free if name in self.text(self.worn[s])), free[empty.index(max(empty))])
        places, picks, out = unique_copies.choices(raw), [], []
        while places:
            sets = [(k, line) for k, place in enumerate(places) for line in place if line not in picks and not self.aims.no("modifier", untagged(line), slot)]
            got = self.tries([{**beside, slot: Worn(unique_copies.with_lines(raw, [*picks, line]))} for _, line in sets])
            if not got or out and max(got) <= score(out[-1][2], self.need) + WORTH / 2:
                break
            at = got.index(max(got))
            places.pop(sets[at][0])
            picks.append(sets[at][1])
            out.append((picks[-1], unique_copies.with_lines(raw, picks), self.got[at]))
        return (slot, out) if out else None

    def picked_jewels(self) -> None:
        """Try those jewels. --pick-lines N wears the ones that gain with their best N lines; else `offers` says what they would do."""
        self.offers = []
        for name in unique_copies.PICKED:
            try:
                found = self.pick_lines(name)
            except PobError:
                continue
            if not found:
                continue
            slot, rows = found
            if not self.a.pick_lines and name not in self.text(self.worn[slot]):
                for n, at in ((1, "its best line"), (len(rows), f"all {len(rows)} lines"))[:1 + (len(rows) > 1)]:
                    if (new := self.further(name, rows[n - 1][1])) and score(new[0], self.need) > max(self.best + FELT, score(rows[n - 1][2], self.need) + WORTH):
                        self.offers.append(f"{name} with {at}: {new[0]['dps'] / max(self.now['dps'], 1) - 1:+.0%} damage, {new[0]['ehp'] / max(self.now['ehp'], 1) - 1:+.0%} effective life, {new[1]}")
            most = self.a.pick_lines
            if most and score(rows[:most][-1][2], self.need) > self.best + WORTH:
                self.take({slot: Worn(rows[:most][-1][1])})
                continue
            if not most and score(rows[-1][2], self.need) > self.best + FELT:
                def says(line: str, _: str, m: dict) -> str:
                    return f"{mana_fix.middle(untagged(line.replace(chr(10), ' / ')))}: {m['dps'] / max(self.now['dps'], 1) - 1:+.0%} damage, {m['ehp'] / max(self.now['ehp'], 1) - 1:+.0%} effective life"
                self.offers.append(f"{name} in {slot}, its lines one by one: " + "; ".join(says(*r) for r in rows))

    def further(self, name: str, raw: str) -> tuple[dict, str] | None:
        """(PoB's numbers, in words how) with this jewel in the best socket the tree doesn't have yet, at most FURTHER points away, paid for with the branches that give a point least."""
        nodes, view = tree_path.load_tree(), self.pob.view()
        on = small_passives.OnBuild(self.pob, nodes, self.w.info["context"]["class"], {n["id"] for n in view["nodes"] if not n.get("granted")})
        paths = {v: p for v, p in small_passives.ways(on.graph, on.tree | {on.start}, FURTHER, on.barred).items() if tree_path.kind(nodes[v]) == "jewel socket" and nodes[v].get("name") == "Jewel Socket"}
        taken = {s: self.worn[f"Jewel {s}"] for s in on.tree if f"Jewel {s}" in self.worn}
        ends = {i for i in on.tree if tree_path.kind(nodes[i]) in tree_path.WHOLE}
        branches = [b for _, b, _ in small_passives.weakest(on.scores, on.graph, on.start, on.tree, ends, [])[0]
                    if not any(f"Jewel {i}" not in self.open or self.stay.get(f"Jewel {i}") or self.base_stays(f"Jewel {i}") for i in b if i in taken) and not any(self.aims.names_passive(i, "\n".join(tree_path.stats(nodes[i]))) for i in b)]
        jobs = []
        for v, path in paths.items():
            piles, pile = [b for b in branches if len(b) >= len(path)][:PAY_WITH], set()
            for b in branches:       # several small ones together
                pile = pile | b
                if len(pile) >= len(path):
                    piles.append(pile)
                    break
            jobs += [(v, path, gone) for gone in piles if set(path) <= tree_path.connected(on.graph, on.start, on.tree - gone | set(path) | {on.start})]
        got = self.w.map([{"add": p, "remove": sorted(gone), "items": [{"slot": f"Jewel {v}", "raw": raw}]} for v, p, gone in jobs])
        best = max((x for x in zip(got, jobs) if x[0]), key=lambda x: score(x[0], self.need), default=None)
        if not best:
            return None
        m, (v, path, gone) = best
        return m, (f"in a new jewel socket {len(path)} point{'s' * (len(path) > 1)} away ({v}), for which {on.big(gone)} ({len(gone)}) goes. "
                   f"See it: try_out.py \"passive: +{v}; item: Jewel {v} = {name}\" --pay dps, then its lines")

    def once_more(self) -> None:
        """Each rare from nothing again, now that the others are good: the first time round it was judged beside a weak set."""
        for slot in self.open:
            x = self.worn[slot]
            if x.raw or self.late:
                continue
            got, new = self.rebuild(slot, x)
            if got > self.best + WORTH:
                self.take({slot: new})

    # the price of the set
    def bill(self, slot: str, x: Worn) -> tuple[float | None, str]:
        """(divines or None, what it is made of) of this item: nothing for what the loadout wore already."""
        import upgrades   # it is built on this module
        raw = self.text(x)
        if raw.strip() == self.free.get(slot, "").strip():
            return 0.0, "worn now"
        if raw.startswith("Rarity: UNIQUE"):
            name = raw.split("\n")[1].strip()
            paid = obtainable.dearest(self.book, name, mine=not getattr(self.a, "not_owned", False), raw=raw)
            if name in unique_copies.PICKED:    # the cheapest copy's price says nothing about one with a line you name
                paid, name = None, f"{name} with the lines named above: search for one"
            parts = [(paid[0] if paid else None, name if paid or not legacies(raw) else f"{name}: {unique_copies.ask(raw)[1]}")]
        else:
            # runes and the anoint have a price of their own, and the same item with others needn't be priced again
            head, implicits, body = upgrades.split(raw)
            raw = upgrades.join([y for y in head if not y.startswith("Rune:")], [y for y in implicits if "{rune}" not in y and "}Allocates " not in y], body)
            got = upgrades.reckon(raw, tuple(self.pob.weapon_damage(raw)) if slot.startswith("Weapon") else ())
            parts = [(got["divine"], f"a rare, {got['low']:.2g} to {got['high']:.2g}") if got else (None, f"a {'magic item' if 'Rarity: MAGIC' in raw else 'rare'} nobody has priced")]
        if wanted := self.corruption_copies(slot, self.text(x)):
            paid, said = parts[0]
            parts = [(paid and paid * wanted, f"{said}, times {wanted} copies until one has that corruption (misses count as worth nothing)")]
        old = re.findall(r"^Rune: (.+)$", self.free.get(slot, ""), re.M) if raw.startswith("Rarity: UNIQUE") else []
        for rune in x.runes or [r for r in re.findall(r"^Rune: (.+)$", raw, re.M) if r != "None" and r not in old]:
            paid = self.bill_of_rune(rune)
            parts.append((paid if paid < float("inf") else None, rune))
        if x.anoint and "Allocates " + x.anoint not in self.free.get(slot, ""):
            keys = [next((k for k in self.book.rows if upgrades.EMOTION.fullmatch(k) and k.endswith(" " + e.lower())), None) for e in upgrades.recipes().get(x.anoint, [])]
            parts.append((sum(self.book.price(self.book.rows[k]["key"]) for k in keys) if keys and all(keys) else None, f"anoint {x.anoint}"))
        return (None if any(p is None for p, _ in parts) else sum(p for p, _ in parts)), ", ".join(said + ("" if p is not None else " (no price)") for p, said in parts)

    def corruption_copies(self, slot: str, raw: str) -> int:
        """How many copies must be corrupted, on average, for the enchantment this item has: a Vaal Orb gives one in a quarter of its results, and
        each the base can get is as likely as the next [crafting/corruption]. 0 when it has none, or the one worn now."""
        import upgrades
        lines, had = [y.strip() for y in raw.strip().split("\n")], {y.strip() for y in self.had.get(slot, "").split("\n")}
        at = enchanted(raw)
        if not at or lines[at[0]] in had:
            return 0
        return VAAL_PARTS * max([len({m["family"] for m in upgrades.enchantments().get(p, [])}) for p in obtainable.bases().get(lines[2], []) if p], default=0)

    def lucky(self) -> tuple[dict[str, int], dict]:
        """({slot: copies it takes on average until one has the new corruption}, PoB's numbers without those corruptions)."""
        copies = {slot: n for slot, x in self.worn.items() if (n := self.corruption_copies(slot, self.text(x)))}
        if not copies:
            return {}, self.now
        self.tries([{slot: Worn(without_corruption(self.text(self.worn[slot]))) for slot in copies}])
        return copies, self.got[0]

    def cost(self, change: dict[str, Worn] | None = None) -> float:
        """What the whole set costs with this change, without the pieces nobody can price (no_price); infinite when another has none."""
        rows = [self.bill(s, x)[0] for s, x in {**self.worn, **(change or {})}.items() if s not in self.no_price]
        return float("inf") if None in rows else sum(rows)

    def lower(self, slot: str, x: Worn) -> list[Worn]:
        """The same item with the tiers of lower item levels."""
        out = []
        for ilvl in CHEAPER:
            if ilvl < self.level_of(slot):
                rows = {(m["generation_type"], m["family"]): m for m in self.rolls(x, ilvl)}
                low = tuple(m if "as_is" in m else rows.get((m["generation_type"], m["family"])) for m in x.mods)
                out.append(x.but(mods=tuple(m for m in low if m)))
        return out

    def rebuilt_at(self, slot: str, x: Worn, ilvl: int) -> list[Worn]:
        """The best item from nothing at this item level, and the same with only its first 3, 4 and 5 modifiers: fewer cost less."""
        if ilvl >= self.level_of(slot):
            return []
        was = self.caps.get(slot)
        self.caps[slot] = ilvl
        _, x = self.rebuild(slot, x)
        del self.caps[slot]
        if was is not None:
            self.caps[slot] = was
        return [x.but(mods=x.mods[:n]) for n in (3, 4, 5) if n < len(x.mods)] + [x]

    def cheaper(self, slot: str) -> list[Worn]:
        """What this slot could wear for less: the item of now, lower tiers, a cheaper rune, no anoint."""
        x, out = self.worn[slot], []
        if self.had.get(slot) and slot not in self.illegal:
            out.append(Worn(self.had[slot]))
        if x.raw:   # another build's piece as it is: a rare of lower tiers made for this one
            return out + self.instead.get(slot, [])
        unknown = [i for i, r in enumerate(x.runes) if self.bill_of_rune(r) == float("inf")]
        if not unknown:   # a rune nobody has priced goes first: with it no version of the item has a price
            out += self.lower(slot, x)
            out += [x.but(mods=(*x.mods[:i], *x.mods[i + 1:])) for i, m in enumerate(x.mods) if "as_is" not in m]
        for i, r in enumerate(x.runes):
            if unknown and i != unknown[0] or self.opens(x, i):
                continue
            price = self.bill_of_rune(r)
            new = sorted((n for n in rune_names(x.base, self.w.level or 100) if n not in limits() and self.bill_of_rune(n) < price / 2 and not self.no_rune(n)), key=self.bill_of_rune)[:6]
            for n in new if price > 0 else ():
                try:
                    self.text(y := x.but(runes=(*x.runes[:i], n, *x.runes[i + 1:])))
                    out.append(y)
                except PobError:
                    continue
        return out + ([x.but(anoint="")] if x.anoint else [])

    def bill_of_rune(self, name: str) -> float:
        """The saved price of a rune, idol, soul core or eye; endless without one."""
        return (obtainable.rune_price(self.book, name) or (float("inf"),))[0]

    def to_budget(self) -> None:
        if self.a.campaign or rares_have_prices():
            with prices_read_once():
                self.afford()
        else:   # every piece it took would go back for having no price, and the worn gear is no answer to what the money buys
            self.unpriced = "WARNING: this copy has too few saved listings to price a rare, so the budget wasn't looked at: this is the best set at any price. "\
                            "Save listings first (tools/listings.py), or price the set yourself"

    def afford(self) -> None:
        """Give up what does least for its price until the set costs no more than --budget, then mend what fits in the money."""
        self.end = max(self.end, time.time()) + AFFORD
        lent = {s: x for s, w in self.worn.items() if s in self.open and w.raw and w.raw.strip() != self.free.get(s, "").strip() and (x := self.start(s))}
        self.instead = {s: [y for ilvl in CHEAPER for y in self.rebuilt_at(s, x.but(anoint=""), ilvl)] for s, x in lent.items()}
        made = {s: x for s, x in self.worn.items() if s in self.open and not x.raw} | lent
        self.no_price = {s for s, x in self.worn.items() if s not in self.open and s != self.copy and self.bill(s, x)[0] is None}
        while (now := self.cost()) > self.a.budget:
            prices = {s: self.bill(s, x)[0] for s, x in self.worn.items() if s not in self.no_price}
            unknown = {s for s, paid in prices.items() if paid is None}
            tried = [(slot, x) for slot, paid in prices.items() if (slot in unknown if unknown else paid != 0) and (slot in self.open or slot == self.copy) for x in self.cheaper(slot)]
            rows, seen = [], {}
            for score_, (slot, x) in sorted(zip(self.tries([{s: x} for s, x in tried]), tried), key=lambda r: -r[0]) if tried else ():
                was = self.worn[slot]
                kind = slot, "whole" if x.raw or was.raw else "runes" if x.mods == was.mods else "fewer" if len(x.mods) < len(was.mods) and set(m["text"] for m in x.mods) <= set(m["text"] for m in was.mods) else "tiers"
                seen[kind] = seen.get(kind, 0) + 1   # each kind by itself: a cheaper rune always scores best, and would keep the lower tiers from being looked at
                if seen[kind] <= (1 if self.late else PRICED) or self.text(x) == self.had.get(slot):   # item_value.py takes half a second for one
                    new, dear = self.bill(slot, x)[0], prices[slot]
                    if new is not None and (dear is None or new < dear):
                        rows.append((slot, x, None if dear is None else dear - new, score_))
            if not rows and unknown:    # nothing it could wear there has a price: that piece is named in the bill, and the others don't pay for it (2027-01-01: all gear gone for a magic flask)
                self.no_price |= unknown
                continue
            if not rows:
                break
            over = now - self.a.budget
            # what has no price goes first; of the rest, the least score lost for a divine saved
            slot, x, *_ = max(rows, key=lambda r: (r[2] is None, r[3] if r[2] is None else min(r[2], over) / max(0.001, self.best - r[3])))
            self.take({slot: x})
        # A slot that went back to the item of now may do with a cheaper rare than the one it lost: made anew from low tiers, beside the set as it is
        poor = {s: [y for ilvl in (*CHEAPER, 30) for y in self.rebuilt_at(s, x.but(runes=(), anoint=""), ilvl)] for s, x in made.items() if self.worn[s].raw}
        self.end = max(self.end, time.time() + AFFORD / 4)
        while not self.late:
            changes = [{s: y} for s, rows in poor.items() if self.worn[s].raw for y in rows]
            for slot in (s for s in self.open if not self.worn[s].raw):
                x = self.worn[slot]
                tiers = [m for ilvl in (*CHEAPER, self.level_of(slot)) if ilvl <= self.level_of(slot) for m in self.rolls(x, ilvl) if not self.aims.no("modifier", m["text"], slot)]
                changes += [{slot: x.but(mods=tuple(m if j == i else y for j, y in enumerate(x.mods)))} for i in range(len(x.mods)) if "as_is" not in x.mods[i] for m in tiers if m not in x.mods and x.room(m, i)]
                changes += [{slot: x.but(mods=(*x.mods, m))} for m in tiers if x.room(m)]
            got = self.tries(changes) if changes else []
            order = [c for s, c in sorted(zip(got, changes), key=lambda p: -p[0]) if s > self.best + WORTH][:12]
            pick = next((c for c in order if self.cost(c) <= self.a.budget), None)
            if not pick:
                break
            self.take(pick)

    def reopen(self) -> None:
        """Start PoB again on the build as it is worn now: some uniques (one that grants a skill) leave the old one in another state."""
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "worn.xml"
            write(self.build, self.loadout, self, file)
            checks = self.w.checks
            self.w.close()
            self.w = mana_fix.Workers(len(self.w.pobs), str(file), self.loadout, None)
        self.w.watch(self.aims.skills)
        self.w.checks, self.pob, self.now = checks, self.w.pobs[0], self.w.base
        self.best = score(self.now, self.need)

    def cheap_unique(self, name: str, raw: str = "") -> bool:
        paid = obtainable.dearest(self.book, name, mine=not getattr(self.a, "not_owned", False), raw=raw)
        if not paid and (self.a.campaign or self.a.budget is not None):
            return False
        if not paid:
            self.unpriced.add(name)
        return not paid or paid[0] <= self.a.max_divines

    def round(self) -> None:
        """Fit every slot, and move needs between slots, until nothing helps."""
        while not self.late:
            was = self.best
            for slot in self.open:
                self.fit(slot)
            while not self.late and self.carry():
                pass
            if self.best <= was + WORTH:
                return

    def tell(self, step: str) -> None:
        m = self.now
        print(f"{time.time() - self.began:4.0f} s  {step:<34} {m['dps']:>13,.0f} Full DPS, {m['ehp']:,.0f} effective life" + (f"; short of {', '.join(lacks(m, self.need))}"
              if lacks(m, self.need) else ""), file=sys.stderr, flush=True)

    def lendable(self, slot: str, raw: str) -> bool:
        """Whether this item of another build keeps the search's own limits: its item level, the kind of weapon, and no corrupted rare where those can't be had."""
        level = re.search(r"^Item Level: (\d+)", raw, re.M)
        if slot.startswith("Weapon"):   # another kind of weapon can take skills away that no number here shows
            kinds = [(self.gear.bases.get(next(iter(t.strip().split("\n")[2:3]), "").strip()) or {}).get("item_class") for t in (raw, self.worn[slot].raw)]
            if None in kinds or kinds[0] != kinds[1]:
                return False
        return "Rarity: UNIQUE" in raw or not (self.a.no_corrupted and re.search(r"^Corrupted", raw, re.M)) and (not level or int(level[1]) <= self.level_of(slot))

    def borrow(self) -> None:
        """Start from the gear of the saved endgame loadout that does most here. One slot at a time from bare gear stops at a poor set, as
        no single piece shows what a whole set does. Only a start: the search then changes every slot that is open."""
        sets = []
        for file, loadout in skill_test.donors():
            if file.resolve() == Path(self.a.build).resolve():
                continue
            with contextlib.suppress(make_build.BadPlan, StopIteration, OSError):
                has = next(x for x in make_build.plan_of(file)["loadouts"] if x["name"] == loadout)["items"]
                new = {s: raw for s in self.open if s in RARE and (raw := has.get(s, "").strip()) and "Grants Skill" not in raw and self.lendable(s, raw) and not self.stay.get(s) and not self.base_stays(s)
                       and ("Rarity: UNIQUE" not in raw or self.cheap_unique(raw.split("\n")[1].strip(), raw))}
                hands = {s for s in ("Weapon 1", "Weapon 2") if s in self.worn}
                plain = {s: Worn(raw) for s, raw in new.items() if s not in hands}
                sets.append((file, plain))
                if hands and hands <= new.keys():
                    sets.append((file, {s: Worn(raw) for s, raw in new.items()}))
        sets = [(f, x) for f, x in sets if x]
        got = self.tries([x for _, x in sets]) if sets else []
        for k in sorted(range(len(got)), key=lambda k: -got[k]):
            if got[k] <= self.best + WORTH:
                break
            if not any(cannot_exist(x.raw, self.gear.turned) for x in sets[k][1].values()):
                self.take(sets[k][1])
                self.tell(f"gear of {sets[k][0].stem[:20]}")
                break

    def run(self) -> None:
        self.began = time.time()
        for slot, x in self.worn.items():
            if (slot not in self.open or self.stay.get(slot)) and slot != self.copy and (why := cannot_exist(x.raw, self.gear.turned)):
                print(f"CAN'T EXIST as it is kept: {slot} has {'; '.join(why)}. Change it or free it first: the set is fitted round an item nobody can have", file=sys.stderr)
        for slot, skill in self.used.items():
            print(f"{slot} stays{'' if slot in self.held else ' on its base and only its modifiers change'}: the build uses the {skill} it grants. Take that skill out first to free it",
                  file=sys.stderr)
        self.tell("as it is")
        if self.a.budget is not None and self.a.price_worn and rares_have_prices():
            with prices_read_once():
                self.dear = sum(self.bill(s, x)[0] or 0 for s, x in self.worn.items()) > self.a.budget
        if self.a.lend and not self.a.quick and not self.a.campaign and (self.w.level or 0) >= ENDGAME:
            self.borrow()
        # A unique is judged last, beside gear that already carries the resistances: before that, a rare that brings them looks better.
        order = sorted(self.open, key=lambda s: ("UNIQUE" in self.worn[s].raw, RARE.index(s) if s in RARE else len(RARE), s))
        for slot in order:
            if self.late:
                break
            x = self.start(slot)
            if not x:
                continue
            options = self.bases(slot, x) if not slot.startswith("Jewel") or self.stay.get(slot) or self.base_stays(slot) else [Worn(base=b) for n in ("Ruby", "Emerald", "Sapphire") if (b := self.gear.bases.get(n))]
            made = [self.rebuild(slot, o) for o in options]
            got, new = max(made, key=lambda r: r[0])
            # An item of the game's own may beat it by a line this can't roll. It stays then, but only if the build keeps what it must.
            if got > self.best + WORTH or slot in self.illegal or "UNIQUE" not in self.worn[slot].raw and not lacks(self.got[0] or self.now, self.need) and got > self.best - 0.02:
                self.take({slot: new})
        self.tell("each slot rebuilt")
        if not self.a.quick:  # early: a unique changes what the other slots are for, and may do more than all of them
            self.uniques()
            self.tell("uniques")
        self.round()
        self.tell("fitted together")
        for slot in order:
            if not self.worn[slot].raw and self.worn[slot].runes and not self.late:
                self.runes(slot)
        if not self.a.campaign:
            self.anoint()
        self.tell("runes and anoint")
        if self.a.corruptions or self.a.legacies:
            self.corrupt()
            self.tell("corruptions and Legacies")
        self.once_more()
        if self.a.pick_lines:
            self.picked_jewels()
            self.tell("jewels with chosen lines")
        self.round()
        if self.a.budget is not None:
            self.tell("before the budget")
            print(f"       now it is fitted to {self.a.budget:g} div, which takes up to {AFFORD / 60:.0f} minutes more", file=sys.stderr)
            self.to_budget()
        if not (self.a.pick_lines or self.a.quick or self.a.campaign):
            self.picked_jewels()
        self.tell("done" if not self.late else "out of time")


def one_of_many(raw: str) -> bool:
    """Whether this item's base gives one of several skills, as an Absent Amulet does: another item on it may give another, so the build's Archmage would go without a word."""
    return any(len(b.get("grants") or []) > 1 for b in db.where(ROOT / "data/item-bases/bases.jsonl", name=(raw.strip().split("\n") + [""] * 3)[2].strip()))


def cannot_exist(raw: str, turned: set[str] = frozenset()) -> list[str]:
    """Why no such item can be had, such as six modifiers beside an upgraded corruption. turned: obtainable.turned_bases of the character."""
    return [why for level, why in affix_check.check_item(raw) if level == "FAIL"] + [f"{thing}: {why}" for level, thing, why in obtainable.check_item(raw, turned) if level == "FAIL"]


def write(build: Path, loadout: str, s: Search, out: Path) -> dict:
    """The build with the new gear in this loadout, and PoB's numbers for the written file."""
    plan = make_build.plan_of(build)
    x = next(p for p in plan["loadouts"] if p["name"] == loadout)
    for slot, w in s.worn.items():
        if slot in s.open or slot == s.copy:
            where, key = (x["jewels"], slot.split()[1]) if slot.startswith("Jewel ") else (x["items"], slot)
            new = s.text(w)
            if new.strip() != make_build.item_raw(s.pob, slot, where.get(key, ""), []).strip():
                x["skills"] = [g for g in x["skills"] if g.get("from") != slot]  # what the old item granted; PoB adds what the new one does
            where[key] = new
    rows, warned = make_build.make(plan, out)
    for line in make_build.no_charm_slot(warned):
        print(f"NOTE: {line}")
    return next(r for r in rows if r["loadout"] == loadout)


def settled(a: argparse.Namespace) -> argparse.Namespace:
    """The defaults that hang on --campaign and --budget filled in."""
    for name, usual, early in (("rarity", 100, 0), ("chaos", 50, 0), ("max_divines", 100, TRIFLE), ("max_mods", 6, 4)):
        if getattr(a, name) is None:
            setattr(a, name, early if a.campaign else usual)
    if a.budget is not None:
        a.max_divines = min(a.max_divines, a.budget)
    return a


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", required=True)
    ap.add_argument("-o", "--out", type=Path, help="the file to write; needed unless --chosen-only")
    ap.add_argument("--chosen-only", action="store_true", help="change nothing: only say what Megalomaniac and the other jewels with chosen lines would do, also in a socket a few passives away")
    aims.option(ap)
    ap.add_argument("--ilvl", type=int, default=82)
    ap.add_argument("--slot-ilvl", default="", metavar='"BOOTS=35, .."', help="the highest item level of single slots")
    ap.add_argument("--max-mods", type=int, help="modifiers a rare has at most (default 6, with --campaign 4)")
    ap.add_argument("--campaign", action="store_true", help="gear a character finds or a vendor sells while levelling")
    ap.add_argument("--budget", type=prices.money, help="divines for the whole set; what is worn now is free; or 'half a mirror', at its saved price")
    ap.add_argument("--price-worn", action="store_true", help="with --budget: what is worn now costs its price too, for a build nobody wears yet")
    ap.add_argument("--pick-lines", type=int, default=0, metavar="N", help="wear Heart of the Well, Prism of Belief, Megalomaniac and Pale Sovereign's Demand with the N lines that do most here; without it the search only says what they would do")
    ap.add_argument("--corruptions", choices=("worn", "all"), default="", help="try corruption enchantments, uniques too: on items that are corrupted, or on all")
    ap.add_argument("--legacies", action="store_true", help="try the Legacies of a Mageblood")
    ap.add_argument("--rarity", type=int, help="default 100, with --campaign 0")
    ap.add_argument("--chaos", type=int, help="default 50, with --campaign 0")
    ap.add_argument("--life", type=float, help="the least effective life to aim for (default: the owner's minimum at endgame levels, tools/builds.py bar; else none)")
    ap.add_argument("--mana", choices=(*SURE, "endless"), default="fight", help="what the mana must do: last a juiced boss fight, last it with half the pool and flasks, or never run down")
    ap.add_argument("--no-corrupted", action="store_true", help="replace corrupted rares: their extra lines can't be had by crafting")
    fight_average.option(ap)
    ap.add_argument("--best-rolls", action="store_true", help="rares at the top of their range, to compare builds at their very best; the default is the middle")
    ap.add_argument("--boss", default="full-juice-city", choices=sorted(juice_boss.PRESETS), help="the boss the mana must last")
    ap.add_argument("--max-divines", type=float, help="dearest single unique or rune (default 100, with --campaign 0.05)")
    ap.add_argument("--not-owned", action="store_true", help="uniques the player owns count at their market price, for a build meant for others")
    ap.add_argument("--minutes", type=float, default=3)
    ap.add_argument("--extra-mana", type=float, default=0, help="mana a second PoB doesn't count, such as a mana flask's (mana_fight.py says if a fight lasts)")
    ap.add_argument("--extra-life", type=float, default=0, help="life a second PoB doesn't count, such as a life flask's; below 0 for a cost it leaves out")
    ap.add_argument("--two-rings", action="store_true", help="search both rings, for a budget or league start build; without it one ring is copied with Kalandra's Touch")
    ap.add_argument("--no-lend", dest="lend", action="store_false", help="don't start from the gear of whichever saved endgame build does most here (--quick and --campaign never do)")
    ap.add_argument("--quick", action="store_true", help="modifiers, runes and anoint only: no other bases or uniques")
    a = settled(ap.parse_args())
    job_guide.say("build", "make")
    if a.average:
        return fight_average.again(main, a)
    if not a.out and not a.chosen_only:
        ap.error("name the file to write with -o")
    if a.out and a.out.exists():
        print(f"{a.out} exists already. Give another name: this never writes over a build.", file=sys.stderr)
        return 2
    import toolkit
    if not a.quick:
        job_guide.by_turns("gear", a.build)
    toolkit.turn(f"gear_search.py {a.build.name}")
    mana_fix.EXTRA.update(flat=a.extra_mana, life=a.extra_life)
    try:
        s = Search(a.build, a.loadout, a)
    except (PobError, BadFormula, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    if s.life_from:
        print(s.life_from)
    if away := s.aims.others("item", "base", "modifier", "rune", "anoint", "passive"):
        print(f"Not for a gear search, so it had no part in it: {'; '.join(away)}")
    try:
        if a.chosen_only:
            s.picked_jewels()
            print("\n".join(s.offers) or "None of the jewels with chosen lines adds enough to name here")
            return 0
        s.run()
        copies, plain = s.lucky()
        made = write(a.build, a.loadout, s, a.out)
        s.tell(f"saved {a.out.name}")
        with prices_read_once() if a.budget is not None and s.worn else contextlib.nullcontext():
            bills = {slot: s.bill(slot, x) for slot, x in s.worn.items()} if a.budget is not None else {}   # needs PoB, so before it closes
    except make_build.BadPlan as e:
        print(e, file=sys.stderr)
        return 1
    finally:
        s.w.close()
    if s.copy:
        print(f"- {s.copy}: {KALANDRA}, a copy of the other ring (--two-rings searches both)")
    for slot in s.open:
        x = s.worn[slot]
        lines = [y for y in s.text(x).split("\n") if y and not re.match(r"(Rarity|Item Level|Quality|Sockets|LevelReq|Implicits|Evasion|Armour|Energy Shield|Runic Ward|Unique ID|Crafted|Base Type Id|Charm Slots):", y)]
        print(f"- {slot}: " + "; ".join(mana_fix.middle(re.sub(r"\{[^}]*\}", "", y)) for y in lines if "Bonded" not in y and y != NAME))
    for slot, x in s.worn.items():
        if why := cannot_exist(s.text(x), s.gear.turned):
            print(f"CAN'T EXIST: {slot} as it is worn has {'; '.join(why)}. The final check fails it: change it before you quote a number")
    b, m = s.first, s.now
    print(f"\nFull DPS {b['dps']:,.0f} to {m['dps']:,.0f}, effective life {b['ehp']:,.0f} to {m['ehp']:,.0f}, movement speed {100 * b['move'] - 100:.0f}% to {100 * m['move'] - 100:.0f}%, "
          f"rarity {m['rarity']:.0f}%, resistances {m['fire_res']:.0f}/{m['cold_res']:.0f}/{m['lightning_res']:.0f}/{m['chaos_res']:.0f}")
    if copies:
        print(f"WITHOUT THE NEW CORRUPTIONS, which nobody can choose: {plain['dps']:,.0f} Full DPS, {plain['ehp']:,.0f} effective life. Quote this one. Copies it takes on average until "
              f"one item has the corruption shown: {', '.join(f'{slot} {n}' for slot, n in copies.items())}")
    for line in s.aims.told(b, m):
        print(line)
    metrics.count(tries=s.w.checks)
    metrics.quality(dps_gain_pct=round(100 * (m["dps"] / b["dps"] - 1), 1) if b["dps"] else 0, ehp_gain_pct=round(100 * (m["ehp"] / b["ehp"] - 1), 1) if b["ehp"] else 0,
                    goals_missed=len(lacks(m, s.need)))
    if short := lacks(m, s.need):
        print("STILL SHORT OF: " + ", ".join(short))
    if abs(made["dps"] - m["dps"]) > 0.005 * m["dps"]:
        print(f"WARNING: the written file shows {made['dps']:,.0f} Full DPS, not {m['dps']:,.0f}: something of this build can't be written as a plan (make_build.py --from says what)")
    for line in s.offers:
        print(f"CHOSEN LINES, not worn: {line}")
    if s.offers:
        print("Each dropped copy has lines of its own. One with a line you name can be searched for (trade_link.py \"<jewel>\" --mod \"<line>\"); every further line makes it far rarer, and no saved "
              "price knows it. --pick-lines 1 (or 2, ..) wears them with so many of their best lines and fits the gear round them")
    if s.unpriced:
        print(s.unpriced)
    if a.budget is not None:
        print("The set costs, by saved prices and item_value.py's rough ones for rares: " + "; ".join(f"{slot} {paid:.3g} ({said})" for slot, (paid, said) in bills.items() if paid))
        lent = {}
        for slot, (paid, said) in bills.items():
            text = s.text(s.worn[slot]).split("\n") if said == "worn now" else []
            if text[:1] == ["Rarity: UNIQUE"] and (price := obtainable.dearest(s.book, text[1].strip(), raw="\n".join(text))) and price[0] >= 1:
                lent[f"{text[1].strip()} {price[0]:.3g} ({price[1]})"] = price[0]
        if lent:
            print(f"NOT in the bill, because the loadout wore it before and the player isn't known to own it: {'; '.join(lent)}. With these it is {sum(lent.values()):,.3g} div more")
        unknown = {slot: said for slot, (paid, said) in bills.items() if paid is None}
        total = sum(paid or 0 for paid, _ in bills.values())
        if s.dear:
            print("WORN GEAR OVER THE BUDGET: what it wore at the start costs more than the money, so its numbers are no mark to beat")
        print(f"{'OVER' if total > a.budget else 'In all'} {total:.3g} of {a.budget:g} div" + (f", without {'; '.join(f'{slot}: {said}' for slot, said in unknown.items())}" if unknown else ""))
    if (s.w.level or 0) >= ENDGAME and not a.average:
        print("That damage is Path of Building's, with every condition, stack and buff always there. What it is over a boss fight: python tools/uptimes.py " + str(a.out))
    print(f"{s.w.checks:,} tries. Rares are {'best' if a.best_rolls else 'middle'} rolls at item level {s.a.ilvl}, {'tiers the money allows' if a.budget is not None else 'each of their own top tier: good gear, not a price'}. Saved {a.out}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
