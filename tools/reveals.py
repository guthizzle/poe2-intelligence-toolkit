#!/usr/bin/env python3
"""Records what the Well of Souls offers each time the owner reveals a bone's line, and works out the odds from that.

  python tools/reveals.py show [--days 30]    the recorded reveals
  python tools/reveals.py odds                how often an option is a bone-only line, and how often each of those came, beside what is assumed
  python tools/reveals.py read <picture>      Windows: what is read from one screenshot of the whole game (to check the reader)
  python tools/reveals.py watch               Windows: watch now, in this window (tools/browsed.py does it by itself while Firefox is open)

Nothing to press. Once a second, and only while the game is the window in front, it looks at the strip of the screen where "The Well of
Souls" stands above its window. When that is there it reads the three options (and the item, if its tooltip is open) with the text reader
built into Windows. It looks at the picture on the screen and at nothing else: never the game's memory, files or traffic, and it presses
nothing (decision 0011). Saved in reveals/<month>.tsv in the private folder and in the table `bone_reveal` of tools/records.py, with a small
picture of each reading beside it on that computer. One row is one set of options: a reroll (Omen of Abyssal Echoes) is another row, the
same set seen again is none. Rolls are read as text and matched to modifiers only when asked, so a better match needs no new reading.
Needs the game at 16:9 in a window or borderless. Stdlib only.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import json
import math
import re
import struct
import subprocess
import sys
import threading
import time
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

import paths

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / "data/item-mods/mods.jsonl"
GAME = "Path of Exile 2"
COLUMNS = ("id", "at", "option_1", "option_2", "option_3", "item", "reads", "sure", "game_version")

# Places on a screen 1080 high and 1920 wide, measured on frames of the window in patches 0.3 and 1.0: x, y, width, height. The window stood
# about 100 points higher in 1.0, so the title is looked for in a tall strip, and everything else is counted from where it was found.
STRIP = (500, 140, 192, 280)
SHRUNK = (48, 70)                     # the strip, four points to one
SIGN_ROWS = 9
LOOK = (370, -60, 1130, 620)          # the window and, right of it, the item's tooltip; the second number is counted from the title
OPTIONS = (370, 291, 520, 243)        # three options of equal height; counted from the title
TIP = (900, -60)                      # the tooltip starts right of here
ALIKE = 0.8                           # the same title compares at 0.99, everything else seen so far under 0.53
# The brightness of the title at that size, two hexadecimal digits a point. A shape to compare with, not a picture.
SIGN = bytes.fromhex(
    "0c120b0f22443631295f7a4b3f605e591b2d513b0a2d483b1f4c552544355040474138221958442146572f194f4e2c3a192b3a2c494b5882566d72584f75463e39273e54361a3b59"
    "5654615d624c4a143a252b34413f3e5955535568625c535e1a422f2e3b39644e6568805b705e7e7b7759636a4b8360636066615f6164656451657c7e7e7a6d7b697174786678545a"
    "0f0c23374739676650a25970b3cca0adafb4c6babac3b0abc5c3b6c9d2cec7c0d0d0c9cbc1bfb7adbac7cdb6b5a4b4b623362c35252b4451a6a6bacedce3ac7dc3a3d4b497c8e281"
    "92c29fa1b3b9b3d9e0bcb0bba3b2d192c2aba5c6a8a196c6111e2a1d1a2c4076b3b6d9cbdbe2d488db80a89f7dc8ef95a680bc83b5ac94dee896e3968eb4d6926ee5db82978f92d7"
    "2628131b0e2c576499aac6ced3c0d075e692b69b96cce496cc7ce193a69a89b6e4b0b2b09ad5bfb09ca4a9c48c989ca8253137160e21574d4e87aacac3c4a9ddd3cbbe9fd9d4d0d2"
    "c6d1c4c4c7d3d4dcdfd7d8d5ccc8d1d8dad6d8c9cbd0cfb610101c13302632503180836e5895c29d986e96bfa0c38da19fb2a3c0c9cfd0d7c4c3d1cdcccbcfccc1d2c9cbc9c2b1b5")
IDLE, BUSY = 1.0, 0.35                # seconds between looks: without the window, and with it


# ---------------------------------------------------------------- the picture on the screen (Windows)
def alike(a: bytes, b: bytes) -> float:
    """How alike two strips are, whatever their brightness: 1 is the same shape."""
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    top = sum((x - ma) * (y - mb) for x, y in zip(a, b, strict=True))
    under = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return top / under if under else 0.0


def grey(bgra: bytes) -> bytes:
    return bytes((3 * r + 6 * g + b) // 10 for b, g, r in zip(bgra[::4], bgra[1::4], bgra[2::4], strict=True))


def title(strip: bytes) -> tuple[float, int]:
    """How sure it is that the title stands in the strip, and at which height of a 1080 screen."""
    wide = SHRUNK[0]
    best = max((alike(strip[y * wide:(y + SIGN_ROWS) * wide], SIGN), y) for y in range(SHRUNK[1] - SIGN_ROWS + 1))
    return best[0], STRIP[1] + 4 * best[1]


def bmp(bgra: bytes, w: int, h: int) -> bytes:
    """A picture file from rows of blue, green, red, unused, the top row first."""
    return b"BM" + struct.pack("<IHHI", 54 + len(bgra), 0, 0, 54) + struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, len(bgra), 0, 0, 0, 0) + bgra


def png(bgra: bytes, w: int, h: int) -> bytes:
    """The same as a small grey PNG, to look at later."""
    g = grey(bgra)
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))  # noqa: E731
    rows = b"".join(b"\0" + g[y * w:(y + 1) * w] for y in range(h))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows, 9)) + part(b"IEND", b"")


class Screen:
    """The game's window as the screen shows it, asked of Windows the way a screenshot is."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes as w
        self.c, self.w = ctypes, w
        self.user, self.gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        h, i = ctypes.c_void_p, ctypes.c_int
        for lib, name, back, takes in (
                (self.user, "GetForegroundWindow", h, ()), (self.user, "GetWindowTextW", i, (h, w.LPWSTR, i)), (self.user, "GetClientRect", i, (h, h)),
                (self.user, "ClientToScreen", i, (h, h)), (self.user, "GetDC", h, (h,)), (self.user, "ReleaseDC", i, (h, h)),
                (self.gdi, "CreateCompatibleDC", h, (h,)), (self.gdi, "CreateCompatibleBitmap", h, (h, i, i)), (self.gdi, "SelectObject", h, (h, h)),
                (self.gdi, "SetStretchBltMode", i, (h, i)), (self.gdi, "StretchBlt", i, (h, i, i, i, i, h, i, i, i, i, w.DWORD)),
                (self.gdi, "GetDIBits", i, (h, h, w.UINT, w.UINT, h, h, w.UINT)), (self.gdi, "DeleteObject", i, (h,)), (self.gdi, "DeleteDC", i, (h,))):
            f = getattr(lib, name)
            f.restype, f.argtypes = back, takes
        with contextlib.suppress(AttributeError):   # real pixels, also when Windows enlarges everything
            self.user.SetThreadDpiAwarenessContext.argtypes = (h,)
            self.user.SetThreadDpiAwarenessContext.restype = h
            self.user.SetThreadDpiAwarenessContext(h(-4))

    def game(self) -> tuple[int, int, int, int] | None:
        """Where the game's picture is, when it is the window in front."""
        front = self.user.GetForegroundWindow()
        name = self.c.create_unicode_buffer(64)
        if not front or not self.user.GetWindowTextW(front, name, 64) or name.value != GAME:
            return None
        size, corner = self.w.RECT(), self.w.POINT()
        if not self.user.GetClientRect(front, self.c.byref(size)) or not self.user.ClientToScreen(front, self.c.byref(corner)) or size.bottom < 600:
            return None
        return corner.x, corner.y, size.right, size.bottom

    def grab(self, place: tuple[int, int, int, int], out: tuple[int, int] | None = None) -> tuple[bytes, int, int]:
        """A piece of the screen as blue, green, red, unused; shrunk to `out` when given."""
        x, y, w, h = place
        ow, oh = out or (w, h)
        screen = self.user.GetDC(None)
        mem = self.gdi.CreateCompatibleDC(screen)
        bit = self.gdi.CreateCompatibleBitmap(screen, ow, oh)
        old = self.gdi.SelectObject(mem, bit)
        try:
            self.gdi.SetStretchBltMode(mem, 4)      # averages the points it leaves out
            if not self.gdi.StretchBlt(mem, 0, 0, ow, oh, screen, x, y, w, h, 0x00CC0020):
                raise OSError("Windows gave no picture")
            self.gdi.SelectObject(mem, old)
            head = self.c.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, ow, -oh, 1, 32, 0, 0, 0, 0, 0, 0) + bytes(12))
            data = self.c.create_string_buffer(ow * oh * 4)
            if self.gdi.GetDIBits(mem, bit, 0, oh, data, head, 0) != oh:
                raise OSError("Windows gave no picture")
            return data.raw, ow, oh
        finally:
            self.gdi.SelectObject(mem, old)
            self.gdi.DeleteObject(bit)
            self.gdi.DeleteDC(mem)
            self.user.ReleaseDC(None, screen)


