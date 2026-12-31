"""The few sums over tables of numbers that the price model needs: solving with a triangle, and the triangle itself. Stdlib only, no command of its own."""
from __future__ import annotations

import math
from operator import mul


def dot(a, b) -> float:
    return sum(map(mul, a, b))


table_dot = getattr(math, "sumprod", dot)   # the same sum over two lists in under half the time, from Python 3.12 on


def cholesky(table: list[list[float]]) -> tuple[list[list[float]], list[float]]:
    """The triangle whose square is this table, given as its lower half: (rows without the diagonal, the diagonal)."""
    rows, across = [], []
    for given in table:
        row = forward((rows, across), given[:-1])
        across.append(math.sqrt(given[-1] - table_dot(row, row)))
        rows.append(row)
    return rows, across


def forward(low: tuple[list[list[float]], list[float]], goal: list[float]) -> list[float]:
    """x with triangle times x = goal."""
    out: list[float] = []
    for row, across, g in zip(low[0], low[1], goal):
        out.append((g - table_dot(row, out)) / across)
    return out


def backward(low: tuple[list[list[float]], list[float]], goal: list[float]) -> list[float]:
    """x with the triangle turned over times x = goal."""
    out = list(goal)
    for j in range(len(out) - 1, -1, -1):
        out[j] = x = out[j] / low[1][j]
        out[:j] = [a - x * b for a, b in zip(out, low[0][j])]
    return out
