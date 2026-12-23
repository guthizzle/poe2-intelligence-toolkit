#!/usr/bin/env python3
"""Fails when private data is about to go into Git. tools/check.py runs it, so nothing is pushed with it.

  python tools/private_check.py          look now
  python tools/private_check.py hook     as Claude Code's PreToolUse hook: also stops a pull request or comment with such text
  python tools/private_check.py push     as Git's pre-push hook: also stops a maintainer's push to another branch than main

A git hook (tools/git-hooks/pre-push, switched on by setup and by `task.py start`) runs it before every push.
It looks at every file Git holds or would take, and at the commits main doesn't have yet:
  - places and kinds of file that are private by the rule in CLAUDE.md, "Where things go": ledgers, prices, databases, builds
  - text that is private wherever it stands: mail addresses, home folders, session links, keys, whole build codes
  - your own words: put your name, characters and accounts in never-in-git.txt in the private folder (tools/paths.py), one per
    line. The list stays there, and a match is reported without repeating the word.
It can't tell that a sentence is about somebody's sale or opinion: reread what you add. Stdlib only.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402

OWN_WORDS = "never-in-git.txt"
MAINTAINER = "maintainer@example.invalid"
PLACES = {
    re.compile(r"^ledgers/(?!(combos|predictions)\.jsonl$)[^/]*\.jsonl$"): "ledger rows belong in the private folder: python tools/ledger.py add saves them there",
    re.compile(r"^ledgers/postmortems/PM-"): "a post-mortem of an own build belongs in the private folder's ledgers/postmortems/",
    re.compile(r"^data/prices/20|(^|/)(trade|sales)[^/]*\.tsv$"): "prices, searches and sales belong in the private folder",
    re.compile(r"^(workspace|tool-gaps|web-gaps|logs|receipts)/|^local/(paths|job)\.json$"): "this is private data of one copy",
    re.compile(r"\.(sqlite|sqlite3|db)(-wal|-shm|-journal)?$"): "a database is built or filled in each copy, never kept in Git",
    re.compile(r"\.build$"): "a build file belongs in the private folder's builds/",
}
OPEN = re.compile(r"^(examples/|tools/tests/|projects/_template/)")  # where a made-up build may be
BUILD = re.compile(r"<PathOfBuilding2?>")
SAMPLE = r"(?:you|user|name|me|someone|owner|t|x|example)\b"
TEXT = {
    re.compile(r"\b[\w.+-]+@(?!example\.|[\w.-]*\.invalid\b|users\.noreply\.github\.com|anthropic\.com|grindinggear\.com)[a-z\d-]+(?:\.[a-z\d-]+)*\.(?:com|net|org|io|dev|me|uk|de|fr|eu|co|gg)\b", re.I): "a mail address",
    re.compile(rf"\b[A-Z]:[\\/]+Users[\\/]+(?!{SAMPLE}|[<%$.])\w|(?<![\w.])/(?:home|Users)/(?!{SAMPLE}|runner\b|[<%$.])\w", re.I): "a home folder, which names its user",
    re.compile(r"claude\.ai/(?:code/session_|chat/|artifact/|code/artifact/|share/)\w", re.I): "a link to a private session or page",
    re.compile(r"POESESSID\W{1,4}[0-9a-f]{32}\b|\bgh[pousr]_\w{30,}|\bgithub_pat_\w{30,}|\bsk-[\w-]{30,}|\bAKIA[A-Z\d]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY"): "a key or session",
    re.compile(r"\beN[A-Za-z0-9_+/-]{400,}"): "a whole build code",
}


def git(root: Path, *args: str) -> str | None:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return done.stdout if done.returncode == 0 else None


def own_words() -> re.Pattern | None:
    file = paths.private(OWN_WORDS)
    words = [w.strip() for w in file.read_text(encoding="utf-8").splitlines()] if file.exists() else []
    words = [re.escape(w) for w in words if w and not w.startswith("#")]
    return re.compile(rf"(?<!\w)(?:{'|'.join(words)})(?!\w)", re.I) if words else None


def found(text: str, own: re.Pattern | None) -> list[tuple[int, str]]:
    """(line, what is private there) for each kind of private text, the first place of each."""
    kinds = TEXT | ({own: f"a word on your {OWN_WORDS} list"} if own else {})
    return [(text.count("\n", 0, m.start()) + 1, why) for kind, why in kinds.items() if (m := kind.search(text))]


def problems(root: Path = paths.ROOT) -> list[str]:
    own, out = own_words(), []
    listed = git(root, "ls-files", "-z", "-co", "--exclude-standard")
    if listed is None:
        return []  # a download without Git: nothing can be committed from it
    for name in filter(None, listed.split("\0")):
        out += [f"{name}: {why}" for place, why in PLACES.items() if place.search(name)]
        path = root / name
        if not path.is_file():
            continue
        if own and own.search(name):
            out.append(f"a file name holds a word on your {OWN_WORDS} list: rename it")
        text = path.read_bytes().decode("utf-8", errors="replace")
        if BUILD.search(text) and path.suffix == ".xml" and not OPEN.match(name):
            out.append(f"{name}: a build file belongs in the private folder's builds/")
        out += [f"{name}:{line}: holds {why}" for line, why in found(text, own)]
    log = git(root, "log", "-z", "origin/main..HEAD", "--format=%h%x01%an <%ae> %cn <%ce>%x01%B") or ""
    for name, people, message in (commit.split("\x01") for commit in log.split("\0") if commit):
        why = [w for _, w in found(message, own)]
        if own and own.search(people):  # whose name stands on a commit is their choice, unless it is on the list
            why.append(f"an author on your {OWN_WORDS} list")
        out += [f"commit {name}: holds {w}; commit it again without that" for w in why]
    return out


def maintainer(root: Path = paths.ROOT) -> bool:
    """Whether commits from this copy are the maintainer's. Others contribute from a fork, by branch and pull request."""
    return (git(root, "config", "user.email") or "").strip() == MAINTAINER


