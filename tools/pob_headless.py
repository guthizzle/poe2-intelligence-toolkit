#!/usr/bin/env python3
"""Run Path of Building (PoE2) headless to measure builds.

PoB's calculator is the harness's measuring stick for build changes
(tools/tree_weights.py uses it to learn what passive clusters are worth).
This tool sets it up at the commit pinned in vendor/pob-poe2.lock and runs a
long-lived PoB process that loads a build and evaluates node changes through
PoB's own tooltip calculator (about 10-20 ms per change once loaded).

Usage:
  python tools/pob_headless.py setup
      clone the full PoB at the pin into vendor/pob-poe2-full (no art over
      5 MB), build LuaJIT at the commit PoB's SimpleGraphic pins (Ubuntu's
      luajit can't parse PoB's `+=`, `continue` and `?.`), write the
      lua-utf8 shim. Needs git, make and a C compiler. Idempotent.
  python tools/pob_headless.py stats <build.xml> [--loadout "<name>"]
      load a build and print its context and base numbers (JSON).

A file that isn't a PoE2 build is refused with the reason, and so is one whose
class or level PoB reads differently. A call PoB doesn't answer in time ends
with an error that carries PoB's own last words.

In code:
  from pob_headless import Pob
  with Pob() as pob:
      info = pob.load("build.xml")      # context, alloc (node ids), base
      m = pob.eval(add=[123], remove=[456])
      pob.loadout("Tiers 11-15 (lvl 86)")   # level 86, from the title; level=N overrides it
      m = pob.swap(gems=[{"group": 3, "index": 2, "name": "Efficiency II"}],
                   items=[{"slot": "Ring 1", "raw": "..."}])   # undone after
      pob.watch(["Living Bomb"])        # from now on every answer's "skills" holds that skill's own hit, crit, ignite and more

On Linux the first Pob starts one PoB that waits, and every Pob is a copy of it: a start takes 0.02 seconds instead of
3 to 4 (decision 0039). It ends 10 minutes after the last call. POE2_POB_WAIT=0 starts a PoB of its own each time.

Every load and tried change goes to the job's private log (tools/runlog.py), whichever script asked.

Running PoB here is upstream PoB code, not anything that touches the game
(decision 0011 is about the game client). No third-party Python packages.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import marshal
import os
import queue
import re
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fight_average  # noqa: E402
import pob_facts  # noqa: E402
import runlog  # noqa: E402
import share_code  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "vendor" / "pob-poe2.lock"
POB = ROOT / "vendor" / "pob-poe2-full"
LUAJIT_DIR = ROOT / "vendor" / "luajit"
LUAJIT = LUAJIT_DIR / "src" / "luajit"
LUAJIT_REPO = "https://github.com/LuaJIT/LuaJIT"
LUAJIT_COMMIT = "2460b3ff"  # the commit PoB's SimpleGraphic vcpkg port pins
SHIM = ROOT / "vendor" / "pob-shim"
SERVER = ROOT / "tools" / "pob" / "server.lua"

SHIM_LUA = """-- ASCII stand-in for the lua-utf8 C module PoB's GUI build ships.
local M = {}
for k, v in pairs(string) do M[k] = v end
M.charpattern = "[%z\\1-\\127\\194-\\244][\\128-\\191]*"
function M.offset(s, n, i) return n end
return M
"""


def _run(*cmd, cwd=None):
    """A git download is tried three times, and one that stalls for a minute counts as dropped: neither should end a setup."""
    env = {**os.environ, "GIT_HTTP_LOW_SPEED_LIMIT": "1000", "GIT_HTTP_LOW_SPEED_TIME": "60"}
    for left in (2, 1, 0) if cmd[:2] in (("git", "clone"), ("git", "fetch")) else (0,):
        try:
            return subprocess.run(cmd, cwd=cwd, check=True, env=env)
        except subprocess.CalledProcessError:
            if not left:
                raise
            time.sleep(3)


def pinned_commit() -> str:
    return json.loads(LOCK.read_text(encoding="utf-8"))["commit"]


def _get_pob(repo: str, commit: str) -> None:
    if not (POB / ".git").exists():
        _run("git", "init", "-q", str(POB))
        _run("git", "remote", "add", "origin", repo, cwd=POB)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=POB, capture_output=True, text=True).stdout.strip()
    if head != commit:
        _run("git", "fetch", "-q", "--depth", "1", "origin", commit, cwd=POB)   # this one commit: the history is several times as long
        _run("git", "checkout", "-q", commit, cwd=POB)


def _get_luajit() -> None:
    if not LUAJIT.exists():
        if not (LUAJIT_DIR / ".git").exists():
            _run("git", "clone", "-q", LUAJIT_REPO, str(LUAJIT_DIR))
        _run("git", "checkout", "-q", LUAJIT_COMMIT, cwd=LUAJIT_DIR)
        _run("make", "-j4", "-s", cwd=LUAJIT_DIR)


def setup() -> None:
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    commit = lock["commit"]
    with ThreadPoolExecutor(2) as pool:   # the two have nothing to do with each other
        for job in (pool.submit(_get_pob, lock["repo"], commit), pool.submit(_get_luajit)):
            job.result()
    SHIM.mkdir(parents=True, exist_ok=True)
    (SHIM / "lua-utf8.lua").write_text(SHIM_LUA, encoding="utf-8")
    print(f"PoB {commit[:12]} at {POB.relative_to(ROOT)}, LuaJIT {LUAJIT_COMMIT} at {LUAJIT.relative_to(ROOT)}")


def checkout(commit: str) -> Path:
    """Another version of PoB beside the pinned one, in vendor/pob-poe2-at-<commit>/, for comparing versions."""
    git = lambda *a: subprocess.run(["git", *a], cwd=POB, capture_output=True, text=True)  # noqa: E731
    if git("rev-parse", "HEAD").stdout.strip().startswith(commit):
        return POB
    if git("cat-file", "-e", f"{commit}^{{commit}}").returncode:
        if len(commit) < 40:
            raise PobError(f"PoB {commit} isn't here, and GitHub only gives a version by its full 40-letter id: name that one")
        _run("git", "fetch", "-q", "--depth", "1", "origin", commit, cwd=POB)
    folder = POB.parent / f"pob-poe2-at-{commit[:12]}"
    if not (folder / "src" / "HeadlessWrapper.lua").exists():
        _run("git", "worktree", "prune", cwd=POB)
        _run("git", "worktree", "add", "-q", "--detach", str(folder), commit, cwd=POB)
    return folder


class PobError(RuntimeError):
    pass


def level_in(title: str) -> int | None:
    """The character level a loadout's title names: "Tiers 11-15 (lvl 86)" is 86."""
    m = re.search(r"\b(?:lvl|lv|level)\s*(\d+)\b(?!\s*(?:supports?|gems?|skills?)\b)", title, re.I)
    return int(m[1]) if m else None


