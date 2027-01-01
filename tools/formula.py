"""Formulas over PoB's numbers, for tools where the caller says what counts (tools/aims.py, build_numbers.py table).

    dps * 0.5 + [Living Bomb].hit * 1.4 + [Living Bomb].ignite_dps * [Living Bomb].ignite_s
    min(life_leech - life_cost_ps, 800)

A plain word is a number of the loadout, as `Pob` gives it (NUMBERS lists the usual ones); [Skill].word is that skill's own (SKILL).
speed, area and crit are the main skill's: area 1.2 is 20% more area, move 1.3 is 30% more movement speed.
Only + - * / **, comparisons, and the functions in CALLS: a formula can't do anything else. Stdlib only.
"""
from __future__ import annotations

import ast
import math
import operator
import re

NUMBERS = ("dps", "hit_dps", "dot_dps", "ehp", "ehp_unhit", "ehp_hit", "life", "es", "phys_max_hit", "fire_max_hit", "armour", "evasion", "deflect_chance", "ward", "ward_regen", "mana", "mana_cost", "mana_cost_ps", "mana_regen",
           "mana_leech", "mana_flask", "mana_unreserved", "life_cost_ps", "life_regen", "life_leech", "spirit_unreserved", "fire_res", "cold_res", "lightning_res",
           "chaos_res", "rarity", "move", "roll", "area", "speed", "crit", "crit_multi", "duration", "ignite_dps", "ignite_s", "poison_one", "poison_s", "str", "dex", "int",
           "minion_life", "minion_ehp", "minion_fire_res", "minion_cold_res", "minion_lightning_res", "minion_chaos_res", "accuracy", "spirit", "stun_threshold", "ailment_threshold")
SKILL = ("dps", "hit", "crit", "hit_dps", "dot_dps", "ignite_dps", "ignite_s", "radius", "speed", "cast", "use_time", "cooldown", "duration", "mana", "limit", "areas", "strikes")
CALLS = {"min": min, "max": max, "abs": abs, "sqrt": math.sqrt, "log": math.log, "floor": math.floor, "ceil": math.ceil}
DO = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow,
      ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Lt: operator.lt, ast.LtE: operator.le, ast.USub: operator.neg, ast.UAdd: operator.pos}


class BadFormula(ValueError):
    pass


class NoSkill(BadFormula):
    """The formula is fine, but this loadout doesn't have the skill it names."""


class Formula:
    def __init__(self, text: str):
        self.text, names = text.strip(), []

        def own(m: re.Match) -> str:
            names.append((m[1].strip(), m[2]))
            return f" skill_{len(names) - 1}_ "
        plain = re.sub(r"\[([^\]]+)\]\.(\w+)", own, self.text).replace("^", "**")
        try:
            tree = ast.parse(plain.strip(), mode="eval").body
        except (MemoryError, RecursionError, ValueError):
            raise BadFormula(f"{self.text[:80]!r}... is too long to read") from None
        except SyntaxError as e:
            raise BadFormula(f"{self.text!r} can't be read: {e.msg}. Write it like: dps + [Living Bomb].hit * 2") from None
        self.own = names
        self.skills = sorted({s for s, _ in names})
        self.run = self._made(tree)

    def _made(self, x):
        if isinstance(x, ast.Constant) and type(x.value) in (int, float):
            return lambda m, v=x.value: v
        if isinstance(x, ast.Name):
            if found := re.fullmatch(r"skill_(\d+)_", x.id):
                skill, key = self.own[int(found[1])]
                return lambda m: self._get((m.get("skills") or {}).get(skill), key, f"[{skill}].{key}", SKILL)
            return lambda m, k=x.id: self._get(m, k, k, NUMBERS)
        if isinstance(x, ast.BinOp) and type(x.op) in DO:
            a, b, do = self._made(x.left), self._made(x.right), DO[type(x.op)]
            return lambda m: do(a(m), b(m))
        if isinstance(x, ast.UnaryOp) and type(x.op) in DO:
            a, do = self._made(x.operand), DO[type(x.op)]
            return lambda m: do(a(m))
        if isinstance(x, ast.Compare) and len(x.ops) == 1 and type(x.ops[0]) in DO:
            a, b, do = self._made(x.left), self._made(x.comparators[0]), DO[type(x.ops[0])]
            return lambda m: float(do(a(m), b(m)))
        if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in CALLS and not x.keywords:
            parts, do = [self._made(p) for p in x.args], CALLS[x.func.id]
            return lambda m: do(*(p(m) for p in parts))
        raise BadFormula(f"{self.text!r}: only numbers, names, + - * / **, comparisons and {', '.join(CALLS)} work here")

    @staticmethod
    def _get(row, key, name, known):
        if row is None:
            raise NoSkill(f"this loadout has no enabled skill for {name}")
        if key == "dps" and key not in row and "hit_dps" in row:   # of one skill: its hits and its damage over time together
            return row["hit_dps"] + row["dot_dps"]
        if not isinstance(row.get(key), (int, float)):
            raise BadFormula(f"no number is called {name!r}. There are {', '.join(known)}")
        return row[key]

    def of(self, m: dict) -> float:
        """Its value for one answer of PoB's. Dividing by nothing gives 0: such a try is worth nothing."""
        try:
            return float(self.run(m))
        except (ZeroDivisionError, OverflowError):
            return 0.0
        except (ValueError, TypeError) as e:
            if isinstance(e, BadFormula):
                raise
            return 0.0


class Hold(Formula):
    """A line to keep: "life_leech >= 500" or "speed <= 2.2"."""

    def __init__(self, text: str):
        m = re.fullmatch(r"(.+?)(>=|<=)(.+)", text)
        if not m:
            raise BadFormula(f"{text!r}: a line to keep looks like \"life_leech - life_cost_ps >= 500\"")
        super().__init__(f"({m[1]}) - ({m[3]})" if m[2] == ">=" else f"({m[3]}) - ({m[1]})")
        self.said, self.left, self.goal = text.strip(), Formula(m[1]), Formula(m[3])

    def short(self, m: dict) -> float:
        """How far short, as a share of the goal: 0 when it is kept."""
        gap = -self.of(m)
        return gap / max(abs(self.goal.of(m)), 1.0) if gap > 1e-9 else 0.0
