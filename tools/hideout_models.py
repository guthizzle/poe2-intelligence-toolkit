#!/usr/bin/env python3
"""Reads decorations' 3D models from the newest game client: how big they are, and a picture of a hideout layout before it is imported.

Run it through `python tools/hideout.py measure` and `python tools/hideout.py preview`. The client's files come from the game's own patch server
into local/hideout-models/ (Git ignores it; delete it to get the space back, it can reach 2 GB). Measuring needs Node.js with npm. A picture
also needs `pip install numpy pillow` and Playwright's Chromium for Node.

What the files are: a look is an .ao file, which names meshes (.fmt, or .sm with its .smd) and outlines nobody can walk through (walk_tri,
walk_circle). 10 units of a model are 1 unit of a .hideout file, z points down and the front is -y. Only a 16 by 16 copy of each texture can
be had by name, so a picture shows the true shapes and places, but flat colours.

Limits: particles, glow, decals and moving parts are left out. The light is made up. The camera was fitted on one screenshot at 1920 by 1080
(distance 206, 44.6 degrees down, 28.06 degrees tall), where places agreed within about 10 pixels.
"""
from __future__ import annotations

import contextlib
import http.server
import io
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import threading
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decorations  # noqa: E402
import hideout  # noqa: E402
import wombgift_tables  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "local" / "hideout-models"
MESH, MATERIAL = (".fmt", ".sm"), ".mat"
STRIDE = {0x239: 28, 0x23B: 32, 0x238: 24, 0x23A: 28, 0x38: 24, 0x39: 28, 0x23C: 32, 0x3C: 32, 0x23D: 36, 0x23E: 36}   # bytes of one corner, by the mesh's format number
# The decorations' table has no model for these people and chests, and an empty one for the bench. They were found through the client's object files.
OTHERS = {"Forgemaster's Bench": "Metadata/Terrain/Doodads/General/CraftingBenches/CraftingBenchVaalHammerBase.ao", "Stash": "Metadata/Chests/Stashes/TownStash/townStash.ao", "Atziri's Royal Cache Guild Stash": "Metadata/Chests/AtziriRoyalCacheStash/AtziriRoyalCacheStash.ao",
          "Relic Locker": "Metadata/Chests/TrialOfTheSekhemas/KethRelicStash.ao", "Doryani": "Metadata/NPC/Four_Act4/DoryaniTown.ao",
          "Ange": "Metadata/NPC/League/Kalguur/KalguuranRecruiterAnn/KalguuranRecruiterAnn.ao", "Alva": "Metadata/NPC/League/Incursion/TreasureHunter.ao",
          "Varric": "Metadata/NPC/League/Conquerors/Varek.ao", "Oswald": "Metadata/NPC/Four_Act3/TreasureHunters/TreasureHunter_04/TreasureHunter_04.ao",
          "Farrow": "Metadata/NPC/League/Expedition/Farrow/Farrow.ao", "Sebastian Carroway": "Metadata/NPC/Four_Act3/TreasureHunters/TreasureHunter_03/TreasureHunter_03.ao",
          "Hilda": "Metadata/NPC/League/Azmeri/BlueEyesBrian/BlueEyesBrian.ao", "Jado": "Metadata/NPC/Four_Interlude/Part2/DjinnOrder.ao"}


# ---------------------------------------------------------------- the client's files
def files() -> Path:
    return WORK / "files"


def data(path: str) -> bytes | None:
    try:
        return (files() / path.lower()).read_bytes()
    except OSError:
        return None


def words(raw: bytes | None) -> str:
    """The client writes its text as UTF-16, with or without a mark, or as UTF-8."""
    if not raw:
        return ""
    return raw.decode("utf-16-le" if raw[:2] == b"\xff\xfe" or raw[1:2] == b"\0" else "utf-8", "ignore").lstrip("\ufeff")


def names(text: str, *ends: str) -> list[str]:
    """Every quoted path with one of these ends. Some stand behind a row of numbers that says where the part hangs."""
    return [re.sub(r"^.* (?=(?:Art|Metadata)/)", "", m) for m in re.findall(r'"([^"]+)"', text) if m.endswith(ends)]


