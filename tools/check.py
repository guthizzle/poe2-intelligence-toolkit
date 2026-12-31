#!/usr/bin/env python3
"""Check the harness: indexes cover every file, front matter is complete,
ids are unique and cross-references resolve.

Usage: python tools/check.py        (from the repository root or anywhere)
Exit code 0 means pass; 1 means problems were printed.
No third-party dependencies.
"""
from __future__ import annotations

import ast
import builtins
import contextlib
import re
import shutil
import subprocess
import symtable
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import paths  # noqa: E402

DOMAINS = ["mechanics", "skills", "classes", "items", "crafting", "endgame", "secrets", "meta", "patches", "build-craft"]

REQUIRED = {
    "raw": ["id", "title", "summary", "source_type", "source_url", "retrieved", "game_version", "captured_by"],
    "sorted": ["id", "title", "summary", "domain", "from", "game_version", "status"],
    "curated": ["id", "title", "summary", "domain", "game_version", "confidence", "status", "sources", "updated", "reviewed"],
    "decision": ["id", "title", "summary", "status", "date"],
    "dataset": ["id", "title", "summary", "game_version", "rows", "source", "updated"],
    "postmortem": ["id", "title", "summary", "build", "game_version", "date", "status", "archetype"],
    "archetype": ["id", "title", "summary", "game_version", "updated", "status", "confidence"],
}
ENUMS = {
    "source_type": {"official", "wiki", "community", "video", "chat", "in-game", "client-files", "pob-data"},
    "confidence": {"confirmed", "likely", "unverified"},
}
STATUS = {
    "sorted": {"open", "curated"},
    "curated": {"current", "stale"},
    "decision": {"proposed", "working", "accepted", "superseded"},
    "postmortem": {"draft", "final"},
    "archetype": {"current", "stale"},
}

problems: list[str] = []
warnings: list[str] = []


def err(path: Path, msg: str) -> None:
    """A problem in this repository, or a warning when the file is your own and lies in the private data folder."""
    if path.is_relative_to(paths.data_dir()):
        warnings.append(f"your private {path.relative_to(paths.data_dir()).as_posix()}: {msg}")
    else:
        problems.append(f"{path.relative_to(ROOT).as_posix()}: {msg}")


def front_matter(path: Path) -> dict[str, str] | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end == -1:
        return None
    data: dict[str, str] = {}
    for line in text[4:end].splitlines():
        m = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
        if m:
            data[m.group(1)] = m.group(2).strip().strip('"')
    return data


def id_list(value: str) -> list[str]:
    return [v.strip() for v in value.strip("[]").split(",") if v.strip()]


def index_rows(index: Path) -> dict[str, list[str]]:
    """Map each linked target (relative path) to its row's cells."""
    rows: dict[str, list[str]] = {}
    if not index.exists():
        return rows
    for line in index.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or set(line) <= set("|-: "):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        for target in re.findall(r"\]\(([^)]+)\)", line):
            rows[target.split("#")[0]] = cells
    return rows


def check_folder(folder: Path, kind: str | None, summary_col: bool = True) -> dict[str, dict[str, str]]:
    """Check one indexed folder of .md files. Returns id -> front matter."""
    found: dict[str, dict[str, str]] = {}
    index = folder / "INDEX.md"
    if not index.exists():
        err(folder, "missing INDEX.md")
        return found
    rows = index_rows(index)
    for target in rows:
        if not target.startswith("http") and not (folder / target).exists():
            err(index, f"links to missing file {target}")
    for f in sorted(folder.glob("*.md")):
        if f.name in ("INDEX.md", "README.md"):
            continue
        if f.name not in rows:
            err(f, "not listed in its folder's INDEX.md")
        if kind is None:
            continue
        fm = front_matter(f)
        if fm is None:
            err(f, "missing front matter")
            continue
        for key in REQUIRED[kind]:
            if not fm.get(key):
                err(f, f"front matter missing '{key}'")
        for key, allowed in ENUMS.items():
            if key in REQUIRED[kind] and fm.get(key) and fm[key] not in allowed:
                err(f, f"'{key}' must be one of {sorted(allowed)}")
        if kind in STATUS and fm.get("status") and fm["status"] not in STATUS[kind]:
            err(f, f"'status' must be one of {sorted(STATUS[kind])}")
        if len(fm.get("summary", "")) > 120:
            err(f, "summary longer than 120 characters")
        if summary_col and f.name in rows and fm.get("summary") and rows[f.name][-1] != fm["summary"]:
            err(index, f"summary for {f.name} differs from its front matter")
        fid = fm.get("id", "")
        if fid in found or fid in all_ids:
            err(f, f"duplicate id {fid}")
        found[fid] = fm | {"_path": f.as_posix()}
    return found


