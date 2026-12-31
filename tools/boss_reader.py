"""Reads the boss life bar off the screen, adds a fight up and saves it as one row. tools/boss_kills.py answers questions about the rows.

Three parts: one picture into life, energy shield and the damage total the game prints above the bar (`life`, `total`); the looks of a fight into
damage a second (`damage`, `sums`); and `Watcher`, which tools/screen_reader.py asks. No picture is kept. Places are those of the mouse and
keyboard interface at 1920x1080, measured on 1.0 fights. The digits are compared with averages of real ones: Windows' own text reader got 66% of
183 such numbers right, this all of them. The shield isn't in the game's number, so time with it up is left out. Stdlib only.
"""
from __future__ import annotations

import difflib
import statistics
from datetime import datetime, timezone
from pathlib import Path

import map_times
import records

BAR = (597, 24, 727, 4)               # inside the bar, above the letters of the boss's name
NUMBER = (1200, 2, 121, 14)           # the damage total ends at the right edge of this, whatever its length
NAME = (640, 20, 640, 30)
FAINT = 60                            # a total fading out after a pause is this little brighter than what is behind it
UNLIKE = 0.45                         # share of the brightness the digits don't explain: more is no number
# Each digit, 14 rows of brightness from 0 to f.
DIGITS = {
    "0": "00000000 00012100 017bcc50 07a219c3 3b4002c8 5b200199 7b100099 7c200099 4c5001a6 2ba105b2 03bba930 00133100 00000000 00000000",
    "1": "000 000 6b8 7c9 199 099 099 099 099 099 088 011 000 000",
    "2": "000000 002200 3aaba2 6913c8 0001b9 0003b6 0007a1 003a40 028500 186001 5bbbb9 122221 000000 000000",
    "3": "000000 012100 5bab81 7715d5 0004c4 002970 006c81 0004c7 0001c9 0002c8 0018b3 369930 464000 000000",
    "4": "0000000 0000110 0002b80 0018d70 0058a70 0283980 0861a70 3932a70 7c89db7 5879cb6 0002b80 0001a70 0000430 0000000",
    "5": "000000 000100 2abcc7 3a4331 391000 3b8620 026bc3 0003c9 0001ba 0002c9 0018c3 159a40 254100 000000",
    "6": "0004530 029ba95 09a2011 3b50000 6c66730 8c75ac4 8b102ba 8b2009a 6c30099 3c702a5 06baa60 0023200 0000000 0000000",
    "7": "000000 001100 7cccc7 2657c5 0005a2 000880 003b30 007910 02a400 069100 1a5000 492000 230000 000000",
    "8": "0025510 0499a93 1a701a6 2b90194 06c9750 019dc40 0586bc4 29303ba 3b2008c 3b40199 06baa82 0023200 0000000 0000000",
    "9": "0000000 0012100 06aab50 4a318c3 89004d6 a9002b8 9b202a8 5ca67c8 03656c7 00004c4 1001a91 577aa20 1576100 0000000",
}
SHAPES = {d: [[int(c, 16) / 15 for c in col] for col in zip(*rows.split(), strict=True)] for d, rows in DIGITS.items()}


def life(bgra: bytes) -> tuple[float, float] | None:
    """Shares of life and energy shield left, from a row of blue, green, red, unused. None when that is no life bar."""
    wide = len(bgra) // 4
    kinds = []
    for b, g, r in zip(bgra[::4], bgra[1::4], bgra[2::4], strict=True):
        if b > 50 and b > r:
            kinds.append("shield")
        elif r > 70 and 0.42 * r < g < 0.75 * r and b > 1.2 * g:
            kinds.append("both")      # shield drawn over life
        elif r > 70 and g > 18 and r > 2 * g:
            kinds.append("life")
        elif r >= g and r >= b and g < 14 and b < 25 or max(r, g, b) < 14:
            kinds.append("gone")      # black, or the dark red that marks what was just lost
        else:
            kinds.append("?")
    if kinds.count("?") > 0.06 * wide:
        return None

    def end(kind: str) -> int:
        run = 0
        for x in range(wide - 1, -1, -1):
            run = run + 1 if kinds[x] in (kind, "both") else 0
            if run == 6:
                return x + 6
        return 0
    shield, red = end("shield"), end("life")
    return red / wide, shield / wide