def _changes(cmd: str, gems, items, add=(), remove=(), attributes=()) -> dict:
    # dkjson reads an empty list and an empty table alike, so leave empty keys out
    parts = {"gems": gems, "items": items, "add": add, "remove": remove, "attributes": attributes}
    return {"cmd": cmd, **{k: list(v) for k, v in parts.items() if v}}


# --- a started PoB, waiting to be copied ------------------------------------------
IDLE = 600          # seconds without a caller after which the waiting PoB ends
STARTS_IN = 60      # seconds it may take to get ready, on a machine busy with other work


class Copied:
    """A copy of the waiting PoB, used like the subprocess it stands in for."""

    def __init__(self, door: socket.socket):
        self.door = door
        self.stdin = door.makefile("w", encoding="utf-8", buffering=1)
        self.stdout = door.makefile("r", encoding="utf-8", errors="replace")
        self.pid = json.loads(self.stdout.readline().removeprefix("@@ ") or "{}").get("pid")
        if not self.pid:
            raise OSError("the waiting PoB gave no copy")
        self.ended = threading.Event()   # set when its answers end: it isn't our child, so nothing else tells

    def poll(self) -> int | None:
        return 0 if self.ended.is_set() else None

    def wait(self, timeout: float | None = None) -> int:
        if not self.ended.wait(timeout):
            raise subprocess.TimeoutExpired("PoB", timeout or 0)
        return 0

    def kill(self) -> None:
        if not self.ended.is_set():
            with contextlib.suppress(ProcessLookupError):
                os.kill(self.pid, signal.SIGKILL)

    def __del__(self):
        for x in (getattr(self, "stdin", None), getattr(self, "stdout", None), self.door):
            with contextlib.suppress(OSError, AttributeError):
                x.close()