all_ids: dict[str, dict[str, str]] = {}


def check_agent_brief() -> None:
    """Every new agent must get governance/agent-brief.md (decision 0009)."""
    import json

    import agent_brief  # stdlib only

    body = agent_brief.brief()
    if not body:
        err(agent_brief.BRIEF, "missing the brief block between its markers")
    settings = ROOT / ".claude" / "settings.json"
    try:
        hooks = json.loads(settings.read_text(encoding="utf-8")).get("hooks", {})
    except (OSError, ValueError) as e:
        err(settings, f"unreadable ({e})")
        hooks = {}
    commands = [h.get("command", "") for g in hooks.get("SubagentStart", []) for h in g.get("hooks", [])]
    if not any("tools/agent_brief.py" in c for c in commands):
        err(settings, "SubagentStart hook must run tools/agent_brief.py")
    for agent in sorted((ROOT / ".claude" / "agents").glob("*.md")):
        text = agent.read_text(encoding="utf-8")
        if "Brief: governance/agent-brief.md" not in text or (body and body not in text):
            err(agent, "custom agent must contain 'Brief: governance/agent-brief.md' and the current brief block")


def check_commands(root: Path = ROOT, agent_tools: list[str] | None = None) -> None:
    """COMMANDS.md, the page people read, names every command and agent tool, and none that is gone (owner, 2026-12-25)."""
    page = root / "COMMANDS.md"
    if not page.exists():
        err(page, "missing: it lists every command agents can call")
        return
    if agent_tools is None:
        sys.path.insert(0, str(ROOT))
        from harness import registry
        agent_tools = list(registry.tools())
    commands = {f.name for f in (root / "tools").glob("*.py") if '__name__ == "__main__"' in f.read_text(encoding="utf-8")}
    named = set(re.findall(r"`([a-z0-9_]+(?:\.py)?)`", page.read_text(encoding="utf-8")))
    for name in sorted((commands | set(agent_tools)) - named):
        err(page, f"{name} is missing: add one plain line that says what it gives you")
    for name in sorted(named - commands - set(agent_tools)):
        err(page, f"{name} is no command or agent tool any more: take it out")


def check_oldest_python(root: Path = ROOT) -> None:
    """Every script compiles with the oldest Python we promise: newer ones accept lines that it can't read."""
    oldest = re.search(r"Python (3\.\d+) or newer", (ROOT / "governance" / "setup.md").read_text(encoding="utf-8"))[1]
    if sys.version_info[:2] == tuple(map(int, oldest.split("."))):
        python = [sys.executable]
    elif found := shutil.which(f"python{oldest}"):
        python = [found]
    elif (py := shutil.which("py")) and not subprocess.run([py, f"-{oldest}", "-V"], capture_output=True).returncode:
        python = [py, f"-{oldest}"]
    else:
        warnings.append(f"no Python {oldest} here, so nobody checked that the scripts still run on it")
        return
    script = ("import sys\nfor f in sys.stdin.read().splitlines():\n"
              "    try: compile(open(f, 'rb').read(), f, 'exec', dont_inherit=True)\n"
              "    except SyntaxError as e: print(f'{e.filename}\\t{e.lineno}\\t{e.msg}')")
    files = [str(f) for d in ("harness", "tools", "projects", "examples") for f in (root / d).rglob("*.py")]
    done = subprocess.run([*python, "-I", "-W", "ignore", "-c", script], input="\n".join(files), capture_output=True, text=True)
    for line in done.stdout.splitlines():
        file, number, why = line.split("\t")
        err(Path(file), f"line {number} can't be read by Python {oldest}: {why}")
    if done.returncode:
        problems.append(f"the check with Python {oldest} itself failed: {done.stderr.strip()[-300:]}")


