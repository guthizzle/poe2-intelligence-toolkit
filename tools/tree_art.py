#!/usr/bin/env python3
"""Pack the game's own passive tree art and data for the tree on the owner's builds page.

    pip install pillow zstandard
    python tools/tree_art.py

Path of Building keeps the client's tree sprites, about 100 MB of them. This fetches those of the pinned commit into
vendor/pob-poe2-art/ (Git ignores it) and writes to app/tree/ in the private folder, from where projects/app/gather.py takes them:

  <tree>.json            every passive: place, links, name, text, and where its picture is; the colours of the lines
  <tree>-main.webp       icons and frames of the main tree in one picture, with the glow drawn from each frame's own outline
  <tree>-glow.webp       the paintings behind notables and masteries
  <tree>-<name>.webp     one for each class and ascendancy: the portrait, and an ascendancy's own icons and frames

Run it again when vendor/pob-poe2.lock moves, then publish the app. The art is the game maker's: it never goes into Git.
"""
from __future__ import annotations

import io
import json
import math
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "vendor" / "pob-poe2-art"
SMALL, NOTABLE, KEYSTONE, SOCKET, START, ASC_START, PAINTING, REWARD = range(8)
PORTRAIT, RING, PATTERN = 1024, 1024, 320  # pixels a side; the client's are 1500, 4000 and 780
GAP = 4  # pixels between pictures, filled with their own edge, so that small sizes don't mix neighbours
FRAMES = ("unalloc", "path", "alloc")


def fetch() -> Path:
    lock = json.loads((ROOT / "vendor" / "pob-poe2.lock").read_text(encoding="utf-8"))
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=SOURCE, check=True)
    if not (SOURCE / ".git").exists():
        SOURCE.mkdir(parents=True, exist_ok=True)
        git("init", "-q")
        git("remote", "add", "origin", lock["repo"])
    git("sparse-checkout", "set", "--no-cone", "/src/TreeData/*_*/")
    git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", lock["commit"])
    git("sparse-checkout", "set", "--no-cone", f"/src/TreeData/{newest(lock['commit'])}/")
    git("checkout", "-q", lock["commit"])
    return SOURCE / "src" / "TreeData" / newest(lock["commit"])


@lru_cache
def newest(commit: str) -> str:
    names = subprocess.run(["git", "ls-tree", "--name-only", f"{commit}:src/TreeData"], cwd=SOURCE, check=True, text=True, capture_output=True).stdout.split()
    return max((n for n in names if re.fullmatch(r"\d+_\d+", n)), key=lambda n: tuple(map(int, n.split("_"))))


