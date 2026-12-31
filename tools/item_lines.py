#!/usr/bin/env python3
"""An item's lines as words and numbers apart, so that the same item is known again on the screen, on the trade site and in a saved craft. No command.

`shape(text)`: the words alone. `lines_in(texts)`: {words: numbers}. `same_item(one, other)`: whether two such are one item. Stdlib only.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

NUMBER = re.compile(r"(?<![A-Za-z\d.(])(?<!\d-)(\d+(?:\.\d+)?)(?:\s?\(\s*-?(\d+(?:\.\d+)?)\s*[-\u2013\u2014]+\s*(\d+(?:\.\d+)?)\s*\))?")   # with its range, when that is shown


def shape(text: str) -> str:
    return re.sub(r"[^a-z]", "", re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", text).lower())


def lines_in(texts: Iterable[str]) -> dict[str, tuple[float, ...]]:
    """{words: numbers}. Lines with the same words are added up, as the trade site does."""
    out: dict[str, tuple[float, ...]] = {}
    for text in texts:
        for line in str(text).split("\n"):
            if key := shape(line):
                numbers = tuple(float(m[1]) for m in NUMBER.finditer(line.replace(",", "")))
                out[key] = tuple(a + b for a, b in zip(out[key], numbers, strict=False)) if key in out else numbers
    return out


def same_item(one: dict, other: dict) -> bool:
    """The same lines with the same numbers. One line may be missing on one side: the site can leave out the base's own, and the screen a rune's."""
    both = one.keys() & other.keys()
    return len(both) >= 2 and len(both) >= max(len(one), len(other)) - 1 and all(one[k] == other[k] for k in both)
