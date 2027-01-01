"""Everything a gem says about itself, from the gem tables, in the one form every tool searches: its name, its facts, what it does at each level and
from quality, and what it sets off. One place reads it, so no tool opens a gem's page. Stdlib only.

    import gem_page
    gem_page.text("sunder")      the whole page of a gem, by its id. '' for one that isn't here
    gem_page.named()             {name in small letters: [ids]}: Mace Strike has one for each weapon it comes with
"""
from __future__ import annotations

import re
from collections import defaultdict
from functools import lru_cache

import db

HEADS = {"level": "## Level {}", "quality": "## Quality (at 20%)", "sets off": "## What it sets off, at level {} of its own"}


@lru_cache(None)
def every() -> dict[str, tuple[str, str]]:
    """{gem id: (name, page)} of every gem, read once: all of them take a tenth of a second."""
    con, facts, lines = db.game(), defaultdict(list), defaultdict(list)
    for gem, fact, value in con.execute("select gem_id, fact, value from gem_fact order by gem_id, n"):
        facts[gem].append(f"- **{fact}:** {value}")
    for gem, *row in con.execute("select gem_id, section, level, piece, part, text from gem_line order by gem_id, section = 'sets off', section = 'quality', level, n"):
        lines[gem].append(row)
    out = {}
    for gem, name, about in con.execute("select id, name, description from gem order by id"):
        page, at, was = [f"# {name}", "", *facts[gem]], None, None
        if about:
            page += ["", *(f"> {x}" for x in about.split("\n"))]
        for section, level, piece, part, text in lines[gem]:
            if (section, level) != at:
                at, was = (section, level), 0
                page += ["", HEADS[section].format(level)]
            if piece != was:
                page += ["", f"*{part}*"]
                was = piece
            page.append(f"- {text}")
        out[gem] = name, "\n".join(page) + "\n"
    return out


def text(gem: str) -> str:
    return every().get(gem, ("", ""))[1]


@lru_cache(None)
def named() -> dict[str, list[str]]:
    out = defaultdict(list)
    for gem, (name, _) in every().items():
        out[name.lower()].append(gem)
    return dict(out)


def skills_in(text: str) -> list[str]:
    """The active skills a sentence names, longest names first, so "Ice Shot" isn't also "Shot". One that only an item or ascendancy gives counts when no gem is named."""
    return _named(text, "comes_from = 'gem'") or _named(text, "comes_from <> 'gem' and length(name) > 7")


def _named(text: str, where: str) -> list[str]:
    out, left = [], f" {text.lower()} "
    for name, in db.game().execute(f"select name from gem where kind = 'active' and {where} order by length(name) desc, rowid"):
        p = re.compile(rf"(?<![\w']){re.escape(name.lower())}(?![\w'])")
        if p.search(left):
            out.append(name)
            left = p.sub(" ", left)
    return out