def total(grey: bytes) -> int | None:
    """The number in a grey picture of NUMBER. None when there is none, or it can't be read for sure."""
    wide, high = NUMBER[2:]
    rows = [grey[y * wide:(y + 1) * wide] for y in range(high)]
    rows = [[max(0, v - max(20, sorted(r)[wide // 2])) for v in r] for r in rows]
    bright = sorted(v for r in rows for v in r[wide // 2:])
    top = bright[int(len(bright) * 0.985)]
    if top < FAINT:
        return None
    cols = [[min(1.0, max(0.0, v / top - 0.12)) for v in col] for col in zip(*rows, strict=True)]
    ink = [sum(v * v for v in c) for c in cols]
    start = wide                      # the number's left end: the first gap wider than the one between thousands
    while start and any(v > 0.6 for v in ink[max(0, start - 8):start]):
        start -= 1
    start = max(0, start - 1)
    cols, ink = cols[start:], ink[start:]
    n = len(cols)
    best, step = [0.0] * (n + 1), [""] * (n + 1)
    for x in range(1, n + 1):         # the cheapest way to explain all columns so far: a column of nothing, or a digit ending here
        best[x] = best[x - 1] + ink[x - 1]
        for d, shape in SHAPES.items():
            w = len(shape)
            if w <= x and best[x - w] + 3 < best[x]:
                miss = best[x - w] + 3 + sum((a - b) ** 2 for col, want in zip(cols[x - w:x], shape, strict=True) for a, b in zip(col, want, strict=True))
                if miss < best[x]:
                    best[x], step[x] = miss, d
    x, text, last = n, "", n
    while x:
        if d := step[x]:
            if last - x > (8 if text else 5):
                break
            text, x = d + text, x - len(SHAPES[d])
            last = x
        else:
            x -= 1
    digits = 3 * len(text)
    return int(text) if text and best[n] - digits < UNLIKE * sum(ink) else None

IDLE, BUSY = 1.0, 0.25                # seconds between looks: no boss bar, and with one
GONE = 1.5                            # the bar away this long ends a fight or a phase
AGAIN = 20                            # the same boss back within this, with no more life than before, is the same fight


# ---------------------------------------------------------------- what a fight's looks add up to
def damage(looks: list[tuple]) -> list[tuple[float, int]]:
    """(seconds, damage dealt since the start) from looks of (seconds, life, shield, number). The game's number starts again after a pause:
    a fall is that when the number was away for 2 seconds or fell to under a fifth. Any other fall was misread, and so was a rise that the
    next number doesn't bear out while the bar stood still."""
    seen = [(t, life, n) for t, life, _, n in looks if n is not None]
    out, base, last, last_at, last_life = [], 0, 0, 0.0, 1.0
    for i, (t, life, n) in enumerate(seen):
        after = seen[i + 1][2] if i + 1 < len(seen) else 0
        if n < last:
            if not (t - last_at >= 2 or n < last / 5) or after < n:
                continue
            base, last = base + last, 0
        if last < n and after < n and (last <= after or n > 2 * last and life > last_life - 0.004):
            continue
        last, last_at, last_life = n, t, life
        out.append((t, base + n, life))
    return [(t, n) for t, n, _ in without_leaps(out)]


def without_leaps(dealt: list[tuple]) -> list[tuple]:
    """Takes out a rise far beyond what the bar lost: a number misread twice alike. What a whole bar is worth comes from the other steps."""
    if not dealt:
        return []
    before, after = [(0, 0, dealt[0][2]), *dealt[:-1]], [*dealt[1:], dealt[-1]]
    worth = sorted(((b[1] - a[1]) / (a[2] - b[2]), a[2] - b[2]) for a, b in zip(before, dealt, strict=True) if a[2] - b[2] >= 0.01 and b[1] > a[1])
    steps = [(b[1] - a[1], a[2] - min(b[2], c[2])) for a, b, c in zip(before, dealt, after, strict=True)]      # the bar may show it a look later
    half, whole = sum(w for _, w in worth) / 2, 0.0
    for value, weight in worth:
        half -= weight
        if half <= 0:
            whole = value
            break
    out, taken = [], 0
    for (t, n, life), (d, lost) in zip(dealt, steps, strict=True):
        if whole and d > (4 * whole * (lost + 0.03) if lost >= 0 else 4 * whole):
            taken += d
        out.append((t, n - taken, life))
    return out


def sums(looks: list[tuple]) -> dict | None:
    """The fight in numbers. None when there is too little to say anything."""
    dealt = damage(looks)
    if len(dealt) < 3 or not dealt[-1][1]:
        return None
    shielded = [t for t, _, shield, _ in looks if shield > 0.02]
    end = looks[-1][0]
    start = dealt[0][0]
    at = lambda when: max((d for t, d in dealt if t <= when), default=0)  # noqa: E731
    covered = lambda a, b: any(a <= t < b for t in shielded)  # noqa: E731
    whole = max(1, round(end - start))
    seconds = [(at(start + s + 1) - at(start + s), covered(start + s, start + s + 1)) for s in range(whole)]
    seconds[0] = (seconds[0][0] + at(start), seconds[0][1])
    bare = [d for d, up in seconds if not up]
    if not bare:
        return None
    wide = min(5, len(bare))
    best = max(sum(bare[i:i + wide]) / wide for i in range(len(bare) - wide + 1))
    hits = [d for d in bare if d >= best / 5]
    # Life: how much damage took away how much of the bar, looks with a shield left out.
    marks = [(at(t), life) for t, life, shield, _ in looks if shield <= 0.02 and t >= start]
    lost = marks[0][1] - marks[-1][1] if marks else 0
    life = None
    if lost >= 0.08:
        mx, my = statistics.fmean(1 - y for _, y in marks), statistics.fmean(x for x, _ in marks)
        under = sum((1 - y - mx) ** 2 for _, y in marks)
        life = round(sum((1 - y - mx) * (x - my) for x, y in marks) / under)
    return {"seconds": whole, "hitting": len(hits), "shielded": sum(up for _, up in seconds), "damage": dealt[-1][1], "dps": round(sum(bare) / len(bare)),
            "dps_hitting": round(sum(hits) / len(hits)) if hits else 0, "dps_best": round(best), "boss_life": life or "", "life_left": round(looks[-1][1], 3),
            "looks": len(looks), "reads": len(dealt)}


# ---------------------------------------------------------------- watching
def where(log: Path | None = None) -> dict:
    """The area the owner is in, its level, and who plays, from the end of the game's log. Empty where the log doesn't say."""
    try:
        with (log or map_times.log_file()).open("rb") as fh:
            if fh.seek(max(0, fh.seek(0, 2) - 3_000_000)):
                fh.readline()               # the rest of a line cut in two
            said = list(map_times.events(fh))
    except (OSError, TypeError):
        return {"area": "", "area_level": "", "character": ""}
    level, code = next(((e.said[0], e.said[1]) for e in reversed(said) if e.kind == "enter"), ("", ""))
    login = max((i for i, e in enumerate(said) if e.kind in ("login", "opened")), default=0)
    others = {e.said[0] for e in said if e.kind == "other"}
    who = next((e.said[0] for e in reversed(said[login:]) if e.kind in ("level", "death") and e.said[0] not in others), "")
    return {"area": code, "area_level": level, "character": who}


def name_of(look) -> str:
    return " ".join(str(w[0]) for w in look.words(NAME))


def same_name(a: str, b: str) -> bool:
    """A stray sign or a letter read wrong is no other boss."""
    return a == b or difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.85


class Watcher:
    """The part tools/screen_reader.py asks: is a boss on screen, and what does its bar say?"""

    name = "boss kills"

    def __init__(self, place=where, save=records.add) -> None:
        self.place, self.save = place, save
        self.looks: list[tuple] = []
        self.boss, self.at, self.about = "", 0.0, {}
        self.kept: tuple | None = None        # the fight before, in case its boss comes back

    def step(self, look, now: float | None = None) -> float:
        now = datetime.now(timezone.utc).timestamp() if now is None else now
        bar = life(look.picture(BAR, (BAR[2], 1))[0]) if look else None
        if bar and (self.looks or bar[0] >= 0.3):
            if self.looks and bar[0] > self.looks[-1][1] + 0.25:      # the next boss, or its next life
                self.end()
            if not self.looks:
                self.begin(look, now, bar[0])
            self.looks.append((now - self.at, *bar, total(look.grey(NUMBER, NUMBER[2:]))))
            if not self.boss and len(self.looks) in (4, 12, 24):      # the name fades in after the bar
                self.boss = name_of(look)
            return BUSY
        if self.looks:
            if now - self.at - self.looks[-1][0] < GONE:
                return BUSY
            self.end()
        if self.kept and now - self.kept[1] - self.kept[0][-1][0] > AGAIN:
            self.write()
        return IDLE

    def begin(self, look, now: float, life: float) -> None:
        boss = name_of(look)
        if self.kept and same_name(self.kept[2], boss) and life <= self.kept[0][-1][1] + 0.03:
            (self.looks, self.at, self.boss, self.about), self.kept = self.kept, None
            return
        self.write()
        self.boss, self.at, self.about = boss, now, self.place()

    def end(self) -> None:
        self.write()
        self.kept, self.looks = (self.looks, self.at, self.boss, self.about), []

    def write(self) -> None:
        """The fight that is over for good."""
        if not self.kept:
            return
        (looks, at, boss, about), self.kept = self.kept, None
        if (got := sums(looks)) and got["damage"] >= 1000:
            when = datetime.fromtimestamp(at, timezone.utc)
            self.save("boss-fights", {"id": f"BF-{when:%Y%m%dT%H%M%S}", "at": f"{when:%Y-%m-%dT%H:%M:%SZ}", "boss": boss, **about, **got,
                                      "game_version": map_times.game_version()})