def undefined_names(code: str, file: str) -> list[tuple[int, str]]:
    """(line, name) for each name a script reads that nothing in it defines or imports, as a merge leaves behind."""
    tree = ast.parse(code, file)
    if any(isinstance(n, ast.ImportFrom) and n.names[0].name == "*" for n in ast.walk(tree)):
        return []   # what a star brings can't be seen from here
    scopes = [symtable.symtable(code, file, "exec")]
    for scope in scopes:
        scopes += scope.get_children()   # the list grows while it is read, so every scope is reached
    top, *inner = scopes
    known = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    known |= {s.get_name() for scope in inner for s in scope.get_symbols() if s.is_declared_global() and s.is_assigned()}
    known |= {*dir(builtins), "__file__", "__builtins__", "__annotations__", "__conditional_annotations__"}
    read = {s.get_name() for s in top.get_symbols() if s.is_referenced()} | {s.get_name() for scope in inner for s in scope.get_symbols() if s.is_global() and not s.is_local() and s.is_referenced()}
    lines = {n.id: n.lineno for n in reversed([n for n in ast.walk(tree) if isinstance(n, ast.Name)])}
    return sorted((lines.get(name, 1), name) for name in read - known)


def check_names(root: Path = ROOT) -> None:
    for file in sorted(f for d in ("harness", "tools", "projects", "examples") for f in (root / d).rglob("*.py")):
        with contextlib.suppress(SyntaxError):   # check_oldest_python() reports those
            for line, name in undefined_names(file.read_text(encoding="utf-8"), str(file)):
                err(file, f"line {line} uses {name}, which nothing there defines or imports")


def check_ledgers(raw: dict, srt: dict, curated: dict) -> None:
    """Build-experience ledgers (decision 0014): rows valid, evidence ids resolve."""
    import ledger  # stdlib only

    problems.extend(ledger.problems())
    warnings.extend(ledger.problems(own=True))
    import records  # stdlib only

    gone = records.lost()
    if gone:
        warnings.append(f"{len(gone)} saved rows were changed or vanished in the private folder: python tools/records.py lost")
    led = ROOT / "ledgers"
    check_folder(led, None, summary_col=False)
    pms = check_folder(led / "postmortems", "postmortem")
    arch = check_folder(led / "archetypes", "archetype")
    for fid, fm in pms.items():
        if not re.fullmatch(r"PM-\d{4}", fid):
            err(Path(fm["_path"]), "post-mortem id must look like PM-0001")
        if fm.get("archetype") not in arch and fm.get("archetype") != "none":
            err(Path(fm["_path"]), f"archetype {fm.get('archetype')} is not in ledgers/archetypes")
    for fid, fm in arch.items():
        if fid != Path(fm["_path"]).stem or not fid.startswith("A-"):
            err(Path(fm["_path"]), "archetype id must be A-<slug> and match the file name")
    decisions = {f.name[:4] for f in (ROOT / "decisions").glob("[0-9][0-9][0-9][0-9]-*.md")}
    for name in ledger.LEDGERS:
        for own, r in [(own, r) for own in (False, True) for r in ledger.rows(name, own)]:
            for e in r.get("evidence", []) if isinstance(r.get("evidence"), list) else []:
                ok = (e in raw or e in srt or e in curated or e in pms or e in decisions
                      or e.split("/")[0] in ("gem", "unique", "keyword", "rune", "passive")  # game data, named as find.py does
                      or not re.fullmatch(r"(R|S|PM)-\d{4}|\d{4}|[a-z\-]+/[a-z0-9.\-]+", e))
                if not ok:
                    (warnings if own else problems).append(f"{ledger.shown(name, own)}:{r['_line']}: evidence {e} does not resolve")


def check_sources() -> list[str]:
    """Datasets match the source they were built from, and merged raw captures are untouched. Returns the warnings."""
    import datasets  # stdlib only

    changed, warnings = datasets.raw_changes()
    problems.extend(datasets.problems() + changed)
    return warnings


