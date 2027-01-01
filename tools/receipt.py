"""Receipts: proof that a finished result was measured and checked by the standard tools (decision 0025).

tools/task.py finish writes them, and what delivers a build (tools/build_view.py, tools/shopping_list.py, tools/check.py)
calls problem() before it does. A receipt for a build sits beside it, as <file name>.receipt.json; others go to the private
folder. It holds the file's fingerprint, the toolkit and PoB versions, every loadout's numbers and every finding, so anyone
can run it again: python tools/task.py verify <file>. Writing one by hand is possible and pointless: verify shows it.
Reasons that excuse a finding sit in <file name>.reasons.json, as {"finding id": "reason"}; the part of an id before "@"
covers every loadout. Stdlib only.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import sources

ROOT = Path(__file__).resolve().parent.parent
FORMAT = 1
TOLERANCE = 0.001     # how far a number may move when a receipt is run again


def beside(file: Path) -> Path:
    return file.with_name(file.name + ".receipt.json")


def slug(text: str) -> str:
    """A name as it stands in a finding's id."""
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-") or "unnamed"


def reasons_file(file: Path) -> Path:
    return file.with_name(file.name + ".reasons.json")


def unread_reasons(file: Path) -> list[str]:
    """Files of reasons beside this build that look like its own but have another name, so nothing reads them."""
    right, stem = reasons_file(file).name, file.stem.removesuffix(" - dev").lower()
    alone = len({p.stem.removesuffix(" - dev") for p in file.parent.glob("*.xml")}) == 1
    return sorted(p.name for p in file.parent.glob("*reasons*.json") if p.name != right and not p.with_name(p.name.removesuffix(".reasons.json")).is_file()
                  and (alone or p.name.lower().startswith(stem)))


def reasons(file: Path) -> dict[str, str]:
    path = reasons_file(file)
    if not path.exists():
        return {}
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise SystemExit(f"{path.name} is not valid JSON: {e}") from None
    if not isinstance(got, dict) or not all(isinstance(v, str) and v.strip() for v in got.values()):
        raise SystemExit(f'{path.name} must hold {{"finding id": "reason"}}')
    return got


def fingerprint(file: Path) -> str:
    """The file's content, whatever line endings git gave it."""
    return hashlib.sha256(file.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def pob_pin() -> str:
    return json.loads((ROOT / "vendor" / "pob-poe2.lock").read_text(encoding="utf-8"))["commit"][:12]


def seal(body: dict) -> str:
    """A short id made from the whole content, so an edited receipt no longer matches its own id."""
    text = json.dumps({k: v for k, v in body.items() if k != "id"}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]


def save(path: Path, body: dict) -> dict:
    body["id"] = seal(body)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return body


def read(path: Path) -> dict:
    """A receipt's content. ValueError says what is wrong with it."""
    return parse(path.read_text(encoding="utf-8"))


def parse(text: str) -> dict:
    body = json.loads(text)
    if not isinstance(body, dict) or body.get("format") != FORMAT:
        raise ValueError("it is in another format")
    if body.get("id") != seal(body):
        raise ValueError("it was edited after it was made")
    return body


def problem(file: Path) -> str:
    """Why this build has no valid receipt, or ''. Quick: nothing is measured again."""
    path = beside(file)
    if not path.exists():
        return "it has no receipt"
    try:
        body = read(path)
    except (OSError, ValueError) as e:
        return f"its receipt can't be used: {e}"
    if body.get("fingerprint") != fingerprint(file):
        return "the file changed after its receipt was made"
    if body.get("pob") != pob_pin():
        return f"its receipt was made with another PoB version ({body.get('pob')}, now {pob_pin()})"
    if not body.get("ok"):
        return "its receipt lists failed checks: " + ", ".join(open_failures(body)[:6])
    return ""


def open_failures(body: dict) -> list[str]:
    return [f["id"] for f in body.get("findings", []) if f["level"] == "fail" and not f.get("reason")]


def require(files: list[Path], unchecked: str | None = None) -> None:
    """Stop unless every build has a valid receipt. With a reason in `unchecked`, warn and carry on."""
    bad = [f"{f.name}: {why}" for f in files if (why := problem(f))]
    if not bad:
        return
    if unchecked:
        print("\n".join(f"UNCHECKED: {b}" for b in bad), file=sys.stderr)
        return
    raise SystemExit("Not made, because a build needs a receipt first:\n  " + "\n  ".join(bad)
                     + "\nRun: python tools/task.py finish build \"<file>\"\nOr show it as not checked: --unchecked \"<why>\"")


def differences(old, new, where: str = "") -> list[str]:
    """What changed between two sets of numbers. Tiny movements don't count."""
    if isinstance(old, dict) and isinstance(new, dict):
        return [d for k in sorted(old.keys() | new.keys()) for d in differences(old.get(k), new.get(k), f"{where}.{k}".strip("."))]
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        return [d for i, (a, b) in enumerate(zip(old, new)) for d in differences(a, b, f"{where}[{i}]")]
    numbers = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (old, new))
    if old == new or numbers and abs(old - new) <= TOLERANCE * max(abs(old), abs(new), 1):
        return []
    return [f"{where}: receipt {old}, now {new}"]


