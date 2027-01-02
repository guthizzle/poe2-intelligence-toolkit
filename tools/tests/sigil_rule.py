"""A rule for tools/fight_average.py: toads that stand in a Sigil of Power (Elemental Weakness areas under Dark Consequences).

The peak has six areas, four more curses and four Sigil stages. In the fight the areas are laid one by one and start after the
curse delay, the Sigil gains a stage for each half of the maximum mana spent since it was placed, and all of it runs out.
"""
from fight_average import play

HITS_ONE_ENEMY = {}     # each area is a cast of its own, and a toad is counted as often as PoB does
AREA, SIGIL, CURSES = "Elemental Weakness", "Sigil of Power", ("Despair", "Enfeeble", "Temporal Chains", "Vulnerability")
FLASK = 114     # mana a second from the flask, which PoB leaves out
DELAY = 1.5     # seconds until a curse works, before faster activation
NUMBERS = ("mana_unreserved", "mana_regen", f"{AREA}.duration", f"{AREA}.mana", f"{AREA}.use_time", f"{AREA}.limit", "Despair.duration", "Despair.mana",
           f"{SIGIL}.duration", f"{SIGIL}.cooldown")


def constants(pob):
    """The damage at each number of stages, as a share of the damage with all four."""
    stages = [pob.with_settings({"sigilOfPowerStages": n})["dps"] for n in range(5)]
    return {"stages": [d / stages[4] for d in stages]}


def share(n, k):
    """The best of a few ways to play it."""
    if n["mana_unreserved"] <= 0:
        return 0
    return max(played(n, k, sigils, early, fill) for sigils in (1, 2) for early in (1.5, 6) for fill in (AREA, "Despair"))


def played(n, k, sigils, early, filler):
    use, pool, areas = n[f"{AREA}.use_time"], n["mana_unreserved"], max(1, int(n[f"{AREA}.limit"]))
    presses = {SIGIL: {"use": use, "lasts": n[f"{SIGIL}.duration"], "cooldown": n[f"{SIGIL}.cooldown"], "overlap": sigils == 2, "early": 6 if sigils == 2 else 0}}   # with two, the old one keeps its stages while the new one gains its own
    presses[AREA] = {"use": use, "mana": n[f"{AREA}.mana"], "lasts": n[f"{AREA}.duration"], "most": areas, "delay": DELAY, "early": early}
    presses |= {c: {"use": use, "mana": n["Despair.mana"], "lasts": n["Despair.duration"], "delay": DELAY, "early": 0.5} for c in CURSES}

    def stage(spent):
        return min(4, int(2 * spent[SIGIL] / pool))

    def damage(up, spent):
        curses = sum(up[c] for c in CURSES)
        return k["stages"][stage(spent) if up[SIGIL] else 0] * up[AREA] / areas * (2.07 + 0.62 * curses) / (2.07 + 0.62 * 4)   # each curse: 62% more, added up
    return play(presses, damage, pool, n["mana_regen"] + FLASK, fill=lambda up, spent: filler if stage(spent) < 4 else None)