def check_protocols() -> None:
    """Every test says how its answer is known, and only a saved capture makes it an in-game measurement."""
    import known_by  # stdlib only

    for path in sorted((ROOT / "projects" / "test-lab" / "protocols").glob("T*.md")):
        fm = front_matter(path) or {}
        for problem in known_by.problems(fm.get("known_by", ""), fm.get("id", "")):
            err(path, problem)


def check_receipts() -> None:
    """A build file this change adds or edits needs a valid receipt beside it (decision 0025). Test files don't, nor do the
    examples: nobody is told to play those, and tests/test_examples.py keeps them legal."""
    import receipt  # stdlib only
    import toolkit

    names = (toolkit.git("diff", "--name-only", "--diff-filter=AMR", f"{toolkit.MAIN}...HEAD") or "").splitlines()
    names += [row[3:].strip('"') for row in (toolkit.git("status", "--porcelain", "-uall") or "").splitlines()]
    for name in sorted({n for n in names if n.endswith(".xml") and "/tests/" not in n and not n.startswith("examples/")}):
        path = ROOT / name
        if path.is_file() and b"<PathOfBuilding" in path.read_bytes()[:500] and (why := receipt.problem(path)):
            err(path, f"{why}; run python tools/task.py finish build \"{name}\"")


def check_prices(raw: dict) -> None:
    """Dated prices (decision 0017) and craft files: every row valid."""
    import browsed  # stdlib only
    import listings  # stdlib only
    import prices

    seen = set()
    for path in sorted(prices.PRICES.glob("*/trade.*tsv")):
        for i, r in enumerate(prices.trade_rows(path), 2):
            bad = prices.problems(r)
            if not bad and r["time"][:10] != path.parent.name:
                bad.append(f"time {r['time']} belongs in another day's file")
            if not bad and (r["time"], r["key"].lower()) in seen:
                bad.append(f"{r['key']!r} at {r['time']} appears twice")
            if not bad and re.fullmatch(r"R-\d{4}", r["source"]) and r["source"] not in raw:
                bad.append(f"source {r['source']} does not resolve")
            seen.add((r["time"], (r["key"] or "").lower()))
            for b in bad:
                err(path, f"line {i}: {b}")
    for b in listings.own_problems():
        err(prices.PRICES / "own.tsv", b)
    looks = set()
    for path in sorted(prices.PRICES.glob("*/listings.*tsv")):
        for i, r in enumerate(listings.rows_of(path, listings.COLUMNS), 2):
            bad = listings.problems(r)
            if r["time"][:10] != path.parent.name:
                bad.append(f"time {r['time']} belongs in another day's file")
            if re.fullmatch(r"R-\d{4}", r["source"]) and r["source"] not in raw:
                bad.append(f"source {r['source']} does not resolve")
            look = r["time"], r["id"], path.name == browsed.FILE  # a search and the owner's browsing can see one listing in the same minute
            if look in looks:
                bad.append(f"listing {r['id'][:12]} at {r['time']} appears twice")
            looks.add(look)
            for b in bad:
                err(path, f"line {i}: {b}")


