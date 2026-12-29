#!/usr/bin/env python3
"""Fails when private data is about to go into Git. tools/check.py runs it, so nothing is pushed with it.

  python tools/private_check.py          look now
  python tools/private_check.py hook     as Claude Code's PreToolUse hook: also stops a pull request or comment with such text
  python tools/private_check.py history  what is public already: every commit, file version, pull request, comment and run log on GitHub. A few minutes;
                                         it only reads and prints. --no-logs leaves out the run logs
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

import argparse
import io
import json
import re
import subprocess
import sys
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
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
SAMPLE = r"(?:you|user|runner|the owner|name|me|someone|owner|t|x|example)\b"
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


# ---------------------------------------------------------------- what is public already
def commits(root: Path, heads: list[str], own: re.Pattern | None) -> list[str]:
    """Every commit under these heads: by somebody else than the maintainer, or with private words in its message."""
    out = []
    log = git(root, "log", "-z", "--format=%h%x01%ae%x01%ce%x01%an %cn%x01%B", *heads) or ""
    for name, author, by, people, message in (c.split("\x01") for c in log.split("\0") if c):
        why = [f"the {role} isn't the maintainer" for role, mail in (("author", author), ("committer", by)) if mail != MAINTAINER]
        why += [f"an author on your {OWN_WORDS} list"] if own and own.search(f"{people} {author} {by}") else []
        out += [f"commit {name}: {w}" for w in why + [f"its message holds {w}" for _, w in found(message, own)]]
    return out


def versions(root: Path, heads: list[str], own: re.Pattern | None) -> list[str]:
    """Every version of every file under these heads."""
    out, names = [], {}
    for line in (git(root, "rev-list", "--objects", *heads) or "").splitlines():
        blob, _, name = line.partition(" ")
        if name:
            names.setdefault(blob, name)
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as cat:
        for blob, name in names.items():
            cat.stdin.write(f"{blob}\n".encode())
            cat.stdin.flush()
            _, kind, size = cat.stdout.readline().split()
            text = cat.stdout.read(int(size) + 1)[:-1]
            if kind != b"blob":
                continue
            at = f"{name} (git show {blob[:10]})"
            out += [f"{at}: {why}" for place, why in PLACES.items() if place.search(name)]
            if own and own.search(name):
                out.append(f"git show {blob[:10]}: its file name holds a word on your {OWN_WORDS} list")
            out += [f"{at}, line {line}: holds {why}" for line, why in found(text.decode("utf-8", errors="replace"), own)]
        cat.stdin.close()
    return out


def api(path: str) -> bytes:
    """What GitHub's REST interface answers to a read."""
    done = subprocess.run(["gh", "api", "--method", "GET", path], capture_output=True)
    if done.returncode:
        raise OSError(done.stderr.decode(errors="replace").strip() or "no answer")
    return done.stdout


def listed(path: str) -> list[dict]:
    """Every page of a list."""
    out = []
    for page in range(1, 1000):
        got = json.loads(api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}"))
        rows = got if isinstance(got, list) else got.get("workflow_runs", [])
        out += rows
        if len(rows) < 100:
            break
    return out


def talk(repo: str, own: re.Pattern | None) -> list[str]:
    """Titles, texts and comments of pull requests, issues and commits. GitHub keeps older versions of an edited text, which only its page shows."""
    out = []
    issues = listed(f"repos/{repo}/issues?state=all")
    pulls = [p["number"] for p in issues if "pull_request" in p]
    if pulls:
        out.append(f"{len(pulls)} pull requests ({', '.join(f'#{n}' for n in pulls)}): the edit history of their texts can only be read on their pages")
    paths_ = [f"repos/{repo}/issues/comments", f"repos/{repo}/pulls/comments", f"repos/{repo}/comments", f"repos/{repo}/releases", *(f"repos/{repo}/pulls/{n}/reviews" for n in pulls)]
    for row in issues + [r for p in paths_ for r in listed(p)]:
        said = "\n".join(str(row.get(k) or "") for k in ("title", "name", "body"))
        out += [f"{row['html_url']}: holds {why}" for _, why in found(said, own)]
    return out


def run_logs(repo: str, own: re.Pattern | None) -> list[str]:
    """The logs of every finished run, eight at a time."""
    def read(run: dict) -> list[str]:
        at = f"run log {run['id']}"
        try:
            with zipfile.ZipFile(io.BytesIO(api(f"repos/{repo}/actions/runs/{run['id']}/logs"))) as box:
                text = "\n".join(box.read(n).decode("utf-8", errors="replace") for n in box.namelist())
        except (OSError, zipfile.BadZipFile) as e:
            return [] if "410" in str(e) else [f"{at}: not read ({str(e)[:80]})"]   # 410: GitHub has deleted it
        return [f"{at}: holds {why}" for _, why in found(text, own)]
    runs = listed(f"repos/{repo}/actions/runs")
    with ThreadPoolExecutor(8) as pool:
        out = [x for got in pool.map(read, [r for r in runs if r["status"] == "completed"]) for x in got]
    unread = [r for r in runs if r["status"] != "completed"]
    return out + ([f"{len(unread)} runs aren't finished, so their logs weren't read"] if unread else [])


def history(root: Path = paths.ROOT, logs: bool = True) -> list[str]:
    """Private text in what GitHub already shows everybody. Reads only: nothing on GitHub or in this copy's branches changes."""
    own = own_words()
    there = [line.split() for line in (git(root, "ls-remote", "origin") or "").splitlines()]
    heads = sorted({commit for commit, ref in there if ref != "HEAD"})
    if not heads:
        raise SystemExit("GitHub's branches can't be read: git ls-remote origin gives nothing")
    if git(root, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "origin", *heads) is None:
        raise SystemExit("GitHub's commits can't be fetched: git fetch origin")
    extra = [ref for _, ref in there if ref.startswith("refs/heads/") and ref != "refs/heads/main"]
    out = [f"branch {ref.removeprefix('refs/heads/')} is public beside main" for ref in extra]
    out += [] if own else [f"your own words weren't looked for: {OWN_WORDS} in the private folder is empty or missing"]
    out += commits(root, heads, own) + versions(root, heads, own)
    repo = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", (git(root, "remote", "get-url", "origin") or "").strip())
    if not repo:
        return out + ["origin isn't on GitHub, so there are no pull requests or run logs to read"]
    return out + talk(repo[1], own) + (run_logs(repo[1], own) if logs else [])


def summed(lines: list[str], most: int = 40) -> list[str]:
    """The findings, with those that say the same of many things counted instead of listed."""
    kind = lambda x: re.sub(r"^(commit|run log) \S+|^.*(?=: holds )|^.* \(git show \w+\)(, line \d+)?", r"\1 *", x)  # noqa: E731
    many = Counter(map(kind, lines))
    out, shown = [], Counter()
    for x in lines:
        shown[kind(x)] += 1
        if shown[kind(x)] <= most:
            out.append(x)
        elif shown[kind(x)] == most + 1:
            out.append(f"... and {many[kind(x)] - most} more like the last line; --all lists them")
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
    if sys.argv[1:2] == ["history"]:
        ap = argparse.ArgumentParser(description="Private text in what GitHub already shows everybody. It only reads.")
        ap.add_argument("--no-logs", action="store_true", help="leave out the run logs, which take most of the time")
        ap.add_argument("--all", action="store_true", help="every finding, also where many are alike")
        a = ap.parse_args(sys.argv[2:])
        bad = history(logs=not a.no_logs)
        print("\n".join(bad if a.all else summed(bad)) or "No private data found in what GitHub shows.")
        return 1 if bad else 0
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