def fetch(wanted: list[str]) -> None:
    missing = [f for f in dict.fromkeys(wanted) if not (files() / f.lower()).exists()]
    if not missing:
        return
    WORK.mkdir(parents=True, exist_ok=True)
    npm("pathofexile-dat")
    patch = wombgift_tables.fetch(wombgift_tables.NEWEST).strip()
    (WORK / "list.txt").write_text("\n".join(missing), encoding="utf-8")
    done = subprocess.run([shutil.which("node"), str(ROOT / "tools" / "client_files.mjs"), patch, str(files()), "@list.txt"], cwd=WORK, capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode and "missed" not in done.stderr:
        raise SystemExit(f"the client's files did not come: {(done.stderr or done.stdout).strip()[-600:]}")
    if done.returncode:
        print(f"{done.stderr.count('missed ')} of {len(missing)} files aren't in the client; what needs them is left out", file=sys.stderr)


def npm(*packages: str) -> None:
    if not (shutil.which("npm") and shutil.which("node")):
        raise SystemExit("this needs Node.js (node and npm): https://nodejs.org")
    for p in packages:
        if not (WORK / "node_modules" / p).exists():
            done = subprocess.run([shutil.which("npm"), "install", "--ignore-scripts", "--silent", "--prefix", str(WORK), p], capture_output=True, encoding="utf-8", errors="replace")
            if done.returncode:
                raise SystemExit(f"npm could not install {p}: {(done.stderr or done.stdout).strip()[-400:]}")


def meshes(ao: str) -> list[str]:
    """The meshes of a look, through the parts it is put together from."""
    out, todo, been = [], [ao], set()
    while todo:
        path = todo.pop(0)
        if path in been:
            continue
        been.add(path)
        for n in names(words(data(path)), ".ao", *MESH):
            (todo if n.endswith(".ao") else out).append(n)
    return list(dict.fromkeys(out))


def bring(aos: list[str]) -> None:
    """Fetch these looks, the looks they are made of, and their meshes."""
    fetch(aos)
    parts = aos
    for _ in range(3):
        parts = [n for a in parts for n in names(words(data(a)), ".ao")]
        fetch(parts)
    fetch([m for a in aos for m in meshes(a)])


def models(d: dict) -> list[str]:
    return [OTHERS[d["name"]]] if d["name"] in OTHERS else d["models"].split(";") if d["models"] else []


# ---------------------------------------------------------------- sizes
def box(path: str) -> tuple[float, ...] | None:
    """(x0, x1, y0, y1, z0, z1) of a mesh."""
    raw = data(path)
    if raw and path.endswith(".fmt"):
        found = struct.unpack_from("<6f", raw, 7)
    elif m := re.search(r"BoundingBox ([-\d. e]+)", words(raw)):
        x0, y0, z0, x1, y1, z1 = map(float, m[1].split())
        found = x0, x1, y0, y1, z0, z1
    else:
        return None
    return found if all(math.isfinite(v) and abs(v) < 1e5 for v in found) else None


def size(ao: str) -> dict | None:
    text = words(data(ao))
    boxes = [b for b in map(box, meshes(ao)) if b]
    if not text or not boxes:
        return None
    outline = [[float(v) for v in m.split()] for m in re.findall(r'walk_(?:tri|circle) = "([^"]+)"', text)]
    return {"box": [round(pick(b[i] for b in boxes) / 10, 1) for i, pick in enumerate((min, max) * 3)], "outline": [o for o in outline if len(o) in (3, 6)]}


def measure(wanted: list[str]) -> int:
    """Read the sizes of these decorations, or of everything the owner has, and save them."""
    rows = decorations.table()
    have = decorations.owned()
    todo = [decorations.named(rows, w) for w in wanted] or [r for r in rows if r["id"] in have]
    todo = [d for d in todo if models(d)]
    if not todo:
        raise SystemExit("nothing to measure: name a decoration that has a model, or save what the owner has first")
    bring([m for d in todo for m in models(d)])
    found = {d["id"]: [size(m) for m in models(d)] for d in todo}
    print(f"measured {sum(any(v) for v in found.values())} of {len(todo)} decorations, {sum(bool(z) for v in found.values() for z in v)} looks: {decorations.sizes(found).name}")
    return 0


# ---------------------------------------------------------------- the picture
def corners(path: str):
    """(places, texture places, [(material, corner numbers)]) of the finest version of a mesh."""
    import numpy as np
    mats: list[str] = []
    if path.endswith(".sm"):
        text = words(data(path))
        for name, n in re.findall(r'"([^"]+\.mat)"\s+(\d+)', text):
            mats += [name] * int(n)
        path = re.search(r'SkinnedMeshData "([^"]+)"', text)[1]
    raw = data(path)
    k = raw.find(b"DOLm")
    if k < 0:
        raise ValueError("no mesh in it")
    versions = raw[k + 6]
    parts, form = struct.unpack_from("<HI", raw, k + 7)
    triangles, points = struct.unpack_from("<II", raw, k + 13)
    at = k + 13 + 8 * versions
    spans = [struct.unpack_from("<II", raw, at + 8 * i) for i in range(parts)]
    at += 8 * parts
    wide = 4 if points > 65535 else 2
    index = np.frombuffer(raw, f"<u{wide}", triangles * 3, at).astype(np.int64)
    at += triangles * 3 * wide
    step = STRIDE[form]
    table = np.frombuffer(raw, np.uint8, points * step, at).reshape(points, step)
    if path.endswith(".fmt"):
        mats = fmt_materials(raw[at + points * step:], parts)
    return (table[:, :12].copy().view("<f4").reshape(-1, 3).astype(float), table[:, 20:24].copy().view("<f2").reshape(-1, 2).astype(float),
            [(mats[min(i, len(mats) - 1)] if mats else "", index[a:a + n]) for i, (a, n) in enumerate(spans)])


def fmt_materials(tail: bytes, parts: int) -> list[str]:
    """A .fmt ends with places in a block of names; how much stands before them differs, so look for the spot where all are materials."""
    for at in range(0, 64, 4):
        if at + 8 * parts > len(tail):
            break
        said = tail[at + 8 * parts + 4:].decode("utf-16-le", "ignore")
        found = [said[b:].split("\0")[0] for _, b in (struct.unpack_from("<II", tail, at + 8 * i) for i in range(parts))]
        if all(f.endswith(MATERIAL) for f in found):
            return found
    return []


def colour(material: str) -> str:
    """The material's colour texture."""
    found = re.findall(r'"name":\s*"([^"]+)",\s*"parameters":\s*\[\{[^]]*?"path":\s*"([^"]+\.dds)"', words(data(material)))
    best = [p for n, p in found if re.search("albedo|colou?r|diffuse", n, re.I)] or [p for _, p in found if re.search(r"colou?r|_c\.|albedo|diff", p, re.I)]
    return best[0] if best else ""


def draw_ready(looks: dict[str, str], out: Path) -> dict[str, dict]:
    """Write every look ({key: .ao}) as one binary file with small textures beside it, and say what is in them."""
    import numpy as np
    from PIL import Image
    read = {}
    for m in {m for ao in looks.values() for m in meshes(ao)}:
        with contextlib.suppress(ValueError, KeyError, TypeError, AttributeError, struct.error):
            read[m] = corners(m)
    mats = {m for _, _, spans in read.values() for m, _ in spans if m}
    fetch(sorted(mats))
    fetch(sorted({colour(m) + ".header" for m in mats if colour(m)}))
    pictures: dict[str, str] = {}
    for m in mats:
        raw = data(colour(m) + ".header") if colour(m) else None
        if raw and (k := raw.find(b"DDS ")) >= 0:
            with contextlib.suppress(Exception):   # an unknown picture format only costs the colour
                pictures[m] = f"t{len(pictures)}.png"
                Image.open(io.BytesIO(raw[k:])).convert("RGBA").save(out / pictures[m])
    made = {}
    for n, (key, ao) in enumerate(looks.items()):
        rows, groups, at = [], [], 0
        for m in meshes(ao):
            for mat, index in read[m][2] if m in read else ():
                if not len(index) or re.search("shadowonly|decal|glow|fade", mat, re.I):
                    continue
                rows.append(np.hstack([read[m][0][index], read[m][1][index]]))
                leaves = re.search("leaf|leaves|foliage|branch|flower|ivy|fern|hedge|grass|canopy|pohut|tree", mat, re.I) and not re.search("bark|trunk", mat, re.I)
                groups.append([at, len(index), pictures.get(mat), bool(leaves)])
                at += len(index)
        if rows:
            (out / f"m{n}.bin").write_bytes(np.concatenate(rows).astype("<f4").tobytes())
            made[key] = {"file": f"m{n}.bin", "corners": at, "groups": groups}
    return made


def preview(layout: hideout.Layout, picture: Path, look_at=(0, 30), distance: float = 640, width: int = 1920, height: int = 1080) -> int:
    try:
        import numpy  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        raise SystemExit("a picture needs two packages: pip install numpy pillow") from None
    if picture.suffix.lower() not in (".jpg", ".jpeg", ".png"):
        raise SystemExit("the picture is a .jpg or a .png")
    rows = {r["id"]: r for r in decorations.table()}
    looks, things = {}, []
    for p, v in zip(layout.pieces, layout.view()):
        d = rows.get(p["decoration_id"])
        found = models(d) if d else []
        if p["variation"] >= len(found):
            print(f"left out {p['name']}: its model isn't known", file=sys.stderr)
            continue
        key = f"{d['id']}|{p['variation']}"
        looks[key] = found[p["variation"]]
        things.append({"look": key, "right": v["right"], "up": v["up"], "turn": math.radians(v["facing"]), "name": p["name"], "label": d["category"] in ("NPCs", "Utility") and p["name"] != "Waypoint",
                       "fire": bool(re.search("brazier|fire pot|torch|bonfire", p["name"], re.I))})
        if p["name"] in hideout.PORTALS:
            portals = [hideout.placed([o], v)[0] for o in hideout.PORTALS[p["name"]]]
            things[-1]["portals"] = portals
    bring(list(looks.values()))
    npm("three")
    out = WORK / "scene"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    made = draw_ready(looks, out)
    for t in things:
        z = size(looks[t["look"]])
        t["high"] = -z["box"][4] if z else 18
    (out / "scene.json").write_text(json.dumps({"models": made, "things": things, "look_at": list(look_at), "distance": distance}), encoding="utf-8")
    shutil.copy(ROOT / "tools" / "hideout_scene.html", out / "index.html")
    shutil.copytree(WORK / "node_modules" / "three" / "build", out / "three")
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(quiet, directory=str(out)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    shot = """const {chromium} = require("playwright"); (async () => { const [u, o, w, h] = process.argv.slice(1);
const b = await chromium.launch({args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]});
const p = await b.newPage({viewport: {width: +w, height: +h}}); p.on("pageerror", e => { console.error(e.message); process.exit(1); });
await p.goto(u); await p.waitForFunction(() => document.title === "done", null, {timeout: 170000});
await p.screenshot({path: o, ...(o.endsWith("png") ? {} : {type: "jpeg", quality: 90})}); await b.close(); })()"""
    try:
        done = subprocess.run([shutil.which("node"), "-e", shot, f"http://127.0.0.1:{server.server_address[1]}/", str(picture.resolve()), str(width), str(height)],
                              capture_output=True, encoding="utf-8", errors="replace", timeout=200)
    finally:
        server.shutdown()
    if done.returncode or not picture.exists():
        raise SystemExit(f"the picture was not made. It needs Playwright with its Chromium (npm install -g playwright): {done.stderr.strip()[-400:]}")
    print(f"drew {len(things)} of {len(layout.pieces)} pieces: {picture}")
    return 0