def _waiting_place(home: Path, commit: str) -> Path | None:
    """Where the PoB of exactly these files waits. A changed file, also one patched by hand, has a place of its own."""
    if sys.platform != "linux" or os.environ.get("POE2_POB_WAIT") == "0":
        return None
    seen = hashlib.sha256(f"{home}|{commit}|{LUAJIT.stat().st_mtime_ns}".encode())
    seen.update(SERVER.read_bytes())
    for top in (home / "src", home / "runtime" / "lua", SHIM):
        for folder, _, names in os.walk(top):
            for name in names:
                if name.endswith(".lua"):
                    st = os.stat(os.path.join(folder, name))
                    seen.update(f"{folder}/{name}|{st.st_mtime_ns}|{st.st_size}".encode())
    folder = Path(tempfile.gettempdir()) / f"poe2-pob-{os.getuid()}"
    folder.mkdir(mode=0o700, exist_ok=True)
    st = folder.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        return None   # someone else's folder
    return folder / seen.hexdigest()[:24]


def _call(place: Path) -> Copied:
    door = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        door.connect(str(place))
        return Copied(door)
    except (OSError, ValueError):
        door.close()
        raise OSError("no PoB waits here") from None


def _copy(home: Path, commit: str, env: dict) -> Copied | None:
    """A copy of the PoB that waits, which is started first when there is none. None: start PoB the plain way."""
    try:
        import fcntl
    except ImportError:   # Windows
        return None
    try:
        place = _waiting_place(home, commit)
        if place is None:
            return None
        with contextlib.suppress(OSError):
            return _call(place)
        with open(place.with_suffix(".lock"), "w") as one_at_a_time:
            fcntl.flock(one_at_a_time, fcntl.LOCK_EX)
            with contextlib.suppress(OSError):
                return _call(place)
            for old in (place, place.with_suffix(".new")):
                old.unlink(missing_ok=True)
            p = subprocess.Popen([str(LUAJIT), str(SERVER)], cwd=home / "src", env={**env, "POE2_POB_WAITS": str(place), "POE2_POB_IDLE": str(IDLE)},
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            until = time.monotonic() + STARTS_IN
            while time.monotonic() < until and p.poll() is None:
                if place.exists():
                    return _call(place)
                time.sleep(0.02)
            if p.poll() is None:
                p.kill()
                p.wait()
    except OSError:
        pass
    return None


SAME = {"parts", "costs", "gem_text", "view", "describe", "settings", "skill_use", "unread"}     # what these say changes only with the build, so it is asked once
LEAVES = {"eval", "swap", "with_settings", "inert", "ailments", "mark_crit", "counts", "conditions", "energy", "explain", "gem_groups", "item_text", "loadouts",
          "planner", "read_item", "saved_form", "socket_item", "text", "tree", "twin", "weapon_damage"}     # and these leave the build as it was; any other may change it


class Pob:
    """One long-lived headless PoB process. On Linux it is a copy of one that waits ready, so the second start takes no time."""

    def __init__(self, timeout: float = 120, folder: Path | None = None):
        """timeout: seconds to wait for one answer. The slowest real call, a large file's first load, takes about 10.
        folder: another version of PoB (checkout()), only for comparing versions. Without it the pinned one, checked."""
        home = folder or POB
        if not LUAJIT.exists() or not (home / "src" / "HeadlessWrapper.lua").exists():
            raise PobError("PoB headless is not set up: run python tools/pob_headless.py setup")
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=home, capture_output=True, text=True).stdout.strip()
        if folder is None and head != pinned_commit():
            raise PobError(f"vendor/pob-poe2-full is at {head[:12]}, lock pins {pinned_commit()[:12]}: re-run setup")
        self.commit = head
        self.timeout = timeout
        env = dict(os.environ)
        env["LUA_PATH"] = ";".join([f"{SHIM}/?.lua", f"{home}/runtime/lua/?.lua",
                                     f"{home}/runtime/lua/?/init.lua", "./?.lua"])
        import fight_rows
        env["POE2_POB_HELD"] = fight_rows.pays_once()
        self._stderr = tempfile.TemporaryFile()
        self._begin(_copy(home, head, env) or subprocess.Popen(
            [str(LUAJIT), str(SERVER)], cwd=home / "src", env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=self._stderr, text=True, encoding="utf-8", errors="replace", bufsize=1))
        self.file, self.log_of = "", {}       # the file that is open, and what PoB said about it
        self.rule = fight_average.current()
        if self.rule and (self.rule.skills or self.rule.fighters):
            self.watch()

    def eval_all(self, changes: list[dict]) -> list[dict]:
        """eval() for each of these, spread over copies of this PoB when there are many."""
        return self._spread(changes, Pob.eval)

    def swap_all(self, changes: list[dict]) -> list[dict | PobError]:
        """swap() for each of these in the same way; the error in the place of one PoB can't do."""
        def one(pob: Pob, **c) -> dict | PobError:
            try:
                return pob.swap(**c)
            except PobError as e:
                if pob.p.poll() is not None:
                    raise
                return e
        return self._spread(changes, one)

    def _spread(self, changes: list[dict], ask) -> list:
        others: list[Pob] = []
        try:
            with contextlib.suppress(PobError):     # not on this system: one PoB does them all
                for _ in range(min(os.cpu_count() or 1, 4, len(changes) // 25) - 1):
                    others.append(self.twin())
            all_ = [self, *others]
            with ThreadPoolExecutor(len(all_)) as pool:
                parts = list(pool.map(lambda k: [ask(all_[k], **c) for c in changes[k::len(all_)]], range(len(all_))))
            return [parts[i % len(all_)][i // len(all_)] for i in range(len(changes))]
        finally:
            for p in others:
                p.close()

    def twin(self) -> Pob:
        """Another PoB with the same build open as it is here, in milliseconds. Only where this one is itself a copy (Linux)."""
        if not isinstance(self.p, Copied):
            raise PobError("this PoB can't be copied: open the build again")
        with tempfile.TemporaryDirectory(prefix="poe2-twin-") as folder, socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as desk:
            desk.bind(f"{folder}/desk")
            desk.listen(1)
            desk.settimeout(STARTS_IN)
            self._answer({"cmd": "twin", "path": f"{folder}/desk"})
            try:
                door, _ = desk.accept()
                door.setblocking(True)
                copied = Copied(door)
            except (OSError, ValueError):
                raise PobError("the copy of PoB did not call") from None
        other = object.__new__(Pob)
        other.commit, other.timeout, other.file, other.rule = self.commit, self.timeout, self.file, self.rule
        other._begin(copied)
        other.log.loaded(self.file, self.log_of)
        return other

    def _begin(self, p) -> None:
        """Listen to this process from here on."""
        self._stderr = getattr(self, "_stderr", None) or tempfile.TemporaryFile()
        self.p, self.told = p, {}      # told: answers that stay true until the build changes
        self._answers: queue.Queue[str | None] = queue.Queue()
        self._chatter: deque[str] = deque(maxlen=5)  # PoB prints its own errors between the answers
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()
        self.evals = 0
        self.log = runlog.Measured()

    def _read(self) -> None:
        with contextlib.suppress(OSError, ValueError):   # a copy that was killed resets its connection
            for line in self.p.stdout:
                if line.startswith("@@ "):
                    self._answers.put(line[3:])
                elif line.strip():
                    self._chatter.append(line.strip())
        if isinstance(self.p, Copied):
            self.p.ended.set()
        self._answers.put(None)

    def _last_words(self) -> str:
        if self._stderr.closed:
            return ": it was closed before this question"
        self._stderr.seek(0)
        err = self._stderr.read().decode("utf-8", "replace").strip().splitlines()[-5:]
        words = "; ".join(err or self._chatter)
        return f": {words}" if words else " and gave no reason"

    def _ask(self, cmd: dict) -> dict:
        began, asked = time.monotonic(), json.dumps(cmd, sort_keys=True)
        if cmd["cmd"] not in SAME | LEAVES:
            self.told.clear()
        if asked in self.told:
            return marshal.loads(self.told[asked])
        r = self._answer(cmd)
        if cmd["cmd"] in SAME:
            self.told[asked] = marshal.dumps(r)
        if cmd["cmd"] in ("load", "loadout"):
            self.file = cmd.get("path") or self.file
            self.log_of = {**r, "name": cmd.get("name")}
            self.log.loaded(self.file, self.log_of)
        change = {k: v for k, v in cmd.items() if k != "cmd"} if cmd["cmd"] in ("eval", "swap", "apply") else None
        for key in ("m", "base") if self.rule else ():
            if key in r:
                try:
                    r[key] = self.rule.put_on(r[key])
                except fight_average.BadRule as e:
                    if cmd["cmd"] != "load":  # a file opens at any of its loadouts, not always the one the rule is for
                        raise PobError(str(e)) from None
        self.log.asked(time.monotonic() - began, change, (r.get("m") or r.get("base")) if change is not None else None)
        return r

    def _answer(self, cmd: dict) -> dict:
        try:
            self.p.stdin.write(json.dumps(cmd) + "\n")
            self.p.stdin.flush()
            line = self._answers.get(timeout=self.timeout)
        except queue.Empty:
            self.p.kill()  # its answer could still arrive and be taken for the next call's
            self.p.wait()
            raise PobError(f"PoB did not answer '{cmd['cmd']}' within {self.timeout:g} s and was stopped{self._last_words()}") from None
        except (OSError, ValueError):
            line = None
        if line is None:
            self.p.wait()
            raise PobError(f"PoB exited during '{cmd['cmd']}'{self._last_words()}")
        r = json.loads(line)
        if "error" in r:
            raise PobError(r["error"])
        return r

    def load(self, path: str | Path) -> dict:
        """Load a build: a PoB file, a text file with a share code in it, or the share code itself."""
        with share_code.as_file(path) as file:
            try:
                return self._ask({"cmd": "load", "path": str(file.resolve())})
            except PobError as e:
                raise PobError(f"{file.name}: {e}") from None

    def watch(self, skills=(), fighters=()) -> None:
        """From here on every answer has "skills": {name: its own numbers} for these too: hit, crit, hit_dps, dot_dps, ignite_dps, ignite_s,
        radius, mana, speed, cooldown, use_time, duration, limit, areas, cast. Each named skill makes an answer slower.
        fighters: (group, nth, name) of skills that `parts` listed; every answer then has "parts" with their rows, for tools/fights.py."""
        self._ask({"cmd": "watch", "names": sorted({*skills, *(self.rule.skills if self.rule else ())}), "fighters": [list(f) for f in fighters or (self.rule.fighters if self.rule else ())]})

    def eval(self, add=(), remove=(), picks=(), weapon_set: int | None = None) -> dict:
        """picks: new attribute passives with what they give, [{"id": N, "to": "Strength"}]; one in `add` gives nothing yet.
        weapon_set: with this set (1 or 2) in hand, its passives and weapons, instead of the one the main skill is used with."""
        self.evals += 1
        return self._ask({"cmd": "eval", "add": list(add), "remove": list(remove), **({"picks": list(picks)} if picks else {}), **({"weapon_set": weapon_set} if weapon_set else {})})["m"]

    def loadout(self, name: str, level: int | None = None) -> dict:
        """Switch the loaded file to one of its loadouts, without a reload.

        The level is the one given, else the one in the title, else the level PoB is at now.
        The answer's "level_from" says which ("argument", "title" or "kept"), and "kept" is also printed.
        """
        source = "argument" if level is not None else "title"
        if level is None:
            level = level_in(name)
        cmd = {"cmd": "loadout", "name": name}
        if level is not None:
            cmd["level"] = level
        r = self._ask(cmd)
        if other := self._played(name, r["context"]["main_skill"]):
            with contextlib.suppress(PobError):   # PoB can't look at every skill by itself
                r |= self.show(other)
        r["level_from"] = source if level is not None else "kept"
        if level is None:
            print(f"note: loadout '{name}' names no level, so PoB stays at level {r['context']['level']}", file=sys.stderr)
        return r

    def _played(self, loadout: str, main: str) -> str | None:
        """The skill to look at instead of the file's main one. A file has one main skill for all its loadouts, so another loadout's costs would be
        those of a skill it may never press. Where the saved plan (fights.py plan) says what is pressed and the damage is what is ticked for Full DPS, it is the
        first skill of its cycle."""
        import fight_rows
        import mana_fight
        cycle = fight_rows.plan_of(self.file, loadout).get("cycle")
        steps = mana_fight.presses(cycle) if cycle else []
        if not steps or main in steps:
            return None
        have = self.view()
        return next((s for s in steps if any(g["enabled"] and any(x["enabled"] and x["name"] == s for x in g["gems"]) for g in have["groups"])), None) if have["sources"] else None

    def saved_form(self) -> dict:
        """What PoB would save for the loadout it is on: {"stats": PlayerStat values, "inputs": its config settings}."""
        r = self._ask({"cmd": "saved_form"})
        return {"stats": r["stats"] or {}, "inputs": r["inputs"] or {}}

    def item_text(self, **item) -> dict:
        """{"raw": an item's text, "unread": lines PoB can't use}. unique= or base= (with mods), and runes, quality, roll 0 to 1."""
        if item.get("unique"):   # PoB writes names without accents: Mjolner
            item["unique"] = pob_facts.spelt(item["unique"])
        r = self._ask({"cmd": "item_text", **{k: v for k, v in item.items() if v not in (None, [], ())}})
        return {"raw": r["raw"], "unread": list(r["unread"] or [])}

    def radius_mods(self) -> dict[str, str]:
        """{modifier id: its text} of every modifier a Time-Lost jewel can have, each with the kind of passive it works on, which our own table lacks."""
        return dict(self._ask({"cmd": "radius_mods"})["mods"])

    def socket_item(self, raw: str, runes: list[str]) -> dict:
        """{"raw": the item's text with these runes in its sockets ("None" for an empty one), "lines": what they give}. Uniques too."""
        r = self._ask({"cmd": "socket_item", "raw": raw, "runes": list(runes)})
        return {"raw": r["raw"].strip(), "lines": list(r["lines"] or [])}

    def text(self) -> str:
        """The loaded build as PoB would save it, with every number worked out."""
        return self._ask({"cmd": "text"})["text"]

    def describe(self) -> dict:
        """Socket groups (1-based index, gems) and item slots (raw text)."""
        return self._ask({"cmd": "describe"})

    def loadouts(self) -> list[str]:
        """Names of the loaded file's loadouts, as PoB's own dropdown lists them ([] if it has none)."""
        return self._ask({"cmd": "loadouts"})["names"] or []

    def planner(self, name: str) -> dict:
        """A loadout in the in-game planner's format: {"plan": passives, skills, inventory_slots, "inside": gems that sit in another gem,
        "granted": ids of skills that no gem gives, "given": [{"id", "by": the passive or slot that gives the skill, "node": the passive's id}]}. Switch to the loadout first: PoB works out granted skills for the active one."""
        r = self._ask({"cmd": "planner", "name": name})
        return {"plan": r["plan"], "inside": r["inside"] or [], "granted": r["granted"] or [], "given": r["given"] or []}

    def gem_groups(self, name: str) -> list[dict]:
        """A loadout's socket groups without their supports: [{"label", "gems": [{"id", "name", "holds": a meta gem that others go in,
        "tier", "levels": the character level each gem level needs}]}]."""
        return self._ask({"cmd": "gem_groups", "name": name})["groups"] or []

    def read_item(self, raw: str) -> dict:
        """An item as PoB understands it: {"raw": its text, "skills": what it grants, as [{"id": PoB's exact id, "name", "level",
        "only": there is no gem of that name to socket}], "lines": [{"kind": enchant, rune, implicit or explicit, "text", "read": PoB counts it}], "rarity", "name"}."""
        r = self._ask({"cmd": "read_item", "raw": raw})
        return {"raw": r["raw"], "skills": r["skills"] or [], "lines": r["lines"] or [], "rarity": r["rarity"], "name": r["name"]}

    def weapon_damage(self, raw: str) -> list[str]:
        """The damage lines the game shows on this weapon, with its local modifiers and quality in them; [] for an item that is none."""
        r = self._ask({"cmd": "weapon_damage", "raw": raw})
        rows = [f"{kind} Damage: {x[0]:.0f}-{x[1]:.0f}" for kind, x in sorted((r["damage"] or {}).items())]
        return rows and [*rows, f"Attacks per Second: {r['attacks']:.2f}"]

    def view(self) -> dict:
        """The loaded loadout as PoB shows it: item tooltip lines, socket groups, allocated passives, damage sources."""
        return self._ask({"cmd": "view"})

    def skill_use(self) -> dict:
        """What view() leaves out: {"groups": per socket group {"set1", "set2": ticked for that weapon set}, "skills": [{"name", "group" (from 1),
        "main", "part": the damage part PoB counts, "parts": all that deal damage, "no_break": its hits can't break Armour}]}."""
        r = self._ask({"cmd": "skill_use"})
        return {"groups": r["groups"] or [], "skills": [{**s, "parts": s["parts"] or []} for s in r["skills"] or []]}

    def gem_text(self) -> dict:
        """What the gems say at their level: {"groups": every enabled socket group as {"index", "gems": [{"name", "level" with the
        extra ones, "support", "description", "lines"}]}, "maximum": how many Power, Frenzy and Endurance Charges the build can hold}."""
        r = self._ask({"cmd": "gem_text"})
        return {"groups": r["groups"] or [], "maximum": r["maximum"]}

    def tree(self) -> dict:
        """Main-tree node positions and connections of the loaded build's tree version."""
        return self._ask({"cmd": "tree"})

    def inert(self, others: list[Pob] = ()) -> dict:
        """Allocated passives whose removal changes nothing PoB works out: {"tested": how many, "nodes": [...]}.

        Every skill of the build is tried, not only the main one. "needs" names the conditions the passive waits
        for, "unread" its lines PoB can't read. Takes a second or more for a full tree. others: PoBs with the same build open, which then share the work.
        """
        if not others:
            r = self._ask({"cmd": "inert"})
            return {"tested": r["tested"], "nodes": r["nodes"] or []}
        here = self._share(others, {"cmd": "inert"})
        nodes = {n["id"]: n for r in here for n in r["nodes"] or []}
        if nodes:                             # left on the skill at hand: now on every skill
            left = [{n["id"] for n in r["nodes"] or []} for r in self._share(others, {"cmd": "inert", "ids": sorted(nodes)})]
            nodes = {i: n for i, n in nodes.items() if all(i in ids for ids in left)}
        return {"tested": here[0]["tested"], "nodes": [nodes[i] for i in sorted(nodes)]}

    def _share(self, others: list[Pob], cmd: dict) -> list[dict]:
        """The same question to this PoB and others, each for its share."""
        pobs = [self, *others]
        with ThreadPoolExecutor(len(pobs)) as pool:
            return list(pool.map(lambda k: pobs[k]._ask({**cmd, "part": k, "of": len(pobs)}), range(len(pobs))))

    def costs(self, others: list[Pob] = ()) -> list[dict]:
        """Every enabled skill with what it costs a second while it is the one used: name, mana_ps, life_ps, mana, triggered,
        cooldown and use_time in seconds (0 where it has none),
        damage (by type, of its hit), spell, attack and curse, speed, duration, limit (how many of its areas
        can be down at once, 0 when PoB knows no limit) and areas (laid by one cast),
        projectiles (how many it fires) and crossbow (PoB counts only one of those projectiles), group (its socket group, from 1)
        and detail (others: PoBs with the same build open, to share the work; what one use does, only what the skill has: hit (the AVERAGE of plain and
        critical hits, crits already in it), hit_no_crit (a plain hit), crit, crit_multi, dot, radius, duration, reload, spirit, minion...)."""
        rows = [row for r in (self._share(others, {"cmd": "costs"}) if others else [self._ask({"cmd": "costs"})]) for row in r["skills"] or []]
        return [{k: v for k, v in row.items() if k != "nth"} for row in sorted(rows, key=lambda row: row["nth"])]

    def parts(self, names=(), every: bool = False) -> list[dict]:
        """Every skill taken apart, for tools/fights.py: plain and crit_hit (damage of one hit on this enemy, not averaged), crit (%), lo and hi
        (a roll, 1 is the average), hits_ps as PoB counts them, cooldown, stored, triggers_ps, projectiles, and per ailment {plain, crit: damage a
        second of one application, on_hit, on_crit, seconds, most: how many count, 0 without limit}. every=True: also the stat sets that
        aren't picked (an explosion, an infused hit), which PoB shows only when they are. part names the set, picked says which counts now.
        rolls: {fire, cold, lightning: (least, most) of a hit before the enemy's resistances}, for the picked ones."""
        r = self._ask({"cmd": "parts", "every": every, **({"names": sorted(set(names))} if names else {})})
        return [{"ailments": {}, "skill_part": None, **row} for row in r["parts"] or []]

    def ailments(self, names=(), inputs: dict | None = None, threshold: float = 1.0) -> dict:
        """What these skills' ailments do on the enemy that inputs (config settings) describe, and how the character takes them:
        {"skills": [chance per hit, damage and seconds of each ailment, freeze buildup a hit, energy and triggers a second...], "you":
        {threshold, avoid, lasts and effect per ailment, dot: share of damage over time taken}}. threshold: 1.79 = 79% higher than normal.
        tools/ailments.py reads it. The build is left as it was."""
        r = self._ask({"cmd": "ailments", "names": sorted(set(names)), "threshold": threshold, **({"inputs": inputs} if inputs else {})})
        return {"skills": r["skills"] or [], "you": r["you"]}

    def mark_crit(self) -> dict:
        """What Sniper's Mark's bonus on every critical hit is worth here: dps, without (no hit gets it), full (every one does),
        typed (lines that take it off) and fix (the size such a line needs). {} for a loadout without the mark."""
        r = self._ask({"cmd": "mark_crit"})
        return {"dps": r["dps"], "without": r["without"], "full": r["full"], "typed": r["typed"] or [], "fix": r.get("fix")} if "dps" in r else {}

    def settings(self, every: bool = False) -> list[dict]:
        """Config settings that differ from PoB's defaults: var, label, type, value, default. every=True gives all of
        them (value None where the build sets nothing), with the choices of each list."""
        found = self._ask({"cmd": "settings", **({"all": True} if every else {})})["settings"] or []
        return [{"value": None, **o} for o in found]

    def unread(self) -> list[dict]:
        """Lines of worn items, allocated passives and custom modifiers that PoB can't read, or only in part, so its
        numbers leave them out: kind, where, line. Skill gems aren't covered."""
        return self._ask({"cmd": "unread"})["lines"] or []

    def energy(self) -> dict:
        """What triggers spells with the Energy of the spells you cast yourself (Spellslinger, also one a wand gives), which PoB shows at the
        cooldown. {"invocations": [{"id", "name", "group", "per_second" (Energy for a second of base cast time), "most", "cost" (of one
        trigger), "half" (share of it spent on average), "spells": [{"id", "name", "cost"}]}], "casts": [{"id", "name", "base_cast", "share"}]}."""
        got = self._ask({"cmd": "energy"})
        return {k: got[k] or [] for k in ("invocations", "casts")}

    def counts(self) -> dict:
        """What lines count that PoB leaves to you: "rage" now, "rage_max", "rage_ps" regenerated, and "minions": [{"skill", "count" out at once, "undead"}]."""
        r = self._ask({"cmd": "counts"})
        return {**{k: r[k] for k in ("rage", "rage_max", "rage_ps")}, "minions": r["minions"] or []}

    def show(self, skill: str) -> dict:
        """Look at this skill until the next load or loadout, as PoB's skill box does: costs are then its own. {"base", "context"}."""
        return self._ask({"cmd": "show", "name": skill})

    def explain(self, name: str = "") -> dict:
        """What PoB's Calcs tab says about one number of the main skill or of the character: {"names": every number it can
        explain, "found": [{"name", "shown", "parts": text lines and tables, "totals": PoB's own total per modifier}] ("*" finds all)}."""
        r = self._ask({"cmd": "explain", "name": name})
        return {"names": r["names"] or [], "found": r["found"] or []}

    def conditions(self) -> dict:
        """Yes-or-no settings that are off (options: var, label) and the passives PoB counts nothing or less for because
        of that (waiting: passive id -> the settings' vars)."""
        r = self._ask({"cmd": "conditions"})
        return {"options": r["options"] or [], "waiting": {w["id"]: w["needs"] for w in r["waiting"] or []}}

    def with_settings(self, inputs: dict | None = None, defaults=(), without=()) -> dict:
        """Metrics with these config settings changed, those in defaults back at PoB's own, and the custom modifier
        lines in without left out. customMods in inputs is text added beside the build's own custom lines. The build is left as it was."""
        self.evals += 1
        return self._ask({"cmd": "with_settings", **({"inputs": inputs} if inputs else {}),
                          **({"defaults": list(defaults)} if defaults else {}),
                          **({"without": list(without)} if without else {})})["m"]

    def with_setting_and(self, inputs: dict, adds: list[list[int]], remove=()) -> list[dict]:
        """Metrics with these settings changed and each of these sets of passives taken, those in remove given back."""
        self.evals += len(adds)
        r = self._ask({"cmd": "with_settings", "inputs": inputs, "adds": [list(a) for a in adds], "remove": list(remove)})
        return list(r["each"])

    def swap(self, gems=(), items=(), add=(), remove=(), attributes=()) -> dict:
        """Metrics with these gem, item and node changes; the build is left as it was.

        A gem put in another's place keeps that gem's level and quality unless the change gives its own.
        attributes: [{"id": an attribute passive on the tree, "to": "Strength"}].
        """
        self.evals += 1
        return self._ask(_changes("swap", gems, items, add, remove, attributes))["m"]

    def apply(self, gems=(), items=(), attributes=()) -> dict:
        """Keep these gem, item and attribute passive changes. Returns the new base metrics."""
        return self._ask(_changes("apply", gems, items, attributes=attributes))["base"]

    def close(self):
        if self.p.poll() is None:
            try:
                self._ask({"cmd": "quit"})
            except PobError:
                pass
            self.p.wait(timeout=10)
        self.log.close()
        self._reader.join(timeout=10)
        for pipe in (self.p.stdin, self.p.stdout, self._stderr):
            with contextlib.suppress(OSError):
                pipe.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "setup":
        setup()
        return 0
    if len(sys.argv) in (3, 5) and sys.argv[1] == "stats" and sys.argv[3:4] in ([], ["--loadout"]):
        try:
            with Pob() as pob:
                info = pob.load(sys.argv[2])
                if sys.argv[4:]:
                    info = pob.loadout(sys.argv[4])
        except PobError as e:
            sys.exit(str(e))
        info.pop("alloc", None)
        print(json.dumps(info, indent=1))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
