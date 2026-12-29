#!/usr/bin/env python3
"""Put pages into the library: ids, file names, index rows and page counts are done for you, and clashing ids are fixed.

  python tools/land.py add <draft.md> [...] [--file <data file> ...]   land drafts, together when they cite each other
  python tools/land.py index                                          after editing landed pages: make the indexes match them
  python tools/land.py merge                                          bring main in; give your pages new ids where main took them
  python tools/land.py cites <id> [...]                               what names these pages, in Git and in your private folder; changes nothing

A draft is a filled-in template (governance/templates/raw-entry.md, sorted-note.md, curated-page.md) saved outside research/,
named by its slug: "life-recoup.md". Give it a placeholder id, such as R-new or S-recoup, and cite that placeholder in the
other drafts of the same call: each becomes the real number everywhere. A curated page's id is always its domain and slug.
`add` takes the next number that neither this copy nor any branch on GitHub uses. Two sessions can still pick the same one
before either pushes, which is what `merge` is for. It needs your work committed. Landed raw entries are never changed.
--file copies a source's data file (.jsonl, .tsv...) in beside the raw entries.

Only what changes what an agent would build, craft, price or play belongs here (governance/pipeline.md, step 0).
It writes what you wrote: whether that holds, whether a claim is right, and that a sorted note covers its source, stays your job
(governance/pipeline.md). Then run tools/check.py. Exit code 1 when a draft is refused, and then nothing is written. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAIN = "origin/main"
FINAL = re.compile(r"[RS]-(?!0000)\d{4}")
LANDED = re.compile(r"^id: ([RS])-(\d{4})\s*$", re.M)
FOLDERS = {"raw": "research/raw", "sorted": "research/sorted"}
LETTER = {"raw": "R", "sorted": "S"}


class Refused(Exception):
    """A draft or a merge that needs a person's or an agent's decision."""


def git(*args: str, root: Path, ok: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    if ok and r.returncode:
        raise Refused(f"git {args[0]} failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout


# --- pages ---------------------------------------------------------------------
def fields(text: str, name: str) -> dict[str, str]:
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if not m:
        raise Refused(f"{name}: no front matter. Start from governance/templates/")
    return {k: v.strip().strip('"') for k, v in re.findall(r"^([A-Za-z_]+):[ \t]*(.*)$", m[1], re.M)}


def set_field(text: str, key: str, value: str) -> str:
    head, end, body = text.partition("\n---")
    line = f"{key}: {value}"
    new, n = re.subn(rf"^{key}:.*$", lambda _: line, head, flags=re.M)
    return (new if n else f"{head}\n{line}") + end + body


def swap(text: str, ids: dict[str, str]) -> str:
    """Every old id replaced by its new one, all at once, so a chain (4 to 5, 5 to 6) can't run on."""
    if not ids:
        return text
    names = "|".join(re.escape(x) for x in sorted(ids, key=len, reverse=True))
    return re.sub(rf"(?<![\w-])(?:{names})(?![\w-])", lambda m: ids[m[0]], text)


def kind_of(front: dict[str, str], name: str) -> str:
    for kind, key in (("raw", "source_type"), ("curated", "sources"), ("sorted", "from")):
        if key in front:
            return kind
    raise Refused(f"{name}: not a raw entry (source_type), a sorted note (from) or a curated page (sources)")


# --- numbers -------------------------------------------------------------------
def used(root: Path) -> dict[str, int]:
    """The highest R and S number in this copy and on every branch this copy knows."""
    top = {"R": 0, "S": 0}
    texts = [f.read_text(encoding="utf-8")[:400] for folder in FOLDERS.values() for f in (root / folder).glob("*.md")]
    refs = git("for-each-ref", "--format=%(refname)", "refs/remotes/origin", root=root, ok=False).split()
    if refs:
        texts.append(git("grep", "-h", "-E", "^id: [RS]-[0-9]{4}", *refs, "--", *FOLDERS.values(), root=root, ok=False))
    for letter, number in LANDED.findall("\n".join(texts)):
        top[letter] = max(top[letter], int(number))
    return top