class Sprites:
    """The client's pictures by name, out of the texture arrays Path of Building keeps."""

    def __init__(self, folder: Path, tree: dict):
        self.folder, self.assets, self.at = folder, tree["assets"], {}
        for file, names in tree["ddsCoords"].items():
            if "disabled" not in file:
                for name, where in names.items():
                    self.at.setdefault(name, (file, where))

    @lru_cache(maxsize=4)
    def raw(self, file: str) -> bytes:
        import zstandard
        return zstandard.ZstdDecompressor().stream_reader((self.folder / file).open("rb")).read()

    @lru_cache(maxsize=None)
    def get(self, name: str):
        from PIL import Image
        if name in self.assets:
            return Image.open(self.folder / self.assets[name][0]).convert("RGBA")
        file, where = self.at[name]
        raw, box = self.raw(file), None
        if isinstance(where, list):
            *box, where = where
        high, wide = struct.unpack("<II", raw[12:20])
        mips, = struct.unpack("<I", raw[28:32])
        kind, = struct.unpack("<I", raw[128:132])
        block = {71: 8, 98: 16}[kind]  # BC1, BC7
        sizes = [((max(1, wide >> m) + 3) // 4) * ((max(1, high >> m) + 3) // 4) * block for m in range(mips)]
        start = 148 + (where - 1) * sum(sizes)
        head = bytearray(raw[:148])
        head[28:32] = head[140:144] = struct.pack("<I", 1)
        image = Image.open(io.BytesIO(bytes(head) + raw[start:start + sizes[0]])).convert("RGBA")
        return image.crop(tuple(box)) if box else image


class Sheet:
    """Pictures side by side in one, and where each one is: [left, top, right, bottom]."""

    def __init__(self, width: int):
        self.width, self.images, self.names = width, [], {}

    def add(self, name: str, image) -> int:
        if name not in self.names:
            self.names[name] = len(self.images)
            self.images.append(image)
        return self.names[name]

    def save(self, path: Path, quality: int) -> dict:
        from PIL import Image
        x = y = row = 0
        boxes: list = [None] * len(self.images)
        for k in sorted(range(len(self.images)), key=lambda k: (-self.images[k].height, k)):
            w, h = self.images[k].size
            if x + w + 2 * GAP > self.width:
                x, y, row = 0, y + row, 0
            boxes[k] = [x + GAP, y + GAP, x + GAP + w, y + GAP + h]
            x, row = x + w + 2 * GAP, max(row, h + 2 * GAP)
        sheet = Image.new("RGBA", (self.width, -(-(y + row) // 64) * 64))
        for image, (l, t, r, b) in zip(self.images, boxes):
            w, h = image.size
            for strip, spot in ((image.crop((0, 0, w, 1)).resize((w, GAP)), (l, t - GAP)), (image.crop((0, h - 1, w, h)).resize((w, GAP)), (l, b)),
                                (image.crop((0, 0, 1, h)).resize((GAP, h)), (l - GAP, t)), (image.crop((w - 1, 0, w, h)).resize((GAP, h)), (r, t))):
                sheet.paste(strip, spot)
            sheet.paste(image, (l, t))
        sheet.save(path, "WEBP", quality=quality, alpha_quality=90, method=4)
        return {"file": path.name, "size": list(sheet.size), "at": boxes}


def fit(image, side: int):
    from PIL import Image
    return image if max(image.size) <= side else image.resize((round(image.width * side / max(image.size)), round(image.height * side / max(image.size))), Image.LANCZOS)


def halo(frame):
    """White light in the shape of a frame's outline, a quarter wider than the frame on each side."""
    from PIL import Image, ImageDraw, ImageFilter
    w, h = frame.size
    solid = frame.getchannel("A").point(lambda a: 255 if a > 90 else 0)
    outside = solid.copy()
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):  # what the edge can't reach is inside
        if outside.getpixel(corner) == 0:
            ImageDraw.floodfill(outside, corner, 128)
    solid = outside.point(lambda a: 0 if a == 128 else 255)
    big = Image.new("L", (w * 3 // 2, h * 3 // 2))
    big.paste(solid, (w // 4, h // 4))
    soft = big.filter(ImageFilter.GaussianBlur(w * 0.09)).point(lambda a: min(255, round(a * 1.15)))
    out = Image.new("RGBA", big.size, (255, 255, 255, 0))
    out.putalpha(soft)
    return fit(out, 128)


def kind_of(n: dict) -> int:
    for key, kind in (("classesStart", START), ("isAscendancyStart", ASC_START), ("isOnlyImage", PAINTING), ("isJewelSocket", SOCKET),
                      ("isKeystone", KEYSTONE), ("isQuestReward", REWARD), ("isNotable", NOTABLE)):
        if n.get(key):
            return kind
    return SMALL


def slug(name: str) -> str:
    return re.sub(r"\W+", "-", name.lower()).strip("-")


def text(line: str) -> str:
    """The game's markup out of a line: [Hit|Hits] reads Hits."""
    return re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", line)


def build(folder: Path, out: Path) -> dict:
    from PIL import Image
    tree = json.loads((folder / "tree.json").read_text(encoding="utf-8"))
    sprites, version = Sprites(folder, tree), folder.name
    nodes, groups, k = list(tree["nodes"].values()), tree["groups"], tree["constants"]
    centre, order = {}, []  # each ascendancy's place at the edge; the page draws it in the middle, as the game does
    for c in tree["classes"]:
        for a in c["ascendancies"]:
            if a.get("background"):
                centre[a["id"]] = (a["background"]["x"], a["background"]["y"])
                order.append((c["name"], a))
    main, glow = Sheet(2048), Sheet(2624)
    packs, glows = {a["id"]: Sheet(1536) for _, a in order}, {}
    for asc, sheet in packs.items():
        sheet.add("portrait", fit(sprites.get(f"Classes{asc}"), PORTRAIT))

    def frame(sheet: Sheet, names: dict) -> list[int]:
        at = [sheet.add(names[state], sprites.get(names[state])) for state in FRAMES]
        glows[names["alloc"]] = glows.get(names["alloc"]) or halo(sprites.get(names["alloc"]))
        return [*at, sheet.add("halo " + names["alloc"], glows[names["alloc"]])]

    own = {kind: frame(main, tree["nodeOverlay"][name]) for kind, name in ((SMALL, "Normal"), (NOTABLE, "Notable"), (KEYSTONE, "Keystone"), (SOCKET, "Socket"))}
    for name in tree["ddsCoords"]["jewel-sockets_160_164_BC7.dds.zst"]:
        main.add("jewel " + name, sprites.get(name))
    for name in (n for n in sprites.at if n.endswith("anointpassiveskillscreenframelargeallocated.dds")):
        main.add("anoint", sprites.get(name))
    main.add("middle", sprites.get("AscendancyMiddle"))

    linked = {c["id"] for n in nodes for c in n["connections"]} | {n["skill"] for n in nodes if n["connections"]}
    rows, frames, index, lines = [], [], {}, {}

    def line(s: str) -> int:
        return lines.setdefault(text(s).replace("\\n", " ").replace("\n", " "), len(lines))

    def frame_id(value: list) -> int:
        if value not in frames:
            frames.append(value)
        return frames.index(value)

    def icon(sheet: Sheet, name: str) -> int:
        return sheet.add(name, fit(sprites.get(name), 128)) if name in sprites.at else -1

    for n in sorted(nodes, key=lambda n: n["skill"]):
        kind, asc, group = kind_of(n), n.get("ascendancyName"), groups[n["group"] - 1]
        angle, far = k["orbitAnglesByOrbit"][n["orbit"]][n["orbitIndex"]], k["orbitRadii"][n["orbit"]]
        x, y = group["x"] + math.sin(angle) * far, group["y"] - math.cos(angle) * far
        x, y = (x - centre[asc][0], y - centre[asc][1]) if asc else (x, y)
        sheet = packs[asc] if asc else main
        more: dict = {}
        if n.get("activeEffectImage"):
            more["g"] = glow.add(n["activeEffectImage"], fit(sprites.get(n["activeEffectImage"]), PATTERN))
        if n.get("nodeOverlay") and kind != ASC_START:
            more["f"] = frame_id(frame(sheet, n["nodeOverlay"]))
        if n.get("containJewelSocket"):
            more["socket"] = 1
        if need := n.get("unlockConstraint"):
            more["need"] = need["nodes"]
        if want := n.get("variantRequirement"):
            more["when"] = [want["nodeId"], *([want["effectId"]] if "effectId" in want else [])]
        if n["skill"] not in linked and kind not in (REWARD, PAINTING) and not asc or n.get("sinister"):
            more["hide"] = 1  # only an amulet's anoint or another item puts it on the tree
        if n.get("isAttribute"):
            more["attr"] = 1
        if n.get("isMultipleChoice"):
            more["choice"] = 1
        if n.get("isMultipleChoiceOption"):
            more["option"] = 1
        if n.get("recipe"):
            more["oils"] = n["recipe"]
        if n.get("connectionArt"):
            more["planned"] = 1
        options = n.get("options") or []
        named = [(o.get("name"), o) for o in options] if isinstance(options, list) else list(options.items())
        for who, o in named:
            place = packs.get(who, sheet)
            more.setdefault("o", []).append([who, o.get("effectId", 0), o.get("name") or n["name"], icon(place, o.get("icon") or n["icon"]),
                                             [line(s) for s in o.get("stats") or ([] if isinstance(options, list) else n["stats"])],
                                             *([frame_id(frame(place, o["nodeOverlay"]))] if who in packs and kind != ASC_START else [])])
        if n.get("flavourText"):
            more["said"] = text(n["flavourText"]).replace("\\n", " ")
        index[n["skill"]] = len(rows)
        rows.append([n["skill"], round(x, 1), round(y, 1), kind, asc or "", -1 if kind in (START, ASC_START, PAINTING) else icon(sheet, n["icon"]),
                     n["name"], [line(s) for s in n["stats"]], more])

    links, seen = [], set()
    for n in nodes:
        for c in n["connections"]:
            a, b = index[n["skill"]], index.get(c["id"])
            if b is None or a == b or (min(a, b), max(a, b)) in seen or PAINTING in (rows[a][3], rows[b][3]):
                continue
            seen.add((min(a, b), max(a, b)))
            curve = _curve(rows[a], rows[b], n, next(o for o in [tree["nodes"].get(str(c["id"]))] if o), c["orbit"], k, groups, centre)
            # flag 1: a way for points but no line, as between a class start and its ascendancy
            hidden = rows[a][4] != rows[b][4] or START in (rows[a][3], rows[b][3]) or n.get("isHideConnection") or tree["nodes"][str(c["id"])].get("isHideConnection")
            links.append([a, b, 1 if hidden else 0, *curve])

    strips = {}
    for art in ("Character", "CharacterAscendancy", "CharacterPlanned"):
        for state in ("Normal", "Intermediate", "Active"):
            image = sprites.get(f"{art}LineConnector{state}")
            column = image.resize((1, image.height), Image.BOX)  # it is the same all along, but for a grain
            strips[art + state] = [v for p in range(column.height) for v in column.getpixel((0, p))]

    out.mkdir(parents=True, exist_ok=True)
    for name in ("BGTree", "BGTreeActive"):
        pack = packs.setdefault("ring", Sheet(2 * RING + 4 * GAP))
        pack.add(name, fit(sprites.get(name), RING))
    for c in tree["classes"]:
        packs[f"class {c['name']}"] = Sheet(PORTRAIT + 2 * GAP)
        packs[f"class {c['name']}"].add("portrait", fit(sprites.get(c["background"]["image"]), PORTRAIT))
    with ThreadPoolExecutor() as pool:
        sheets = dict(zip(["main", "glow", *packs], pool.map(lambda x: x[1].save(out / f"{version}-{slug(x[0])}.webp", x[2]), [
            ("main", main, 86), ("glow", glow, 80), *((name, sheet, 82) for name, sheet in packs.items())])))
    data = {"version": version, "sheets": sheets, "frames": {"own": [own[x] for x in (SMALL, NOTABLE, KEYSTONE, SOCKET)], "more": frames},
            "named": {n: i for n, i in main.names.items() if n.startswith("jewel ") or n in ("anoint", "middle")},
            "classes": {c["name"]: [a["id"] for a in c["ascendancies"] if a.get("background")] for c in tree["classes"]},
            "starts": {name: index[n["skill"]] for n in nodes for name in n.get("classesStart", [])},
            "strips": strips, "lines": list(lines), "nodes": rows, "links": links}
    (out / f"{version}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return data


def _curve(a: list, b: list, n: dict, m: dict, orbit: int, k: dict, groups: list, centre: dict) -> list:
    """Nothing for a straight line, else the middle of its circle, its radius, and the angles it runs between."""
    ax, ay, bx, by = a[1], a[2], b[1], b[2]
    if orbit and abs(orbit) < len(k["orbitRadii"]):
        r, dx, dy = k["orbitRadii"][abs(orbit)], bx - ax, by - ay
        far = math.hypot(dx, dy)
        if not 0 < far < 2 * r:
            return []
        out = math.sqrt(r * r - far * far / 4) * (1 if orbit > 0 else -1)
        x, y = ax + dx / 2 + out * dy / far, ay + dy / 2 - out * dx / far
    elif not orbit and n["group"] == m["group"] and n["orbit"] == m["orbit"] and n["orbit"]:
        r, (sx, sy) = k["orbitRadii"][n["orbit"]], centre.get(n.get("ascendancyName"), (0, 0))
        x, y = groups[n["group"] - 1]["x"] - sx, groups[n["group"] - 1]["y"] - sy
    else:
        return []
    start, turn = math.atan2(ay - y, ax - x), math.atan2(by - y, bx - x)
    turn = (turn - start + math.pi) % (2 * math.pi) - math.pi  # the short way round
    return [round(x, 1), round(y, 1), r, round(start, 4), round(turn, 4)]


def main() -> int:
    if len(sys.argv) > 1:
        print(__doc__)
        return 0 if sys.argv[1] in ("-h", "--help") else 2
    try:
        import PIL, zstandard  # noqa: E401, F401
    except ImportError:
        raise SystemExit("this needs: pip install pillow zstandard")
    out = paths.private("app") / "tree"
    data = build(fetch(), out)
    size = sum(f.stat().st_size for f in out.glob(f"{data['version']}*"))
    print(f"{len(data['nodes'])} passives, {len(data['links'])} links, {len(data['sheets'])} pictures, {size / 1e6:.1f} MB in {paths.shown(out)}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