def under(body: dict) -> list[str]:
    """The owner's minimums that the build's last loadout misses, and a boss it takes too long for. No reason takes them off the line: it explains a miss, it doesn't undo it."""
    last = body["loadouts"][-1]["loadout"] if body["loadouts"] else None
    out = []
    for f in body["findings"]:
        if f["loadout"] == last and f["id"].split("@")[0] in ("owner-bar", "owner-bar:to-quote"):
            out += f["what"].partition(": ")[2].partition(". Say so")[0].split("; ")
        if f["loadout"] == last and f["id"].split("@")[0] == "boss-time" and f["level"] == "fail":
            out.append("boss kill time")
    return out


def line(body: dict) -> str:
    """The one line to put beside a result."""
    toolkit = body["toolkit"]
    state = "version not checked" if toolkit["behind"] is None or not toolkit["checked"] else \
        "current" if not toolkit["behind"] else f"{toolkit['behind']} library changes behind"
    if toolkit.get("own_changes"):
        state += ", with tools changed here"
    excused = sum(1 for f in body["findings"] if f["level"] == "fail" and f.get("reason"))
    failed = len(open_failures(body))
    parts = [f"{len(body['loadouts'])} loadouts measured"] if body["loadouts"] else ["in-game file checked, no numbers in it"] if body["kind"] == "build" else [f"{len(body['runs'])} commands can be run again"]
    lean = {f["id"].split("@")[0] for f in sources.leans_on(body["findings"])}
    parts.append(f"{failed} checks FAILED" if failed else f"CONDITIONAL on {len(lean)} unproven {'line or setting' if len(lean) == 1 else 'lines or settings'}" if lean else "no failed checks")
    if low := under(body):
        parts.append(f"UNDER THE MINIMUM: {'; '.join(low)}")
    if body["kind"] == "interim":
        parts.append(f"NOT A FINISHED BUILD: {body['unfinished']} other checks still fail" if body["unfinished"] else "NOT A FINISHED BUILD")
    if body.get("unheld"):
        parts.append(f"NOT HELD AGAINST THE OWNER'S {', '.join(body['unheld']).upper()}: this copy has none")
    if body.get("unproven"):
        parts[-1:] = ([parts[-1]] if failed or lean else []) + ["NUMBERS UNCHECKED: the odds or profit aren't craft.py's"]
    parts += ["names no price"] if body.get("no_price") else []
    web = body.get("web")
    parts += [f"{len(web['logged'])} web lookups logged"] if web and web["logged"] else ["no web visits by the agent's own word"] if web and not web["watched"] else []
    parts += [f"{excused} accepted with a reason"] if excused else []
    if read := body.get("read"):
        parts.append(f"last reader {'OBJECTED, kept because ' + '; '.join(k['why'] for k in read['kept']) if read['kept'] else 'passed it'} ({read['id']})")
    elif "last-read" in body["skipped"]:
        parts.append(f"NOT READ as the owner would see it ({body['skipped']['last-read']})")
    parts += [f"skipped: {', '.join(body['skipped'])}"] if body["skipped"] else []
    parts += [f"DEEP DIVE OPENED: {d['topic']} ({d['stuck']})" for d in (body.get("job") or {}).get("deep_dives", [])]
    missing = list(dict.fromkeys(w for x in body["loadouts"] for w in (x.get("played_out") or {}).get("leaves_out", ())))
    parts += [f"PoB's damage LEAVES OUT {'; '.join(missing)}"] if missing else []
    return f"Receipt {body['id']} ({body['subject']}): {', '.join(parts)}; {body['made']}, toolkit {toolkit['commit']} ({state})."