def fetch(root: Path) -> None:
    if subprocess.run(["git", "fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*"], cwd=root, capture_output=True, stdin=subprocess.DEVNULL).returncode:
        print("WARNING: GitHub couldn't be reached, so a number may already be taken on another branch.", file=sys.stderr)


# --- indexes -------------------------------------------------------------------
def row(kind: str, front: dict[str, str], name: str, status: str) -> str:
    listed = ", ".join(check.id_list(front.get("from", "")))
    cells = {"raw": [front["id"], f"[{name}]({name})", front.get("source_type", ""), front.get("game_version", ""), status],
             "sorted": [front["id"], f"[{name}]({name})", front.get("domain", ""), listed, front.get("status", "")],
             "curated": [front["id"], f"[{name}]({name})", front.get("game_version", ""), front.get("confidence", ""), front.get("status", "")]}[kind]
    return "| " + " | ".join(cells + [front.get("summary", "")]) + " |"


def fill_index(folder: Path, kind: str, only: set[str] | None = None, status: dict[str, str] | None = None) -> int:
    """Add missing rows and correct those that differ from their page. `only` limits it to those files. Returns rows written."""
    index, changed = folder / "INDEX.md", 0
    lines = index.read_text(encoding="utf-8").splitlines()
    at = {m[1]: i for i, line in enumerate(lines) if line.startswith("|") and (m := re.search(r"\]\(([^)#]+)\)", line))}
    for name in [n for n, i in at.items() if n.endswith(".md") and "/" not in n and not (folder / n).exists()]:
        lines[at[name]] = None
        changed += 1
    for page in sorted(folder.glob("*.md")):
        if page.name == "INDEX.md" or only is not None and page.name not in only:
            continue
        front, i = fields(page.read_text(encoding="utf-8"), page.name), at.get(page.name)
        kept = check_cells(lines[i])[4] if i is not None and kind == "raw" else "new"
        new = row(kind, front, page.name, (status or {}).get(front["id"], kept))
        if i is None:
            rows = [j for j, line in enumerate(lines) if line and line.startswith("|")]
            later = next((j for j in rows[2:] if check_cells(lines[j])[0] > front["id"]), None)
            lines.insert(later if later is not None else rows[-1] + 1, new)
            at = {n: j + (j >= (later if later is not None else rows[-1] + 1)) for n, j in at.items()}
        elif check_cells(lines[i]) != check_cells(new):
            lines[i] = new
        else:
            continue
        changed += 1
    if changed:
        index.write_text("\n".join(x for x in lines if x is not None) + "\n", encoding="utf-8")
    return changed


def check_cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def count_pages(root: Path) -> None:
    """The page counts in research/curated/INDEX.md."""
    index = root / "research/curated/INDEX.md"
    lines = index.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if m := re.search(r"\]\(([\w-]+)/INDEX\.md\)", line):
            pages = len([f for f in (index.parent / m[1]).glob("*.md") if f.name != "INDEX.md"])
            cells = line.split("|")
            if len(cells) > 4 and cells[3].strip() != str(pages):
                cells[3] = f" {pages} "
                lines[i] = "|".join(cells)
    index.write_text("\n".join(lines) + "\n", encoding="utf-8")


def fill_all(root: Path) -> int:
    n = fill_index(root / FOLDERS["raw"], "raw") + fill_index(root / FOLDERS["sorted"], "sorted")
    for folder in sorted(p for p in (root / "research/curated").iterdir() if p.is_dir()):
        n += fill_index(folder, "curated")
    count_pages(root)
    return n