def main() -> int:
    import setup_toolkit
    if none := setup_toolkit.missing_tables():
        print(none)
        return 1
    research = ROOT / "research"

    raw = check_folder(research / "raw", "raw")
    for fid, fm in raw.items():
        if not re.fullmatch(r"R-\d{4}", fid):
            err(Path(fm["_path"]), "raw id must look like R-0001")
    all_ids.update(raw)

    srt = check_folder(research / "sorted", "sorted")
    for fid, fm in srt.items():
        if not re.fullmatch(r"S-\d{4}", fid):
            err(Path(fm["_path"]), "sorted id must look like S-0001")
        for ref in id_list(fm.get("from", "")):
            if ref not in raw:
                err(Path(fm["_path"]), f"'from' names unknown raw id {ref}")
    all_ids.update(srt)

    curated_root = research / "curated"
    cur_rows = index_rows(curated_root / "INDEX.md")
    curated: dict[str, dict[str, str]] = {}
    for d in DOMAINS:
        folder = curated_root / d
        if f"{d}/INDEX.md" not in cur_rows:
            err(curated_root / "INDEX.md", f"domain {d} not listed")
        pages = check_folder(folder, "curated")
        for fid, fm in pages.items():
            expected = f"{d}/{Path(fm['_path']).stem}"
            if fid != expected:
                err(Path(fm["_path"]), f"curated id must be {expected}")
            for ref in id_list(fm.get("sources", "")):
                if ref not in srt:
                    err(Path(fm["_path"]), f"'sources' names unknown sorted id {ref}")
        row = cur_rows.get(f"{d}/INDEX.md")
        if row and row[2] != str(len(pages)):
            err(curated_root / "INDEX.md", f"{d} says {row[2]} pages, the folder has {len(pages)}")
        curated.update(pages)
    for sub in curated_root.iterdir():
        if sub.is_dir() and sub.name not in DOMAINS:
            err(sub, "domain folder not in DOMAINS (add by decision record and update tools/check.py)")
    all_ids.update(curated)

    check_folder(ROOT / "decisions", "decision")
    check_folder(ROOT / "governance" / "templates", None, summary_col=False)

    check_folder(ROOT / "gaps", None, summary_col=False)

    import private_check  # stdlib only

    problems.extend(private_check.problems())

    data_rows = index_rows(ROOT / "data" / "INDEX.md")
    for sub in sorted(p for p in (ROOT / "data").iterdir() if p.is_dir()):
        readme = sub / "README.md"
        if not any(t.rstrip("/").split("/")[0] == sub.name for t in data_rows):
            err(sub, "dataset folder not listed in data/INDEX.md")
        fm = front_matter(readme) if readme.exists() else None
        if fm is None:
            err(sub, "dataset needs README.md with front matter")
            continue
        for key in REQUIRED["dataset"]:
            if not fm.get(key):
                err(readme, f"front matter missing '{key}'")

    for warning in check_sources():
        print(f"warning: {warning}")
    check_oldest_python()
    check_names()
    check_agent_brief()
    check_commands()
    check_ledgers(raw, srt, curated)
    check_protocols()
    check_receipts()
    check_prices(raw)

    import layers  # stdlib only

    for file, why in layers.problems():
        err(ROOT / file, why)

    import trade_paths  # stdlib only

    for path, why in trade_paths.scan(ROOT):
        err(path, why)

    proj_rows = index_rows(ROOT / "projects" / "INDEX.md")
    for sub in sorted(p for p in (ROOT / "projects").iterdir() if p.is_dir()):
        if sub.name == "_template":
            continue
        if not any(t.rstrip("/").split("/")[0] == sub.name for t in proj_rows):
            err(sub, "sub-project not listed in projects/INDEX.md")
        for need in ("README.md", "refs.md"):
            if not (sub / need).exists():
                err(sub, f"sub-project missing {need}")
        refs = sub / "refs.md"
        if refs.exists():
            for ref in re.findall(r"^\|\s*`([a-z]+/[a-z0-9.\-]+)`", refs.read_text(encoding="utf-8"), re.M):
                if ref not in curated:
                    err(refs, f"references unknown curated id {ref}")

    tool_rows = index_rows(ROOT / "tools" / "INDEX.md")
    for f in sorted((ROOT / "tools").rglob("*")):
        if f.is_file() and f.suffix in (".py", ".js", ".lua", ".html", ".sh") and "__pycache__" not in f.parts:
            rel = f.relative_to(ROOT / "tools").as_posix()
            if rel not in tool_rows:
                err(f, "tool not listed in tools/INDEX.md")

    import table_model
    for problem in table_model.problems():
        err(ROOT / "schema", f"{problem} (python tools/table_model.py, decision 0052)")

    for warning in warnings:
        print(f"warning: {warning}")
    if problems:
        print("\n".join(problems))
        print(f"\n{len(problems)} problem(s).")
        return 1
    print(f"OK: {len(raw)} raw, {len(srt)} sorted, {len(curated)} curated pages checked.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
