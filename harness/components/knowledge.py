"""Search the library, read one source, explain one mechanic. Wraps tools/find.py; ranking and labels are all its own."""
from __future__ import annotations

import re
from functools import lru_cache

from harness.core import BUDGET, ROOT, Answer, Problem, Tool, next_call, size, source, warn, words

KINDS = ["library", "decision", "test", "ledger", "keyword", "gem", "unique", "affinity", "ascendancy", "passive", "base", "rune", "project",
         "dataset", "rules", "sorted", "ladder", "raw"]     # find.WEIGHT; a test keeps them equal
GAME_DATA = {"keyword", "gem", "unique", "affinity", "ascendancy", "passive", "base", "rune"}
TEXT = 6000             # characters of JSON one page of text may take
NOT_CURRENT = "Not current: "
MAIN = r"in-short$|numbers|pitfalls$|where-pob-|how-pob-"     # the sections of a mechanics page worth giving unasked
GAP = "Try the game's own term. If the harness really lacks it, log where you looked instead (gaps/README.md)."
NOT_SEEN = "Something was missing from this copy, so this does not show that the harness lacks it."


# --- shared ------------------------------------------------------------------
@lru_cache(maxsize=1)
def index():
    """The search index. One process answers one call, so it can't go out of date."""
    import find
    return find.Index()


def missing() -> list[dict]:
    """Warnings for what could not be searched here."""
    import find
    gone = find.missing_data().removeprefix("WARNING: ")
    out = [warn("source_unavailable", gone)] if gone else []
    if not index().db.execute("select 1 from t where kind = 'library' limit 1").fetchone():
        out.append(warn("source_unavailable", "The library (research/curated) is not in this copy, so it was not searched."))
    return out


def nothing(message: str, gone: list[dict], hint: str = GAP, **more) -> Problem:
    """Nothing found. It is only an answer when every place could be read."""
    if gone:
        return Problem("unavailable", f"{message} {NOT_SEEN}", warnings=gone, **more)
    return Problem("not_found", f"{message} {hint}".strip(), **more)


def cite(row: tuple) -> dict:
    """The source entry of one find.py row."""
    kind, ref, _, _, _, path, line, _ = row
    m = index().meta(row)
    confidence = m["confidence"]
    if kind in GAME_DATA and (kind != "gem" or (m["status"] or "").startswith("1.0 values")):
        confidence = "game-data"
    reviewed = m["reviewed"] == "reviewed" if kind == "library" else None
    return source(ref, kind, f"{path}:{line}", m["game_version"], confidence, reviewed=reviewed, stale=m["status"] == "stale")


def said(row: tuple, text: str) -> str:
    return NOT_CURRENT + text if index().meta(row)["status"] == "stale" else text


def title(row: tuple) -> str:
    return f"{row[2]} > {row[3]}" if row[3] else row[2]


def state(row: tuple) -> dict:
    """A status worth showing: a decision that is only proposed, a test that is parked, a gem that was removed."""
    status = index().meta(row)["status"]
    return {"status": status} if status and status not in ("current", "curated") else {}


def test_id(row: tuple) -> str:
    """T-0003 for a test's own section in a file of several tests, else the file's id."""
    found = re.search(r"#(t-\d{4})\b", row[1])
    return found[1].upper() if found else row[1].split("#")[0]


def cautions(rows: list[tuple]) -> list[dict]:
    """What a hit's own fields don't show: tests that were perhaps never run, gems that are gone."""
    out = []
    tests = list(dict.fromkeys(test_id(r) for r in rows if r[0] == "test" and r[1].startswith("T-")))
    if tests:
        out.append(warn("not_measured", f"These test notes don't show whether the test was ever run in game: ask get_test_results ({', '.join(tests)})."))
    for r in rows:
        status = index().meta(r)["status"] or ""
        if r[0] == "gem" and not status.startswith("1.0 values"):
            gone = status.startswith(("removed", "legacy"))
            out.append(warn("not_obtainable" if gone else "partial_data", f"{r[2]}: {status or 'status unknown'}."))
    return out