# --- add -----------------------------------------------------------------------
def add(drafts: list[Path], files: list[Path], root: Path = ROOT) -> list[str]:
    """Land the drafts. Everything is worked out and checked before the first file is written. Returns lines for the caller."""
    fetch(root)
    top, today, ids, pages = used(root), f"{datetime.now(timezone.utc):%Y-%m-%d}", {}, []
    for path in drafts:
        if (root / "research").resolve() in path.resolve().parents:
            raise Refused(f"{path.name}: already in research/. Edit it there, then run: land.py index")
        text = path.read_text(encoding="utf-8")
        front = fields(text, path.name)
        kind, old = kind_of(front, path.name), front.get("id", "")
        slug = re.sub(r"^\d{4}-\d\d-\d\d_", "", path.stem)
        domain = front.get("domain", "")
        if kind != "raw":
            slug = slug.removeprefix(f"{domain}_")
            if domain not in check.DOMAINS:
                raise Refused(f"{path.name}: domain must be one of {', '.join(sorted(check.DOMAINS))}")
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", slug):
            raise Refused(f"{path.name}: name the draft by its slug, in lowercase with hyphens")
        if kind == "curated":
            new, where = f"{domain}/{slug}", f"research/curated/{domain}/{slug}.md"
            text = set_field(set_field(text, "reviewed", "pending"), "updated", today)
        else:
            if FINAL.fullmatch(old):
                raise Refused(f"{path.name}: give it a placeholder id such as {LETTER[kind]}-new, not {old}: the number is picked for you")
            top[LETTER[kind]] += 1
            new = f"{LETTER[kind]}-{top[LETTER[kind]]:04d}"
            where = f"{FOLDERS[kind]}/" + (f"{front.get('retrieved', '')}_{slug}.md" if kind == "raw" else f"{domain}_{slug}.md")
            if old in ids:
                raise Refused(f"{path.name}: two drafts have the id {old!r}. Give each its own placeholder")
            if old:
                ids[old] = new
        pages.append((kind, new, root / where, set_field(text, "id", new)))
    pages = [(kind, new, where, swap(text, ids)) for kind, new, where, text in pages]

    problems, raw_ids = [], {n for k, n, *_ in pages if k == "raw"} | landed_ids(root, "raw")
    sorted_ids = {n for k, n, *_ in pages if k == "sorted"} | landed_ids(root, "sorted")
    for kind, _, where, text in pages:
        front = fields(text, where.name)
        problems += [f"{where.name}: '{key}' is missing" for key in check.REQUIRED[kind] if not front.get(key) or front[key].startswith("<")]
        problems += [f"{where.name}: '{key}' must be one of {', '.join(sorted(allowed))}" for key, allowed in check.ENUMS.items()
                     if key in check.REQUIRED[kind] and front.get(key) and front[key] not in allowed]
        if kind in check.STATUS and front.get("status") and front["status"] not in check.STATUS[kind]:
            problems.append(f"{where.name}: 'status' must be one of {', '.join(sorted(check.STATUS[kind]))}")
        summary = front.get("summary", "")
        if len(summary) > 120:
            problems.append(f"{where.name}: the summary has {len(summary)} characters and may have 120: cut {len(summary) - 120}. It fits up to \"...{summary[90:120]}\"")
        if "|" in summary:
            problems.append(f"{where.name}: the summary must be without |")
        if kind == "raw" and not re.fullmatch(r"\d{4}-\d\d-\d\d", front.get("retrieved", "")):
            problems.append(f"{where.name}: 'retrieved' must be a date, YYYY-MM-DD")
        for key, known in (("from", raw_ids), ("sources", sorted_ids)):
            problems += [f"{where.name}: '{key}' names {ref}, which isn't in the library or among these drafts"
                         for ref in check.id_list(front.get(key, "")) if ref not in known]
        if where.exists():
            problems.append(f"{where.relative_to(root).as_posix()} exists already")
    targets = [(f, root / FOLDERS["raw"] / f.name) for f in files]
    problems += [f"{f} can't be read" for f, _ in targets if not f.is_file()] + [f"research/raw/{t.name} exists already" for _, t in targets if t.exists()]
    if len({w for _, _, w, _ in pages}) < len(pages):
        problems.append("two drafts would become the same file")
    if problems:
        raise Refused("\n".join(problems))

    for source, target in targets:
        shutil.copyfile(source, target)
    for _, _, where, text in pages:
        where.write_text(text.rstrip() + "\n", encoding="utf-8")
    fronts = [(kind, fields(text, where.name)) for kind, _, where, text in pages]
    cited = {ref for kind, front in fronts if kind == "sorted" for ref in check.id_list(front["from"])}
    status = {new: "sorted" for kind, new, *_ in pages if kind == "raw" and new in cited}
    for folder, kind in {(where.parent, kind) for kind, _, where, _ in pages}:
        fill_index(folder, kind, {w.name for _, _, w, _ in pages if w.parent == folder}, status)
    count_pages(root)
    return [f"{new}  {where.relative_to(root).as_posix()}" for _, new, where, _ in pages] + [f"data  research/raw/{t.name}" for _, t in targets]


