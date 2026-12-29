#!/usr/bin/env python3
"""Read a Path of Exile 2 item filter, limit its rules to a range of area levels, and say what it does with an item.

Used by loot_filter.py; no command of its own. The rules it follows are the game's: the first matching block decides, a block
with `Continue` only adds its look and lets the item fall on to the next one, every line of a block must hold, and several
values on one line mean any of them. An item is a dict; a condition on something the item doesn't state raises Unknown, so a test
can't pass because a line was skipped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LOOK = {"SetFontSize", "SetBorderColor", "SetBackgroundColor", "SetTextColor", "PlayEffect", "MinimapIcon", "PlayAlertSound",
        "PlayAlertSoundPositional", "DisableDropSound", "EnableDropSound", "CustomAlertSound", "CustomAlertSoundOptional"}
NUMBERS = {"AreaLevel", "ItemLevel", "DropLevel", "Quality", "Sockets", "StackSize", "GemLevel", "WaystoneTier", "Width", "Height",
           "BaseArmour", "BaseEvasion", "BaseEnergyShield", "UnidentifiedItemTier"}
YESNO = {"Corrupted", "Mirrored", "Identified", "TwiceCorrupted", "AnyEnchantment", "IsVaalUnique", "HasVaalUniqueMod", "AlwaysShow"}
NAMES = {"Class", "BaseType"}
CONDITIONS = NUMBERS | YESNO | NAMES | {"Rarity", "HasExplicitMod"}
OTHER = {"Continue"}
RARITY = {"Normal": 0, "Magic": 1, "Rare": 2, "Unique": 3}
TOP = 100
_WORD = re.compile(r'"([^"]*)"|(\S+)')
_OP = re.compile(r"^(==|>=|<=|=|<|>|!)?\s*(\d+)?\s*(.*)$")


class Unknown(Exception):
    """The filter asks about something the item doesn't say, or uses a word the game's filters don't have."""


@dataclass
class Block:
    show: bool
    note: str = ""
    lines: list[str] = field(default_factory=list)
    at: int = 0

    @property
    def tag(self) -> str:
        found = re.search(r"\$type->(\S+)(?:\s+\$tier->(\S+))?", self.note)
        return f"{found.group(1)} {found.group(2) or ''}".strip() if found else self.note.strip("# ") or f"line {self.at}"

    def text(self) -> str:
        head = ("Show" if self.show else "Hide") + (f" # {self.note}" if self.note else "")
        return "\n".join([head, *("\t" + line for line in self.lines)]) + "\n"

    @property
    def goes_on(self) -> bool:
        return any(line.split()[0] == "Continue" for line in self.lines)


def parse(text: str) -> list[Block]:
    """Every live block. Commented-out ones are dropped, and so are comments and empty lines."""
    out: list[Block] = []
    for n, raw in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        head = re.match(r"(Show|Hide)\b\s*(?:#\s*(.*))?$", line)
        if head:
            out.append(Block(head.group(1) == "Show", (head.group(2) or "").strip(), [], n))
        elif not out:
            raise ValueError(f"line {n}: '{line}' stands before the first Show or Hide")
        else:
            out[-1].lines.append(re.sub(r"\s+#.*$", "", line) if '"' not in line.split("#")[-1] else line)
    return out


def words(rest: str) -> list[str]:
    return [a or b for a, b in _WORD.findall(rest)]


def split(line: str) -> tuple[str, str, list[str]]:
    """A line as (keyword, operator, values)."""
    key, _, rest = line.partition(" ")
    rest = rest.strip()
    found = re.match(r"(==|>=|<=|=|<|>)\s*", rest)
    op = found.group(1) if found else ""
    return key, op, words(rest[found.end():] if found else rest)


