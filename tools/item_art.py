"""Pictures of items and gems by name, from poe2db's image host, by the art path in the pinned RePoE files. Kept in vendor/item-art/, which Git ignores."""
from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "vendor" / "item-art"
ART_HOST = "https://cdn.poe2db.tw/image/"


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "")).strip("-")


class Art:
    """Item and gem pictures by name, downloaded once into vendor/item-art/."""

    def __init__(self):
        ART.mkdir(parents=True, exist_ok=True)
        lock = json.loads((ROOT / "vendor" / "repoe-poe2.lock").read_text(encoding="utf-8"))
        src = next(x for x in lock["sources"] if x["name"] == "repoe-poe2")
        raw = src["repo"].replace("https://github.com/", "https://raw.githubusercontent.com/") + "/" + src["commit"]
        index = ART / f"paths-{src['commit'][:12]}.json"
        self.failed: set[str] = set()
        if not index.exists():
            paths: dict[str, str] = {}
            for name in ("base_items", "uniques"):
                data = self._fetch(f"{raw}/data/{name}.json")
                if data is None:
                    self.paths = {}
                    return
                for v in json.loads(data).values():
                    art = (v.get("visual_identity") or {}).get("dds_file")
                    # a name can repeat across retired copies: the released one wins
                    if art and v.get("name") and (v["name"] not in paths or v.get("release_state") == "released"):
                        paths[v["name"]] = art.rsplit(".", 1)[0]
            index.write_text(json.dumps(paths), encoding="utf-8")
        self.paths = json.loads(index.read_text(encoding="utf-8"))

    @staticmethod
    def _fetch(url: str) -> bytes | None:
        r = subprocess.run(["curl", "-sSfL", "--max-time", "60", url], capture_output=True)
        return r.stdout if r.returncode == 0 else None

    def get(self, name: str) -> bytes | None:
        path = self.paths.get(name)
        if not path or name in self.failed:
            self.failed.add(name)
            return None
        f = ART / (slug(path) + ".webp")
        if not f.exists():
            data = self._fetch(ART_HOST + path + ".webp")
            if not data or data[8:12] != b"WEBP":
                self.failed.add(name)
                return None
            f.write_bytes(data)
        return f.read_bytes()


def pictures(names: set[str]) -> dict[str, str]:
    art, out = Art(), {}
    for n in sorted(names):
        data = art.get(n)
        if data:
            out[n] = "data:image/webp;base64," + base64.b64encode(data).decode()
        else:
            print(f"note: no picture of {n}", file=sys.stderr)
    return out


def stack_sizes() -> dict[str, list]:
    """{currency or rune: [how many lie on one square, its text]}, from the pinned RePoE copy of the client's table."""
    art = Art()
    file = ART / "stacks.json"
    if not file.exists():
        lock = json.loads((ROOT / "vendor" / "repoe-poe2.lock").read_text(encoding="utf-8"))
        src = next(x for x in lock["sources"] if x["name"] == "repoe-poe2")
        raw = art._fetch(src["repo"].replace("https://github.com/", "https://raw.githubusercontent.com/") + f"/{src['commit']}/data/base_items.json")
        if raw is None:
            raise SystemExit("the stack sizes couldn't be fetched from GitHub")
        got = {}
        for b in json.loads(raw).values():
            has = b.get("properties") or {}
            if b.get("name") and has.get("stack_size"):
                got[b["name"]] = [int(has["stack_size"]), has.get("description") or ""]
        file.write_text(json.dumps(got), encoding="utf-8")
    return json.loads(file.read_text(encoding="utf-8"))