def landed_ids(root: Path, kind: str) -> set[str]:
    return {m[1] + "-" + m[2] for f in (root / FOLDERS[kind]).glob("*.md") if (m := LANDED.search(f.read_text(encoding="utf-8")[:400]))}


# --- merge ---------------------------------------------------------------------
def ids_at(ref: str, root: Path) -> dict[str, str]:
    """{id: file} of the raw and sorted pages at a commit."""
    out = git("grep", "-E", "^id: [RS]-[0-9]{4}", ref, "--", *(f"{f}/*.md" for f in FOLDERS.values()), root=root, ok=False)
    return {m[2]: m[1] for m in re.finditer(r"^[^:\n]+:(.+?\.md):id: ([RS]-\d{4})\s*$", out, re.M)}


def renumber(root: Path) -> dict[str, str]:
    """New numbers for this branch's own pages whose number main gave to another page, written into the lines this branch added."""
    base = git("merge-base", "HEAD", MAIN, root=root, ok=False).strip()
    if not base:
        raise Refused("this copy's history is too short to compare with main. Run: git fetch --unshallow origin")
    before, mine, theirs = (ids_at(ref, root) for ref in (base, "HEAD", MAIN))
    top, ids = used(root), {}
    for old in sorted(mine):
        if old not in before and old in theirs and theirs[old] != mine[old]:
            top[old[0]] += 1
            ids[old] = f"{old[0]}-{top[old[0]]:04d}"
    if not ids:
        return ids
    for name in git("diff", "--name-only", "-z", "--diff-filter=AM", base, "HEAD", root=root).split("\0"):
        path = root / name
        if not name or not path.is_file():
            continue
        try:
            lines = path.read_bytes().decode("utf-8").split("\n")
        except UnicodeDecodeError:
            continue
        diff = git("diff", "-U0", base, "HEAD", "--", name, root=root)
        for start, count in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff, re.M):
            for i in range(int(start) - 1, int(start) - 1 + int(count or 1)):
                lines[i] = swap(lines[i], ids)
        path.write_bytes("\n".join(lines).encode("utf-8"))
    return ids


def is_index(name: str) -> bool:
    return re.fullmatch(r"research/(raw|sorted|curated(/[\w-]+)?)/INDEX\.md", name) is not None


def merge(root: Path = ROOT) -> list[str]:
    if git("status", "--porcelain", "--untracked-files=no", root=root).strip():
        raise Refused("commit your work first, so that nothing of it can be lost")
    fetch(root)
    ids, said = renumber(root), []
    if ids:
        git("commit", "-qam", "Give pages new ids where main took theirs", root=root)
        said = [f"{old} is now {new}" for old, new in ids.items()] + ["Change those ids in anything outside this repository that names them, such as a saved verdict."]
    if subprocess.run(["git", "merge", "--no-edit", MAIN], cwd=root, capture_output=True, stdin=subprocess.DEVNULL).returncode:
        clashes = git("diff", "--name-only", "--diff-filter=U", "-z", root=root).split("\0")[:-1]
        others = [c for c in clashes if not is_index(c)]
        if others or not clashes:
            git("merge", "--abort", root=root, ok=False)
            raise Refused("main and your branch both changed " + (", ".join(others) or "something Git can't merge") + ": merge by hand, then run land.py index")
        # An index is made of its pages, so main's copy plus this branch's rows is the merge. A raw row's status is only in the index.
        mine = raw_status(git("show", f"HEAD:{FOLDERS['raw']}/INDEX.md", root=root))
        for name in clashes:
            git("checkout", "--theirs", "--", name, root=root)
        theirs = raw_status((root / FOLDERS["raw"] / "INDEX.md").read_text(encoding="utf-8"))
        fill_index(root / FOLDERS["raw"], "raw", status={i: s for i, s in mine.items() if theirs.get(i, "new") in ("new", "raw")})
        fill_all(root)
        git("add", "--", *clashes, "research/curated/INDEX.md", root=root)
        git("commit", "-q", "--no-edit", root=root)
        said.append("both sides had changed " + ", ".join(clashes) + ": rebuilt from the pages")
    elif fill_all(root) or git("status", "--porcelain", "--untracked-files=no", root=root).strip():
        git("commit", "-qam", "Make the library indexes match their pages", root=root)
    return [*said, "main is merged. Now run: python tools/check.py"]


