#!/usr/bin/env python3
"""The shared part of every tool that reads the game off the screen. It knows nothing about bones, crafts or bosses.

Agents want the tools built on it: tools/reveals.py (bone reveals), tools/rolls.py (crafting rolls), tools/boss_kills.py (damage on bosses). To write another, make a class with these,

  name = "what it reads"
  def step(self, look: Look | None) -> float      # called again after that many seconds; None: the game isn't the window in front

and add it to `readers` in tools/browsed.py. `look.grey(place, size)` is a small grey copy of a place, `look.words(place)` the text there,
`look.pointer()` where the mouse is. A place is x, y, width, height on a screen 1920 wide and 1080 high, whatever the real size (16:9).
`Sign` finds a known picture, such as a window's title. The class works out what the words mean and saves with `records.add`; nothing is saved here.

Look with `grey` first and call `words` only when something changed: it costs far more. One thread serves every tool, with one text reader
that closes after a minute without work. A picture is gone as soon as it is read, and none is kept. It copies the screen as a screenshot
does: never the game's memory, files or traffic, and it presses nothing (decision 0011). Windows only; stdlib only.
"""
from __future__ import annotations

import contextlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple, Protocol

import paths

GAME = "Path of Exile 2"
Place = tuple[int, int, int, int]
AWAY = 60.0                           # seconds without work after which the text reader closes, and a pause after a fault


# ---------------------------------------------------------------- pictures
def alike(a: bytes, b: bytes) -> float:
    """How alike two strips are, whatever their brightness: 1 is the same shape."""
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    top = sum((x - ma) * (y - mb) for x, y in zip(a, b, strict=True))
    under = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return top / under if under else 0.0