def unmatched(query: str, texts: list[str]) -> tuple[list[str], int]:
    """(the query's content words that none of the texts holds, how many content words it has). Word endings are ignored."""
    import find
    asked = [w for w in dict.fromkeys(words(query)) if w not in find.STOP and len(w) > 1]
    held = {w[:5] for t in texts for w in words(t)}

    def there(w: str) -> bool:
        stem = (w.rstrip("s") if len(w) > 3 else w)[:5]
        return any(h.startswith(stem) for h in held)
    return [w for w in asked if not (there(w) or there(find.ALIASES.get(w, w)))], len(asked)


def holds(text: str, name: str) -> bool:
    """text has every content word of name."""
    absent, asked = unmatched(name, [text])
    return bool(asked) and not absent


# --- search_knowledge --------------------------------------------------------
def search_knowledge(query: str, limit: int, offset: int, kinds: list[str] | None = None) -> Answer:
    import find
    ix, gone, only = index(), missing(), set(kinds) if kinds else None
    # search() gives its best n, then up to 3 things the question only names.
    found = ix.search(query, offset + limit, only)
    rows, named = found[offset:offset + limit], found[limit:] if not offset else []
    if not rows:
        if offset:
            raise Problem("not_found", f"There are no more than {offset} matches.", retry=next_call("search_knowledge", query=query, kinds=kinds))
        if only:
            raise nothing("Nothing of these kinds matches.", gone, "Search all kinds.", retry=next_call("search_knowledge", query=query))
        raise nothing("Nothing matches.", gone)

    hits = []
    for r in rows:
        hit = {"ref": r[1], "title": title(r), "text": said(r, find.snippet(r[4], query))}
        if r[0] != "raw":  # only the start of a raw capture is indexed, so its length isn't known here
            hit["chars"] = len(r[4])
        hits.append(hit | state(r))
    absent, asked = unmatched(query, [" ".join(r[1:5]) for r in rows + named])
    data = {"query": query[:200], "hits": hits, "also_named": [r[1] for r in named], "words_not_found": absent[:8],
            "use_instead": instead(query, rows[0])}
    warnings = gone + ([warn("words_not_found")] if len(absent) * 2 > asked else []) + cautions(rows + named)

    def page(kept: int) -> dict:
        return next_call("search_knowledge", query=query, kinds=kinds, limit=limit, offset=offset + kept)
    more = None
    if len(ix.search(query, offset + limit + 1, only)) > offset + limit:
        more = {"reason": "there are more matches", "next": page(limit) if offset + limit <= 1000 else None}
    else:
        pages = [r[1].split("#")[0] for r in found]
        full = next((p for p in pages if pages.count(p) >= find.PER_SOURCE), None)
        if full:
            more = {"reason": f"no other pages match, but at most {find.PER_SOURCE} sections of one page are shown; {full} has more",
                    "next": next_call("read_source", ref=full)}
    return Answer(data, [cite(r) for r in rows], warnings, more, independent=True, cut="hits", paired=True, page=page)


def instead(query: str, first: tuple) -> dict | None:
    """The tool that answers this better than a text search."""
    import find
    if find.hint(query):  # "which uniques ..." is a filter
        return next_call("filter_uniques", build=query, new_in_1_0="new" in find.tokens(query))
    row = re.search(r"\b(?:V|PV|C|SP|PM|R|S)-\d{4}\b", query, re.I)
    if row and lookup(row[0]):
        return next_call("read_source", ref=row[0].upper())
    if {"price", "prices", "cost", "costs", "worth"} & set(find.tokens(query)):
        whole, part = index().named(query, {"unique", "affinity", "gem", "base", "rune"})
        if whole or part:
            return next_call("get_market_history", item=(whole + part)[0][2])
    test = re.search(r"\bT-\d{4}\b", query, re.I)
    if test:
        return next_call("get_test_results", query=test[0].upper())
    items = [index().row(i) for i in index().names.get(tuple(find.tokens(query)), [])]
    if any(r[0] != "keyword" for r in items):
        return next_call("get_item", name=query)
    if first[0] == "test" and first[1].startswith("T-"):
        return next_call("get_test_results", query=test_id(first))
    return None


# --- read_source -------------------------------------------------------------
# Sources the other tools cite that are data files, not texts.
OTHER_REFS = {"d-prices": "get_market_history", "build:": "get_build", "build-gallery": "get_build", "ledgers/verdicts": "get_verdicts",
              "ledgers/combos": "get_verdicts", "ledgers/predictions": "get_test_results"}