def on_screen(place: tuple[int, int, int, int], game: tuple[int, int, int, int], top: int = 0) -> tuple[int, int, int, int]:
    """A place of a 1920 by 1080 screen on this one; `top` is where the title stands, for places counted from it."""
    gx, gy, _, gh = game
    x, y, w, h = (round(v * gh / 1080) for v in (place[0], place[1] + top, *place[2:]))
    return gx + x, gy + y, w, h


READER = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$wait = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Get-Now($job, $type) { $t = $wait.MakeGenericMethod($type).Invoke($null, @($job)); [void]$t.Wait(-1); $t.Result }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage((New-Object Windows.Globalization.Language 'en-US'))
if (-not $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if (-not $engine) { [Console]::Out.WriteLine('{"error":"Windows has no text reader for English"}'); exit 1 }
[Console]::Out.WriteLine('{"ready":1}')
while ($path = [Console]::In.ReadLine()) {
  try {
    $file = Get-Now ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
    $stream = Get-Now ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Get-Now ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $t = New-Object Windows.Graphics.Imaging.BitmapTransform
    $zoom = [Math]::Min(2, [Windows.Media.Ocr.OcrEngine]::MaxImageDimension / [Math]::Max($decoder.PixelWidth, $decoder.PixelHeight))
    $t.ScaledWidth = [uint32]($decoder.PixelWidth * $zoom); $t.ScaledHeight = [uint32]($decoder.PixelHeight * $zoom)
    $t.InterpolationMode = [Windows.Graphics.Imaging.BitmapInterpolationMode]::Fant
    $map = Get-Now ($decoder.GetSoftwareBitmapAsync([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8, [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied, $t, [Windows.Graphics.Imaging.ExifOrientationMode]::IgnoreExifOrientation, [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage)) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $stream.Dispose()
    $seen = Get-Now ($engine.RecognizeAsync($map)) ([Windows.Media.Ocr.OcrResult])
    $lines = @(foreach ($l in $seen.Lines) { foreach ($w in $l.Words) { $r = $w.BoundingRect
      ,@($w.Text, [Math]::Round(($r.X + $r.Width / 2) / $zoom, 1), [Math]::Round(($r.Y + $r.Height / 2) / $zoom, 1), [Math]::Round($r.Height / $zoom, 1), [Math]::Round($r.X / $zoom, 1)) } })
    [Console]::Out.WriteLine((ConvertTo-Json -Compress -Depth 4 @{ words = $lines }))
  } catch { [Console]::Out.WriteLine((ConvertTo-Json -Compress @{ error = "$($_.Exception.Message)" })) }
}
"""


class Reader:
    """The text reader of Windows, in one hidden PowerShell that stays open while the window is."""

    def __init__(self) -> None:
        script = paths.private("reveals", "reader.ps1")
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text(READER, encoding="utf-8-sig", newline="\r\n")
        self.at = script.with_name("now.bmp")
        self.faults = (script.parent / "reader.log").open("w+", encoding="utf-8", errors="replace")
        self.run = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=self.faults, text=True, encoding="utf-8", creationflags=0x08000000)
        self.answer()

    def answer(self) -> dict:
        line = self.run.stdout.readline()
        if not line:
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.run.wait(5)
            self.faults.seek(0)
        got = json.loads(line) if line else {"error": f"the text reader stopped: {' '.join(self.faults.read().split())[:300]}"}
        if "error" in got:
            raise OSError(got["error"])
        return got

    def words(self, picture: Path) -> list[list]:
        self.run.stdin.write(f"{picture}\n")
        self.run.stdin.flush()
        words = self.answer().get("words") or []
        return words if words and isinstance(words[0], list) else [words] if words else []

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self.run.stdin.close()
        try:
            self.run.wait(5)
        except subprocess.TimeoutExpired:
            self.run.kill()
        self.faults.close()


# ---------------------------------------------------------------- from words to options
def lines_of(words: list[list]) -> list[str]:
    """Words [text, x middle, y middle, height, x left] as lines of text, top to bottom."""
    out: list[list] = []
    for word in sorted(words, key=lambda w: w[2]):
        if out and abs(word[2] - sum(w[2] for w in out[-1]) / len(out[-1])) < 9:
            out[-1].append(word)
        else:
            out.append([word])
    return [" ".join(str(w[0]) for w in sorted(line, key=lambda w: w[4])) for line in out]


def options_of(words: list[list]) -> tuple[list[str], str]:
    """The three options (empty where nothing stands) and the item's tooltip. Places are counted from the corner of LOOK on a 1080 screen."""
    ox, oy, ow, oh = OPTIONS[0] - LOOK[0], OPTIONS[1] - LOOK[1], OPTIONS[2], OPTIONS[3]
    rows: list[list] = [[], [], []]
    for w in words:
        if ox <= w[1] < ox + ow and oy <= w[2] < oy + oh:
            rows[min(2, int((w[2] - oy) * 3 / oh))].append(w)
    tip = " / ".join(lines_of([w for w in words if w[4] >= TIP[0] - LOOK[0]]))
    return [" / ".join(lines_of(r)) for r in rows], tip if "requires" in plain(tip) else ""   # anything else there is no tooltip


def plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def same(a: list[str], b: list[str], least: float = 0.9) -> bool:
    """The same options, read twice. The numbers count too: they are what tells two rolls of one line apart."""
    digits = lambda t: re.sub(r"\D", "", "".join(t))  # noqa: E731
    return SequenceMatcher(None, plain("".join(a)), plain("".join(b))).ratio() >= least and SequenceMatcher(None, digits(a), digits(b)).ratio() >= 0.8


def full(options: list[str]) -> bool:
    return all(len(plain(o)) >= 8 for o in options)


# ---------------------------------------------------------------- what is saved
def folder() -> Path:
    return paths.private("reveals")


def saved(where: Path | None = None) -> list[dict]:
    out = []
    for path in sorted((where or folder()).glob("20*.tsv")):
        with path.open(encoding="utf-8", newline="") as fh:
            out += csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
    return out


class Book:
    """The rows. A set of options already among the last forty is the same window opened again: the game keeps its offer."""

    def __init__(self) -> None:
        self.last = [[r["option_1"], r["option_2"], r["option_3"]] for r in saved()[-40:]]

    def add(self, options: list[str], item: str, reads: int, picture: bytes | None = None, now: datetime | None = None, version: str = "") -> bool:
        if any(same(options, old) for old in self.last):
            return False
        now = now or datetime.now(timezone.utc)
        row = [f"{now:%Y%m%dT%H%M%S%f}"[:18], f"{now:%Y-%m-%dT%H:%M:%SZ}", *options, item, str(reads), "yes" if reads > 1 else "no", version]
        path = folder() / f"{now:%Y-%m}.tsv"
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not path.exists()
        with path.open("a", encoding="utf-8", newline="") as fh:
            fh.write("".join("\t".join(re.sub(r"\s+", " ", v) for v in r) + "\n" for r in ([list(COLUMNS)] if new else []) + [row]))
        if picture:
            (path.parent / "pictures").mkdir(exist_ok=True)
            (path.parent / "pictures" / f"{row[0]}.png").write_bytes(picture)
        self.last = [*self.last[-39:], options]
        return True


class Visit:
    """One look into the Well: what was read so far. A set counts once it was read twice alike, or once when the window closed on it."""

    def __init__(self, book: Book, version: str = "") -> None:
        self.book, self.version = book, version
        self.now: list[str] | None = None
        self.reads, self.item, self.picture, self.done = 0, "", None, False

    def take(self, options: list[str], item: str, picture: bytes | None = None) -> None:
        if len(item) > len(self.item):
            self.item = item
        if not full(options):
            return
        if self.now and same(options, self.now):
            self.reads += 1
            if self.reads == 2 or (self.item and not self.done):
                self.save()
            return
        self.end()
        self.now, self.reads, self.picture, self.done = options, 1, picture, False

    def save(self) -> None:
        if self.now and not self.done:
            self.book.add(self.now, self.item, self.reads, self.picture, version=self.version)
            self.done = True

    def end(self) -> None:
        self.save()
        self.now = None


# ---------------------------------------------------------------- watching
@contextlib.contextmanager
def only_one():
    """False when another program of this toolkit is watching already."""
    import msvcrt
    file = folder() / "watching.lock"
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a+b") as fh:
        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)


def version() -> str:
    """The game's version, from the newest map the map timer saved."""
    import map_times
    return next((r["game_version"] for r in reversed(map_times.saved()) if r.get("game_version")), "")


def watch(stop: threading.Event, say=lambda text: None) -> None:
    screen, book, reader, visit, gone, before = Screen(), Book(), None, None, 0.0, b""
    try:
        while not stop.wait(BUSY if visit else IDLE):
            game = screen.game()
            sure, top = title(grey(screen.grab(on_screen(STRIP, game), SHRUNK)[0])) if game else (0.0, 0)
            there = sure >= ALIKE
            if not there:
                if visit:
                    visit.end()
                    visit, gone, before = None, time.monotonic(), b""
                if reader and time.monotonic() - gone > 60:
                    reader.close()
                    reader = None
                continue
            reader = reader or Reader()
            visit = visit or Visit(book, version())
            options_at = on_screen(OPTIONS, game, top)
            look = grey(screen.grab(options_at, (40, 20))[0])
            if before and visit.done and visit.item and alike(look, before) > 0.98:
                continue    # read already, and nothing changed
            before = look
            data, w, h = screen.grab(on_screen(LOOK, game, top))
            reader.at.write_bytes(bmp(data, w, h))
            k = game[3] / 1080
            words = [[t, *(v / k for v in rest)] for t, *rest in reader.words(reader.at)]
            options, item = options_of(words)
            had = visit.done
            visit.take(options, item, png(*screen.grab(options_at)) if full(options) and not (visit.now and same(options, visit.now)) else None)
            if visit.done and not had:
                say(" | ".join(options))
    finally:
        if reader:
            reader.close()


def keep_watching(stop: threading.Event, say=lambda text: None) -> None:
    """For a program that runs in the background: starts again after a fault, and waits while another one watches."""
    if sys.platform != "win32":
        return
    said = ""
    while not stop.is_set():
        try:
            with only_one() as mine:
                if mine:
                    watch(stop)
        except Exception as e:  # noqa: BLE001  the listings go on, whatever happens here
            now = f"reveals not read: {type(e).__name__}: {e}"
            if now != said:
                say(now)
            said = now
        stop.wait(60)


# ---------------------------------------------------------------- which modifier it is
def pattern(text: str) -> str:
    """A modifier's words without its numbers, as a reader would see them."""
    text = re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", text)
    return re.sub(r"[^a-z]", "", text.lower())


def catalogue() -> dict[str, dict]:
    """Every line a bone can bring: its words -> {"only": item kinds where just a bone brings it, "plain": kinds where orbs do, "sides", "lords", "text"}."""
    import db
    out: dict[str, dict] = {}
    for m in db.rows(MODS):
        only = m["domain"] == "desecrated"
        if m["generation_type"] not in ("prefix", "suffix") or not m["pools"] or not (only or m["domain"] in ("item", "misc")):
            continue
        x = out.setdefault(pattern(m["text"]), {"only": set(), "plain": set(), "sides": set(), "lords": set(), "text": m["text"]})
        x["only" if only else "plain"] |= set(m["pools"])
        x["sides"].add(m["generation_type"])
        if only:
            x["lords"] |= {t[:-4] for t in m["mod_tags"] if t in ("ulaman_mod", "amanamu_mod", "kurgal_mod")}
    return out


def match(option: str, lines: dict[str, dict], least: float = 0.82) -> dict | None:
    """The line an option is, forgiving what a reader gets wrong. None when nothing is near enough or two are about equally near."""
    mine = pattern(option)
    if mine in lines:
        return lines[mine]
    near = sorted(((SequenceMatcher(None, mine, k).ratio(), k) for k in lines if abs(len(k) - len(mine)) <= 0.4 * max(len(mine), 1)), reverse=True)[:2]
    if not near:
        return None
    lead = near[0][0] - (near[1][0] if len(near) > 1 else 0)
    # Half a line that is another whole line can't be told from it, so anything less sure than this stays unread.
    return lines[near[0][1]] if near[0][0] >= least and lead >= 0.02 else None


def judged(rows: list[dict]) -> list[dict]:
    """Each set with what its options are: "kinds" (only, plain or unread), their lines, the lord they share, the side, and the item kinds it can be."""
    lines, out = catalogue(), []
    for r in rows:
        got = [match(r[f"option_{n}"], lines) for n in (1, 2, 3)]
        found = [g for g in got if g]
        pools = set.intersection(*(g["only"] | g["plain"] for g in found)) if found else set()
        # Some words are a bone's line on one kind of item and an orb's on another: the kinds all three options fit decide.
        kinds = ["unread" if not g or not pools or (pools & g["only"] and pools & g["plain"]) else "only" if pools & g["only"] else "plain" for g in got]
        sides = set.intersection(*(g["sides"] for g in found)) if found else set()
        lords = set.intersection(*(g["lords"] for g in got)) if all(got) and kinds == ["only"] * 3 else set()
        out.append({**r, "kinds": kinds, "lines": got, "lord": min(lords) if len(lords) == 1 else "", "pools": pools, "side": min(sides) if len(sides) == 1 else ""})
    return out


def between(hits: int, of: int, z: float = 1.96) -> tuple[float, float]:
    """The range a chance most likely lies in (Wilson, 95%)."""
    if not of:
        return 0.0, 1.0
    p, d = hits / of, 1 + z * z / of
    mid, wide = (p + z * z / 2 / of) / d, z * math.sqrt(p * (1 - p) / of + z * z / 4 / of / of) / d
    return max(0.0, mid - wide), min(1.0, mid + wide)


# One option of three is always a bone-only line. Of the other two in 32 real sets, bow suffixes and dagger lines, 6 of 64 were one as well [R-0725].
COUNTED = (6, 64)


def shares(rows: list[dict] | None = None) -> list[float]:
    """How often an option beyond the first is a bone-only line too, from the counted sets and the owner's own: the least likely, the count, the most likely."""
    free = [r for r in judged(saved() if rows is None else rows) if "unread" not in r["kinds"] and not r["lord"] and "only" in r["kinds"]]
    hits, of = COUNTED[0] + sum(r["kinds"].count("only") - 1 for r in free), COUNTED[1] + 2 * len(free)
    low, high = between(hits, of)
    return [round(low, 3), round(hits / of, 3), round(high, 3)]


def odds(rows: list[dict]) -> dict:
    """What the sets say. Sets with a lord omen (all three of one lord) and sets on slots without bone-only lines say nothing about the share."""
    sets = [r for r in judged(rows) if "unread" not in r["kinds"]]
    free = [r for r in sets if not r["lord"] and "only" in r["kinds"]]
    more = sum(r["kinds"].count("only") - 1 for r in free)
    came: dict[str, Counter] = defaultdict(Counter)
    for r in sets:
        for g, k in zip(r["lines"], r["kinds"], strict=True):
            if k == "only":
                came[f"{min(r['pools']) if r['pools'] else '?'} {r['side']}".strip()][g["text"]] += 1
    low, high = between(more, 2 * len(free))
    return {"sets": len(rows), "read": len(sets), "lord": sum(bool(r["lord"]) for r in sets), "none": sum("only" not in r["kinds"] for r in sets), "free": len(free),
            "extra": more / (2 * len(free)) if free else None, "low": low, "high": high, "first": sum(r["kinds"][0] == "only" for r in free), "lines": came}


# ---------------------------------------------------------------- commands
def cmd_show(a) -> None:
    since = datetime.now(timezone.utc) - timedelta(days=a.days)
    rows = [r for r in saved() if r["at"] >= f"{since:%Y-%m-%dT%H:%M:%SZ}"]
    print(f"{len(rows)} reveals recorded in {a.days} days.")
    for r in judged(rows)[-a.last:]:
        print(f"\n{r['at']}  {r['item'].split(' / ')[0] or 'item not read'}{'  (lord omen)' if r['lord'] else ''}{'' if r['sure'] == 'yes' else '  (read once)'}")
        for n, k in enumerate(r["kinds"], 1):
            print(f"  {'bone only' if k == 'only' else 'ordinary ' if k == 'plain' else 'UNREAD   '}  {r[f'option_{n}']}")


def cmd_odds(a) -> None:
    o = odds(saved())
    print(f"{o['sets']} sets of three options recorded, {o['read']} read in full ({o['lord']} with a lord omen, {o['none']} without any bone-only line).")
    if o["free"]:
        print(f"Bone-only lines beyond the first: {o['extra']:.0%} of the other options, most likely {o['low']:.0%} to {o['high']:.0%} ({o['free']} sets).")
        print(f"The first option was a bone-only one in {o['first']} of {o['free']}.")
    low, at, high = shares()
    print(f"What the simulator uses: one option of three is always a bone-only line, each other one in {at:.0%} of cases ({low:.0%} to {high:.0%}): these sets and {COUNTED[1] // 2} "
          "from videos together. `python tools/craft_sim.py build` brings it up to date.")
    for pool, lines in sorted(o["lines"].items()):
        print(f"\n{pool}: {sum(lines.values())} bone-only lines")
        for text, n in lines.most_common():
            low, high = between(n, sum(lines.values()))
            print(f"  {n:>3}  {low:4.0%} to {high:4.0%}  {text}")


def cmd_read(a) -> None:
    """A screenshot, or a piece of one with its left top corner at --corner: what the watcher would have made of it."""
    if sys.platform != "win32":
        sys.exit("The text reader is part of Windows.")
    reader = Reader()
    try:
        for picture in a.picture:
            k, (cx, cy) = a.height / 1080, a.corner
            words = [[t, x / k + cx, y / k + cy, h / k, left / k + cx] for t, x, y, h, left in reader.words(Path(picture).resolve())]
            top = next((w[2] - 21 for w in words if plain(str(w[0])) == "souls" and 450 < w[1] < 750 and w[2] < 450), None)
            options, item = options_of([[t, x - LOOK[0], y - top - LOOK[1], h, left - LOOK[0]] for t, x, y, h, left in words]) if top else (["", "", ""], "")
            print(json.dumps({"picture": Path(picture).name, "title_at": top, "options": options, "item": item}, ensure_ascii=False))
    finally:
        reader.close()


def cmd_watch(a) -> None:
    if sys.platform != "win32":
        sys.exit("This watches a game on Windows.")
    with only_one() as mine:
        if not mine:
            sys.exit("Another program of this toolkit is watching already.")
        print("Watching. Ctrl+C stops it.")
        with contextlib.suppress(KeyboardInterrupt):
            watch(threading.Event(), print)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("--days", type=int, default=30)
    s.add_argument("--last", type=int, default=20)
    s = sub.add_parser("read")
    s.add_argument("picture", nargs="+")
    s.add_argument("--height", type=int, default=1080, help="height of the whole screen")
    s.add_argument("--corner", type=int, nargs=2, default=[0, 0], metavar=("X", "Y"), help="where the picture's left top corner stands on a 1080 screen")
    sub.add_parser("odds")
    sub.add_parser("watch")
    a = p.parse_args()
    {"show": cmd_show, "odds": cmd_odds, "read": cmd_read, "watch": cmd_watch}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