def grey(bgra: bytes) -> bytes:
    return bytes((3 * r + 6 * g + b) // 10 for b, g, r in zip(bgra[::4], bgra[1::4], bgra[2::4], strict=True))


class Sign(NamedTuple):
    """A picture to look for, such as a window's title: where to look, and the brightness of each point of it, four screen points to one."""
    strip: Place
    shape: bytes

    def find(self, look: Look) -> tuple[float, int]:
        """How sure it is that the picture stands in the strip (1 is the same), and at which height of the screen."""
        wide, high = self.strip[2] // 4, self.strip[3] // 4
        strip, size = look.grey(self.strip, (wide, high)), len(self.shape)
        best = max((alike(strip[y * wide:y * wide + size], self.shape), y) for y in range(high - size // wide + 1))
        return best[0], self.strip[1] + 4 * best[1]


def bmp(bgra: bytes, w: int, h: int) -> bytes:
    """A picture file from rows of blue, green, red, unused, the top row first."""
    return b"BM" + struct.pack("<IHHI", 54 + len(bgra), 0, 0, 54) + struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, len(bgra), 0, 0, 0, 0) + bgra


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
                (self.user, "ClientToScreen", i, (h, h)), (self.user, "GetCursorPos", i, (h,)), (self.user, "GetDC", h, (h,)), (self.user, "ReleaseDC", i, (h, h)),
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

    def pointer(self) -> tuple[int, int]:
        at = self.w.POINT()
        self.user.GetCursorPos(self.c.byref(at))
        return at.x, at.y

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
    """The text reader of Windows, in one hidden PowerShell."""

    def __init__(self) -> None:
        script = paths.private("screen", "reader.ps1")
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
        """Each word as [text, x middle, y middle, height, x left] in the picture's own points."""
        self.run.stdin.write(f"{picture}\n")
        self.run.stdin.flush()
        words = self.answer().get("words") or []
        return words if words and isinstance(words[0], list) else [words] if words else []

    def words_in(self, bgra: bytes, w: int, h: int) -> list[list]:
        """The same for a piece of the screen. Its file is marked short-lived, which Windows keeps in memory where it can, and is deleted at once."""
        try:
            with os.fdopen(os.open(self.at, os.O_CREAT | os.O_TRUNC | os.O_WRONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_SHORT_LIVED", 0)), "wb") as fh:
                fh.write(bmp(bgra, w, h))
            return self.words(self.at)
        finally:
            self.at.unlink(missing_ok=True)

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self.run.stdin.close()
        try:
            self.run.wait(5)
        except subprocess.TimeoutExpired:
            self.run.kill()
        self.faults.close()


# ---------------------------------------------------------------- words
def lines_of(words: list[list]) -> list[str]:
    """Words [text, x middle, y middle, height, x left] as lines of text, top to bottom."""
    out: list[list] = []
    for word in sorted(words, key=lambda w: w[2]):
        if out and abs(word[2] - sum(w[2] for w in out[-1]) / len(out[-1])) < 9:
            out[-1].append(word)
        else:
            out.append([word])
    return [" ".join(str(w[0]) for w in sorted(line, key=lambda w: w[4])) for line in out]


def plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


# ---------------------------------------------------------------- what a tool looks through
class Look:
    """The game as it stands on the screen now."""

    def __init__(self, screen: Screen, game: Place, reader: Callable[[], Reader]) -> None:
        self.screen, self.game, self.reader, self.k = screen, game, reader, game[3] / 1080

    def on_screen(self, place: Place) -> Place:
        x, y, w, h = (round(v * self.k) for v in place)
        return self.game[0] + x, self.game[1] + y, w, h

    def grey(self, place: Place, size: tuple[int, int]) -> bytes:
        """The brightness of a place, shrunk to `size` points: cheap enough for several a second."""
        return grey(self.picture(place, size)[0])

    def picture(self, place: Place, size: tuple[int, int] | None = None) -> tuple[bytes, int, int]:
        """The same in colour (blue, green, red, unused), with its width and height; in the screen's own points without a size."""
        return self.screen.grab(self.on_screen(place), size)

    def words(self, place: Place) -> list[list]:
        """The words there as [text, x middle, y middle, height, x left], counted from the place's corner on a 1080 screen."""
        return [[t, *(v / self.k for v in rest)] for t, *rest in self.reader().words_in(*self.screen.grab(self.on_screen(place)))]

    def pointer(self) -> tuple[int, int]:
        x, y = self.screen.pointer()
        return round((x - self.game[0]) / self.k), round((y - self.game[1]) / self.k)


class Tool(Protocol):
    name: str

    def step(self, look: Look | None) -> float: ...


def watch(tools: list[Tool], stop: threading.Event, say: Callable[[str], None]) -> None:
    """Gives each tool its look whenever it is due, until `stop`. A tool that fails is asked again a minute later; the others go on."""
    screen, reader, used = Screen(), None, 0.0
    due, faults = {id(t): 0.0 for t in tools}, {}

    def reading() -> Reader:
        nonlocal reader, used
        reader, used = reader or Reader(), time.monotonic()
        return reader

    def shut() -> None:
        nonlocal reader
        if reader:
            reader.close()
        reader = None

    try:
        while not stop.wait(max(0.05, min(due.values()) - time.monotonic())):
            game = screen.game()
            look = Look(screen, game, reading) if game else None
            for tool in tools:
                if due[id(tool)] > time.monotonic():
                    continue
                try:
                    wait = tool.step(look)
                except Exception as e:  # noqa: BLE001  the other tools go on, whatever happens in one
                    shut()
                    why, wait = f"{type(e).__name__}: {e}", AWAY
                    if faults.get(tool.name) != why:
                        say(f"{tool.name} not read: {why}")
                    faults[tool.name] = why
                due[id(tool)] = time.monotonic() + wait
            if reader and time.monotonic() - used > AWAY:
                shut()
    finally:
        shut()


@contextlib.contextmanager
def only_one(what: str = "watching"):
    """False when another program of this toolkit does it already."""
    import msvcrt
    file = paths.private("screen", f"{what}.lock")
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


def keep_watching(tools: list[Tool], stop: threading.Event, say: Callable[[str], None]) -> None:
    """For a program that runs in the background: starts again after a fault, and waits while another one watches."""
    said = ""
    while sys.platform == "win32" and not stop.is_set():
        try:
            with only_one() as mine:
                if mine:
                    watch(tools, stop, say)
        except Exception as e:  # noqa: BLE001  the program it runs in goes on
            why = f"screen not read: {type(e).__name__}: {e}"
            if why != said:
                say(why)
            said = why
        stop.wait(AWAY)