def lookup(ref: str) -> list[tuple]:
    """find.py's rows for a ref. T-0003 is a section of the file T-0002..T-0008, so it is looked up there."""
    ix = index()
    rows = ix.open(ref)
    if not rows and re.fullmatch(r"T-\d{4}", ref, re.I):
        for (r,) in ix.db.execute("select ref from t where kind = 'test' and ref like '%..%#t-%'"):
            if r.split("#")[1].startswith(ref.lower() + "-"):
                return ix.open(r)
    return rows


def piece(text: str, offset: int) -> str:
    """The part of text from offset that fits one answer, ending after a line or word where it can."""
    part = text[offset:offset + TEXT]
    while size(part) > TEXT:
        part = part[:len(part) * 3 // 4]
    if offset + len(part) < len(text):
        for end in ("\n", " "):
            if end in part:
                return part[:part.rindex(end) + 1]
    return part


def read_source(ref: str, whole_page: bool, offset: int) -> Answer:
    import find
    gone = missing()
    rows = lookup(ref)
    if rows and whole_page:
        rows = lookup(rows[0][1].split("#")[0])
    if not rows:
        for start, tool in OTHER_REFS.items():
            if ref.lower().startswith(start):
                raise Problem("invalid", f"{ref[:80]} is where {tool} read its answer, not a text to open: ask {tool}.", choices=[tool])
        raise nothing("No source has this ref.", gone, "", choices=index().near(ref) if len(ref) < 200 else (),
                      retry=next_call("search_knowledge", query=ref))
    first, sections = rows[0], []
    if first[0] == "raw":  # the index holds only its start; the path comes from the index, never from the caller
        keys, start = find.front_matter(whole := (ROOT / first[5]).read_text(encoding="utf-8"))
        text = (keys.get("summary", "") + "\n\n" + whole[start:]).strip()
    elif whole_page:
        text = "\n\n".join((f"## {r[3]}\n" if r[3] else "") + r[4] for r in rows)
    else:
        text = first[4]
        sections = [{"ref": r[1], "chars": len(r[4])} for r in rows[1:]]
    if offset and offset >= len(text):
        raise Problem("invalid", f"offset must be under {len(text)}, the length of this text.")

    part = piece(text, offset)
    end = offset + len(part)
    data = {"ref": first[1], "title": title(first), "text": said(first, part), "offset": offset, "chars": len(text),
            "sections": sections, **state(first)}
    whole_call = next_call("read_source", ref=first[1].split("#")[0], whole_page=True)
    more = None
    if end < len(text):
        more = {"reason": f"characters {end} to {len(text)} of this text",
                "next": next_call("read_source", ref=first[1], whole_page=whole_page or None, offset=end)}
    elif sections:
        more = {"reason": "only the start of the page is given; open a section by its ref, or the whole page", "next": whole_call}
    return Answer(data, [cite(first)], gone + cautions(rows[:1]), more, cut="sections" if sections else None,
                  page=lambda kept: whole_call, budget=BUDGET + 4000)


# --- get_mechanics -----------------------------------------------------------
DOMAINS = ["mechanics", "skills", "items", "endgame", "secrets"]     # preferred in this order; ladder pages (meta) are never a mechanic


def domain(row: tuple) -> int:
    name = row[1].split("/")[0]
    return DOMAINS.index(name) if name in DOMAINS else len(DOMAINS)


def page_about(topic: str) -> tuple | None:
    """The summary row of the library page whose id ends in the topic, else whose title is the topic."""
    import find
    pages = sorted((r for r in index().db.execute(f"select {find.Index.COLS} from t where kind = 'library' and head = ''")
                    if not r[1].startswith("meta/")), key=domain)
    slug, asked = find.slug(topic), words(topic)
    return (next((r for r in pages if slug and r[1].split("/")[-1] == slug), None)
            or next((r for r in pages if asked and words(r[2]) == asked), None))


def named_by(row: tuple, topic: str) -> bool:
    """The page's title or id has the topic, as flasks-charms has flasks."""
    return holds(f"{row[1].split('#')[0]} {row[2]}", topic)


def nearest(topic: str, found: list[tuple]) -> tuple | None:
    """The best search result: its page is named after the topic, else its heading is, else its text has it."""
    fits = [r for r in found if (holds(" ".join(r[1:5]), topic) if "#" in r[1] else named_by(r, topic))
            and not r[1].endswith("#open-questions")]
    return min(fits, key=lambda r: (not named_by(r, topic), not holds(r[3], topic), domain(r), r[1].endswith("#pitfalls")),
               default=None)     # min keeps the search order for ties


def glossary(*names: str) -> tuple | None:
    import find
    for name in names:
        for rowid in index().names.get(tuple(find.tokens(name)), []):
            row = index().row(rowid)
            if row[0] == "keyword":
                return row
    # "detonator" for Detonator Skills, but not "crit" for Crit Resistant: the rest of the term may only be "skills"
    asked = set(words(names[0]))
    fits = [r for r in map(index().row, set.intersection(*(index().name_words.get(w, set()) for w in asked)) if asked else ())
            if r[0] == "keyword" and set(words(r[2])) - asked <= {"skill", "skills"}]
    return fits[0] if len(fits) == 1 else None


def corrections(*names: str) -> list[dict]:
    """PoB corrections in the ledger that hold every word of one of the names, or its initials (MoM)."""
    import ledger
    initials = {"".join(w[0] for w in words(n)) for n in names if len(words(n)) > 2}
    out = []
    for r in ledger.rows("predictions"):
        text = f"{r['mechanic']} {r['skill']} {r['correction']}"
        short = {w.lower() for w in re.findall(r"\b[A-Z][A-Za-z]*[A-Z]\b", text)}  # MoM, but not the word "as"
        if initials & short or any(holds(text, n) for n in names):
            out.append(r)
    return out


def get_mechanics(topic: str, section: str | None = None) -> Answer:
    import find
    import ledger
    ix, gone, warnings = index(), missing(), []
    if ledger.none_yet("predictions"):
        warnings.append(warn("source_unavailable", "The ledger of Path of Building's known misses is not in this copy, so none are listed. "
                                                   "That doesn't mean there are none."))
    exact = page_about(topic)
    found = [r for r in ix.search(topic, 20, {"library"}) if not r[1].startswith("meta/")]
    chosen = None if exact else nearest(topic, found)
    page = exact or (ix.open(chosen[1].split("#")[0])[0] if chosen else None)
    game = glossary(topic, *([exact[2], exact[1].split("/")[-1]] if exact else []))
    thing = None if exact or game or (chosen and named_by(chosen, topic)) or corrections(topic) else ix.db.execute(
        "select kind, title from t where title = ? collate nocase and kind in ('gem', 'unique', 'base', 'rune')", (topic.strip(),)).fetchone()
    if thing:  # the nearest page only mentions it, and its numbers are about something else
        raise nothing(f"{thing[1]} is a {thing[0]}, not a mechanic: get_item says what it does.", gone, "", choices=[chosen[1]] if chosen else [],
                      retry=next_call("get_item", name=thing[1]))
    if not (page or game):
        raise nothing("No library page or glossary entry covers this.", gone, retry=next_call("search_knowledge", query=topic))
    if not exact:
        warnings.append(warn("partial_data", f"No page is about exactly this. The nearest is {chosen[1]}." if chosen else
                             "Only the game's own glossary covers this."))

    parts = [r for r in ix.open(page[1].split("#")[0]) if "#" in r[1]] if page else []
    names = {r[1].split("#")[1]: r for r in parts}
    if section:
        want = find.slug(section.split("#")[-1])
        fits = [want] if want in names else [n for n in names if want and want in n]
        if len(fits) != 1:
            raise Problem("ambiguous" if fits else "invalid", f"{page[1] if page else 'The glossary'} has no one section {section[:80]!r}.",
                          choices=fits or names, all_choices=True)
    elif chosen and not named_by(chosen, topic):
        fits = [chosen[1].split("#")[1]]
    else:
        own = next((n for n in names if chosen and holds(names[n][3], topic)), None)
        fits = [n for n in names if n == own or re.match(MAIN, n)]
    sections, cut = {}, None
    for n in fits:
        body = names[n][4]
        part = piece(body, 0)
        sections[n] = said(names[n], part)
        if len(part) < len(body):
            cut = cut or next_call("read_source", ref=names[n][1], offset=len(part))
    others = [{"ref": r[1], "chars": len(r[4])} for n, r in names.items() if n not in fits]

    fixes = corrections(topic, *([exact[2]] if exact else []))
    rows = ([page] if page else []) + ([game] if game else []) + [ix.open(r["id"])[0] for r in fixes]
    summary = said(page, page[4]) if page and "#" not in page[1] else None
    here = page[1].split("#")[0] if page else None
    data = {"topic": topic[:200], "page": here, "title": page[2] if page else None, "summary": summary,
            "sections": sections, "other_sections": others,
            "game_text": {"ref": game[1], "text": game[4]} if game else None,
            "pob_corrections": [{k: r[k] for k in ("id", "mechanic", "skill", "correction", "confidence", "basis")} for r in fixes],
            "related": [p for p in dict.fromkeys(r[1].split("#")[0] for r in found if holds(" ".join(r[1:5]), topic)) if p != here][:3]}
    more = None
    if cut:
        more = {"reason": "a section is longer than fits here", "next": cut}
    elif others:
        more = {"reason": "other sections are listed, not shown", "next": next_call("read_source", ref=others[0]["ref"])}
    return Answer(data, [cite(r) for r in rows], gone + warnings, more)


# --- what a client sees ------------------------------------------------------
def schema(required: list[str], **props) -> dict:
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


REVIEW = " A source marked reviewed was checked against its sources; that doesn't mean the owner approved it."

TOOLS = [
    Tool("search_knowledge",
         "Search everything the project knows about Path of Exile 2 (library pages, decisions, in-game tests, past build lessons, "
         "gems, uniques, game glossary) and get the few best matches, each with where it is from and how far to trust it. Use it first "
         "for any question that isn't about one named item, one mechanic, one build or a price. Returns short extracts; open one with "
         "read_source. It matches words, not meaning: use the game's own terms." + REVIEW,
         schema(["query"],
                query={"type": "string", "description": "The question or key words, in game terms."},
                kinds={"type": "array", "items": {"type": "string", "enum": KINDS},
                       "description": "Only these kinds of source. Leave out to search all."},
                limit={"type": "integer", "description": "Matches to return.", "default": 5, "minimum": 1, "maximum": 20},
                offset={"type": "integer", "description": "Skip this many; use the value given in more.next.", "default": 0,
                        "minimum": 0, "maximum": 1000}),
         search_knowledge,
         ({"query": "does Blink wind-up add to its cooldown"}, {"query": "why no memory reading", "kinds": ["decision"]},
          {"query": "any new uniques for a poison build", "limit": 3})),
    Tool("read_source",
         "Read one source by its ref, as given in any result: a library section, decision, test, ledger row, gem or raw note. A page's "
         "ref returns its summary and the list of its sections; add #section for the text. Long text comes in parts: follow more.next.",
         schema(["ref"],
                ref={"type": "string", "description": "A ref from another result, such as \"mechanics/bleed#numbers\", \"V-0041\" or \"T-0003\"."},
                whole_page={"type": "boolean", "description": "Give the whole page, not only its summary or one section.", "default": False},
                offset={"type": "integer", "description": "Start at this character; use the value given in more.next.", "default": 0,
                        "minimum": 0, "maximum": 10_000_000}),
         read_source,
         ({"ref": "mechanics/bleed#numbers"}, {"ref": "T-0003"}, {"ref": "mechanics/bleed", "whole_page": True})),
    Tool("get_mechanics",
         "Explain one game mechanic as it works in 1.0: the short rule, the numbers, the pitfalls, where Path of Building gets it "
         "wrong, and the game's own glossary text. Use it before calculating or advising on anything involving that mechanic (poison, "
         "armour, leech, charges, culling strike...). For one gem or item use get_item." + REVIEW,
         schema(["topic"],
                topic={"type": "string", "description": "The mechanic, such as \"bleed\", \"energy shield\" or \"mind over matter\"."},
                section={"type": "string", "description": "One section by its heading, when the short version is not enough. "
                                                          "Names are in other_sections."}),
         get_mechanics,
         ({"topic": "bleed"}, {"topic": "mind over matter"}, {"topic": "culling strike", "section": "pitfalls"})),
]
