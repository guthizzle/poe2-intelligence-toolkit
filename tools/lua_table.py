"""Minimal reader for the Lua data tables Path of Building ships
(`return { key=value, [1]="x", ... }`). No dependencies.

Supports: tables, string/number/boolean/nil values, `[expr]=` and `name=`
keys, `--` comments. Not a general Lua parser.
"""
from __future__ import annotations

import re

_TOKEN = re.compile(
    r"""\s+|--[^\n]*|
    (?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|
    (?P<num>-?(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+))|
    (?P<name>[A-Za-z_][A-Za-z0-9_]*)|
    (?P<sym>[{}\[\]=,;])""",
    re.X,
)
_ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'"}


def _tokens(text: str):
    pos = 0
    for m in _TOKEN.finditer(text):
        if m.start() != pos:
            raise ValueError(f"unexpected text at {pos}: {text[pos:pos+30]!r}")
        pos = m.end()
        kind = m.lastgroup
        if kind:
            yield kind, m.group(kind)
    if pos != len(text):
        raise ValueError(f"unexpected text at {pos}")


def _unquote(s: str) -> str:
    return re.sub(r"\\(.)", lambda m: _ESC.get(m.group(1), m.group(1)), s[1:-1])


def loads(text: str):
    toks = list(_tokens(text))
    i = 0

    def value():
        nonlocal i
        kind, tok = toks[i]
        i += 1
        if kind == "str":
            return _unquote(tok)
        if kind == "num":
            return int(tok, 0) if re.fullmatch(r"-?(0x[0-9a-fA-F]+|\d+)", tok) else float(tok)
        if kind == "name":
            return {"true": True, "false": False, "nil": None}.get(tok, tok)
        if tok == "{":
            return table()
        raise ValueError(f"unexpected token {tok!r}")

    def table():
        nonlocal i
        out: dict = {}
        n = 0
        while True:
            kind, tok = toks[i]
            if tok == "}":
                i += 1
                break
            if tok == "[":
                i += 1
                key = value()
                assert toks[i][1] == "]"; i += 1
                assert toks[i][1] == "="; i += 1
                out[key] = value()
            elif kind == "name" and i + 1 < len(toks) and toks[i + 1][1] == "=":
                i += 2
                out[tok] = value()
            else:
                n += 1
                out[n] = value()
            if toks[i][1] in (",", ";"):
                i += 1
        return out

    if toks and toks[0] == ("name", "return"):
        i = 1
    return value()