def branches(refs: str, root: Path = paths.ROOT) -> list[str]:
    """What is wrong with the refs Git is about to push: "<local ref> <commit> <remote ref> <commit>" a line. Deleting one is fine."""
    if not maintainer(root):
        return []
    pushed = [line.split() for line in refs.splitlines() if line.strip()]
    return [f"{there.removeprefix('refs/heads/')}: push to main only (git push origin HEAD:main), once check.py and the tests pass. A branch "
            "is public at once and leads to a pull request, which nobody can delete. Unfinished work can wait in the private folder: "
            "git format-patch origin/main -o <private folder>/unfinished"
            for _, commit, there, _ in pushed if there != "refs/heads/main" and commit.strip("0")]


def switch_on(root: Path = paths.ROOT) -> None:
    """Have git run this before every push from this copy, unless the copy has hooks of its own."""
    if git(root, "rev-parse", "--git-dir") and not (git(root, "config", "core.hooksPath") or "").strip():
        git(root, "config", "core.hooksPath", "tools/git-hooks")


def hook(call: dict) -> str:
    """Why Claude Code must not run this command; empty when it may. It reads the command, not the files the command names."""
    command = str(call.get("tool_input", {}).get("command", ""))
    if call.get("tool_name") not in ("Bash", "PowerShell") or not re.search(r"\bgh\s+(api|pr|issue|release|gist)\b", command):
        return ""
    if maintainer() and re.search(r"\bgh\s+pr\s+create\b|poe2-intelligence-toolkit/pulls['\"]?\s(?=.*(\s-[fF]|--(raw-)?field|--input|POST))", command + " ", re.S):
        return "Blocked: no pull requests here (CLAUDE.md): a session link is added to them and nobody can delete one. Push the checked commit to main."
    bad = sorted({why for _, why in found(command, own_words())})
    return f"Blocked: this text for GitHub holds {', '.join(bad)}. Leave it out, any 'Generated by' link too." if bad else ""


def main() -> int:
    if sys.argv[1:] == ["hook"]:
        why = hook(json.load(sys.stdin))
        print(why, file=sys.stderr)
        return 2 if why else 0
    bad = problems() + (branches(sys.stdin.read()) if sys.argv[1:] == ["push"] else [])
    print("\n".join(bad) or "No private data found in what Git holds or would take.")
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