def _compare(op: str, a: float, b: float) -> bool:
    return {"": a == b, "=": a == b, "==": a == b, ">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[op]


def holds(line: str, item: dict) -> bool:
    key, op, values = split(line)
    if key in LOOK or key in OTHER:
        return True
    if key not in CONDITIONS:
        raise Unknown(f"'{key}' isn't a condition this reads: {line}")
    if key not in item:
        raise Unknown(f"the item doesn't say its {key}, asked by: {line}")
    have = item[key]
    if key in NAMES:
        exact = op == "=="
        return any(v == have if exact else v.lower() in have.lower() for v in values)
    if key in YESNO:
        return bool(have) == (values[0].lower() == "true")
    if key == "Rarity":
        if have is None:
            return False
        return any(_compare(op, RARITY[have], RARITY[v]) for v in values)
    if key == "HasExplicitMod":
        need = 1
        if values and values[0].isdigit():
            need, values = int(values[0]), values[1:]
        return _compare(op or ">=", sum(v in have for v in values), need)
    if have is None:
        return False
    return any(_compare(op, have, float(v)) for v in values)


def decide(blocks: list[Block], item: dict) -> tuple[bool, Block | None, dict]:
    """(shown?, the block that decided, the look it ends up with)."""
    look: dict[str, str] = {}
    last = None
    for block in blocks:
        # cheap, telling lines first: the big name lists cost the most
        if all(holds(line, item) for line in sorted(block.lines, key=lambda x: x.startswith(("BaseType", "Class")))):
            look.update({line.split()[0]: line.partition(" ")[2].strip() for line in block.lines if line.split()[0] in LOOK})
            last = block
            if not block.goes_on:
                return block.show, block, look
    return (last.show if last else True), last, look


def area_range(block: Block) -> tuple[int, int]:
    low, high = 0, TOP
    for line in block.lines:
        key, op, values = split(line)
        if key != "AreaLevel":
            continue
        n = int(values[0])
        if op in ("", "=", "=="):
            low, high = max(low, n), min(high, n)
        elif op == ">=":
            low = max(low, n)
        elif op == ">":
            low = max(low, n + 1)
        elif op == "<=":
            high = min(high, n)
        else:
            high = min(high, n - 1)
    return low, high


def limit(blocks: list[Block], low: int, high: int) -> list[Block]:
    """The same rules, for areas of these levels only. What can't happen there is dropped."""
    out = []
    for b in blocks:
        a, z = area_range(b)
        a, z = max(a, low), min(z, high)
        if a > z:
            continue
        rest = [line for line in b.lines if line.split()[0] != "AreaLevel"]
        gate = ([f"AreaLevel >= {a}"] if a > 1 else []) + ([f"AreaLevel <= {z}"] if z < TOP else [])
        out.append(Block(b.show, b.note, gate + rest, b.at))
    return out


def problems(blocks: list[Block], names: dict[str, set[str]]) -> list[str]:
    """What would stop the game from loading this or make a line do nothing."""
    out = []
    for b in blocks:
        for line in b.lines:
            key, op, values = split(line)
            if key not in LOOK | OTHER | CONDITIONS:
                out.append(f"{b.tag}: unknown word '{key}'")
            elif key in NUMBERS and not (values and all(v.lstrip('-').isdigit() for v in values)):
                out.append(f"{b.tag}: '{line}' needs a number")
            elif key in NAMES:
                if not values:
                    out.append(f"{b.tag}: '{line}' names nothing")
                known = names.get(key)
                for v in values if known else []:
                    if not (v in known if op == "==" else any(v.lower() in k.lower() for k in known)):
                        out.append(f"{b.tag}: no {key} is called '{v}'")
            elif key.endswith("Color"):
                if not (3 <= len(values) <= 4 and all(v.isdigit() and int(v) <= 255 for v in values)):
                    out.append(f"{b.tag}: '{line}' isn't a colour")
            elif key == "SetFontSize" and not (values and 1 <= int(values[0]) <= 45):
                out.append(f"{b.tag}: '{line}' is outside 1 to 45")
    return out