def raw_status(index: str) -> dict[str, str]:
    return {c[0]: c[4] for line in index.splitlines() if line.startswith("| R-") and len(c := check_cells(line)) > 5}


# --- cites ---------------------------------------------------------------------
PRIVATE = ("ledgers/**/*.jsonl", "ledgers/**/*.md", "builds/**/*.reasons.json", "builds/**/*.md")   # where private work names a page


def cites(ids: list[str], root: Path = ROOT, private: Path | None = None) -> dict[str, dict]:
    """{id: {"page": its own file or None, "git": {file: [line numbers]}, "private": {file: [...]}}}: what a page that goes would leave pointing at nothing."""
    import paths
    private = private or paths.private()
    word = re.compile(rf"(?<![\w/-])(?:{'|'.join(re.escape(i) for i in sorted(ids, key=len, reverse=True))})(?![\w-]|/\w)")
    out = {i: {"page": None, "git": {}, "private": {}} for i in ids}
    listed = git("grep", "-lIF", *(x for i in ids for x in ("-e", i)), root=root, ok=False).splitlines()
    for where, base, files in (("git", root, (root / f for f in listed)), ("private", private, (f for g in PRIVATE for f in private.glob(g)))):
        for file in files:
            try:
                text = file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            name = file.relative_to(base).as_posix()
            for n, line in enumerate(text.splitlines(), 1):
                for i in dict.fromkeys(word.findall(line)):
                    if where == "git" and name.startswith("research/") and line.strip() == f"id: {i}":
                        out[i]["page"] = name
                    else:
                        out[i][where].setdefault(name, []).append(n)
    for found in out.values():
        found["git"].pop(found["page"], None)   # a page may name itself
    return out


def told_cites(found: dict[str, dict]) -> list[str]:
    lines = []
    for i, x in found.items():
        own = {f: n for f, n in x["git"].items() if is_index(f)}
        lines.append(f"{i}: {x['page'] or 'no page has this id'}" + (f"; its index row in {', '.join(own)}" if own else ""))
        for where, words in (("git", ""), ("private", " (private folder)")):
            lines += [f"  {f}:{','.join(map(str, n[:8]))}{'...' if len(n) > 8 else ''}{words}" for f, n in sorted(x[where].items()) if not (where == "git" and f in own)]
        if not (x["git"].keys() - own.keys() or x["private"]):
            lines.append("  nothing else names it")
    return lines + ["Taking a landed page away is the owner's to allow; a raw entry is never changed."]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    a = sub.add_parser("add", help="land drafts")
    a.add_argument("drafts", nargs="+", type=Path)
    a.add_argument("--file", action="append", default=[], type=Path, help="a source's data file, copied in beside the raw entries")
    sub.add_parser("index", help="make the indexes match the pages")
    sub.add_parser("merge", help="bring main in and fix clashing ids")
    c = sub.add_parser("cites", help="list what names these pages")
    c.add_argument("ids", nargs="+", metavar="id")
    args = ap.parse_args()
    try:
        if args.do == "add":
            print("\n".join(add(args.drafts, args.file)) + "\nNow run: python tools/check.py")
        elif args.do == "cites":
            print("\n".join(told_cites(cites(args.ids))))
        elif args.do == "index":
            print(f"{fill_all(ROOT)} index row(s) written.")
        else:
            print("\n".join(merge()))
    except Refused as e:
        print(f"REFUSED\n{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
