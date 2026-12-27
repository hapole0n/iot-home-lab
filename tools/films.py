"""Films and the banner: python tools/films.py draw, then python tools/films.py webp (or: mp4 FOLDER)

Every state of a lamp, every line of a log and every sentence of the checker comes from the package, nothing is typed in
twice. The photos were taken in the laboratory on 30 November 2026.
"""

from __future__ import annotations

import datetime as dt
import subprocess
import sys
import textwrap
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/style")]

import numpy as np  # noqa: E402
import okna as o  # noqa: E402
from okna import Box, Screen  # noqa: E402
from ostre import Ostry, kadr  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402
from scene import SKY, House, _mix  # noqa: E402

from homerules import check, load, sun  # noqa: E402
from homerules.engine import Home, spans  # noqa: E402

ASSETS = ROOT / "docs/assets"
ZONE = ZoneInfo("Europe/Warsaw")
SAND, GREEN_D = (255, 255, 225), (0, 112, 40)
SATURDAY = dt.datetime(2027, 3, 13)


def state_at(home: Home, when: dt.datetime) -> dict[str, bool]:
    t = home.seconds(when)
    return {r: [on for s, on in h if s <= t][-1] for r, h in home.history.items()}


def lcd(s: Screen, x: int, y: int, text: str, color=o.GREEN) -> None:
    b = Box(x, y, s.width(text, "term2") + 16, 34)
    s.sunken(b, o.BLACK)
    s.text(b.x + 8, b.y + 1, text, "term2", color)


def caption(s: Screen, x: int, y: int, text: str) -> None:
    """A big sentence in a yellow note, readable on a telephone too."""
    n = Box(x, y, s.width(text, "h2") + 18, 34)
    s.rect(n, SAND)
    s.d.rectangle([n.x, n.y, n.r - 1, n.b - 1], outline=o.BLACK)
    s.text(n.x + 9, n.y + 4, text, "h2")


# the conflict of 22:00 ------------------------------------------------------------------------------------------------
def rule_rows(s: Screen, b: Box, plan, names: list[str], hot: tuple[str, ...]) -> None:
    for i, name in enumerate(names):
        r = plan.rule(name)
        row = Box(b.x + 4, b.y + 4 + i * 56, b.w - 8, 52)
        lit = name in hot
        s.sunken(row, o.NAVY if lit else o.WHITE)
        ink = o.WHITE if lit else o.BLACK
        box = Box(row.x + 8, row.y + 9, 13, 13)
        s.sunken(box, o.WHITE)
        for k in range(3):
            s.d.line([(box.x + 3, box.y + 5 + k), (box.x + 5, box.y + 7 + k)], fill=o.BLACK)
            s.d.line([(box.x + 5, box.y + 7 + k), (box.x + 9, box.y + 3 + k)], fill=o.BLACK)
        s.text(row.x + 28, row.y + 5, name, "leadb", ink)
        when = str(r.trigger).removeprefix("at ")
        s.text(row.x + 28, row.y + 29, when if "sun" in when else f"every day {when}", "lead", ink)
        act = r.actions[0]
        text = str(act)
        on = act.value == "on"
        w = s.width(text, "uib") + 14
        tag = Box(row.r - w - 6, row.y + 28, w, 18)
        s.raised(tag, (255, 226, 120) if on else (176, 184, 200))
        s.text(tag.x + 7, tag.y + 2, text, "uib")


def log_rows(s: Screen, b: Box, home: Home, when: dt.datetime, relay: str, n: int) -> None:
    s.rect(b, o.WHITE)
    t, rows = home.seconds(when), []
    for e in home.log:
        if (
            e.t <= t
            and e.kind in ("switch", "same")
            and e.target == relay
            and home.local(e.t).date() >= SATURDAY.date()
        ):
            who = " > ".join(e.cause)
            rows.append(
                (
                    f"{home.local(e.t):%H:%M:%S}",
                    who,
                    e.value + ("" if e.kind == "switch" else " already"),
                    e.kind == "switch",
                )
            )
    for i, (clock, who, value, real) in enumerate(rows[-n:]):
        y = b.y + 4 + i * 17
        s.text(b.x + 5, y, clock, "mono", o.NAVY)
        s.text(b.x + 66, y, who, "ui")
        s.text(b.r - 58, y, value, "uib" if real else "ui", (GREEN_D if value == "on" else o.RED) if real else o.SHADOW)


def conflict():
    house = House()
    bad, good = load(ROOT / "examples/evening.rules"), load(ROOT / "examples/evening-fixed.rules")
    end = SATURDAY + dt.timedelta(days=2)
    start = SATURDAY - dt.timedelta(days=1)
    first, other, fixed = (
        Home(bad, start).run(end),
        Home(bad, start, backwards=True).run(end),
        Home(good, start).run(end),
    )
    found = check(bad, dt.date(2027, 1, 1))
    bad_names = ["Porch at dusk", "Porch saver", "Dog walk", "Bedtime"]
    good_names = ["Porch at dusk", "Dog walk is over", "Bedtime", "Garden light"]
    out: list[str] = [""]

    def frame(
        home,
        when,
        plan,
        names,
        tick,
        text="",
        hot=(),
        people=None,
        door=False,
        zoom=False,
        title="porch.avi",
        typed=None,
        extra="",
    ):
        s = Screen(840, 470)
        c = s.window(8, 8, 296, 300, "evening.rules" if plan is bad else "evening-fixed.rules", "notepad")
        rule_rows(s, c, plan, names, hot)
        note = "Four rules for one lamp, each is fine." if plan is bad else "One rule decides about 22:00."
        s.text(c.x + 8, c.b - 40, note, "leadb")
        s.text(c.x + 8, c.b - 21, extra, "lead", o.RED if plan is bad else GREEN_D)
        c = s.window(
            310,
            8,
            522,
            300,
            title,
            "house",
            status=[f"{when:%A %d %B %Y}", "virtual home, everything here is simulated"],
        )
        state = state_at(home, when)
        im = house.draw(when.replace(tzinfo=ZONE), state, tick, people, door)
        if zoom:
            im = im.crop((150, 88, 406, 213)).resize((512, 250), Image.NEAREST)
        b = Box(c.x + (c.w - 512) // 2, c.y + 1, 512, 250)
        s.photo(b, im)
        lcd(s, b.x + 6, b.y + 6, f"{when:%H:%M:%S}")
        if text:
            caption(s, b.x + 136, b.y + 6, text)
        c = s.window(8, 314, 540, 148, "homerules", "term")
        s.rect(c, o.BLACK)
        lines = out if typed is None else [f"C:\\HOME>{typed}_"]
        for i, line in enumerate(lines[-7:]):
            colour = (
                (255, 110, 100)
                if line.startswith("error")
                else (120, 255, 140)
                if " 0 errors" in line
                else (220, 220, 220)
            )
            s.text(c.x + 6, c.y + 3 + i * 16, line, "term", colour)
        c = s.window(554, 314, 278, 148, "log of the porch lamp", "lamp")
        log_rows(s, c, home, when, "porch", 6)
        return s.gotowa() if isinstance(s, Ostry) else np.asarray(s.big())

    source = (ROOT / "examples/evening.rules").read_text(encoding="utf-8").splitlines()
    wanted = [*(f'rule   "{n}"' for n in bad_names), 'scene  "Good night"']
    out[:] = [
        "C:\\HOME>type evening.rules",
        *(" ".join(line.split()) for w in wanted for line in source if line.startswith(w)),
    ]
    at = lambda h, m, sec=0, day=0: SATURDAY + dt.timedelta(days=day, hours=h, minutes=m, seconds=sec)  # noqa: E731
    k = 0
    dusk = first.local(sun.sunset(SATURDAY.date(), bad.lat, bad.lon).timestamp()).replace(tzinfo=None)
    for i in range(16):  # sunset
        when = dusk + dt.timedelta(minutes=-24 + 3 * i)
        hot = ("Porch at dusk",) if 8 <= i < 12 else ()
        yield frame(first, when, bad, bad_names, k := k + 1, "Sunset: porch on" if i >= 8 else "", hot), 110
    for i in range(9):  # half past nine
        when = at(21, 26) + dt.timedelta(minutes=i)
        yield (
            frame(
                first,
                when,
                bad,
                bad_names,
                k := k + 1,
                "21:30: porch off" if i >= 4 else "",
                ("Porch saver",) if i >= 4 else (),
            ),
            110,
        )
    pair = [("person", 236, True, 0), ("capybara", 262, True, 0)]
    for i in range(4):
        yield frame(first, at(21, 59, 56 + i), bad, bad_names, k := k + 1, zoom=True), 260
    for i in range(3):  # one second of light
        yield (
            frame(
                first,
                at(22, 0, 0),
                bad,
                bad_names,
                k := k + 1,
                "Dog walk: porch on",
                ("Dog walk",),
                pair[: i + 1],
                True,
                True,
            ),
            330,
        )
    for i in range(12):
        text = "Good night: porch off" if i < 7 else "Hello?"
        hot = ("Bedtime",) if i < 7 else ()
        yield frame(first, at(22, 0, 1 + i), bad, bad_names, k := k + 1, text, hot, pair, False, True), 220
    cmd = "homerules check evening.rules"
    for i in range(0, len(cmd) + 1, 4):
        yield frame(first, at(22, 0, 13), bad, bad_names, k := k + 1, "", (), pair, False, True, typed=cmd[:i]), 90
    f = found[0]
    out[:] = [
        f"C:\\HOME>{cmd}",
        f"{f.level}   {f.kind} {' + '.join(f.rules)}",
        *textwrap.wrap(f.text, 60, initial_indent="    ", subsequent_indent="    "),
    ]
    levels = [sum(x.level == level for x in found) for level in ("error", "warning", "note")]
    out.append(f"{len(bad.rules)} rules, 365 days: {levels[0]} errors, {levels[1]} warnings, {levels[2]} note")
    for _ in range(9):
        yield (
            frame(
                first,
                at(22, 0, 14),
                bad,
                bad_names,
                k := k + 1,
                "Found by the checker",
                ("Dog walk", "Bedtime"),
                pair,
                False,
                True,
            ),
            320,
        )
    lamp_on = next(
        a for a, b in spans(other.history["porch"], other.now) if other.local(a).strftime("%d %H:%M") == "13 22:00"
    )
    for i in range(24):  # the other order
        when = at(22, 0, 1) + dt.timedelta(minutes=58 * i) if i < 23 else at(21, 29, 0, 1)
        hours = (other.seconds(when) - lamp_on) / 3600
        text = (
            "The other order: porch stays on"
            if i < 8
            else f"Still on after {hours:.0f} hours"
            if i < 23
            else "On for 23 and a half hours"
        )
        yield (
            frame(
                other,
                when,
                bad,
                bad_names,
                k := k + 1,
                text,
                ("Bedtime", "Dog walk") if i < 3 else (),
                extra="Same rules, other order",
            ),
            150 if i < 23 else 1700,
        )
    out[:] = [
        "C:\\HOME>homerules check evening-fixed.rules",
        "",
        f"{len(good.rules)} rules, 365 days: 0 errors, 0 warnings, 1 note",
    ]
    for i in range(26):  # repaired
        when = at(21, 59, 0) + dt.timedelta(seconds=80 * i)
        go = i / 25
        x = int(250 + 190 * min(1, go * 2)) if go < 0.5 else int(440 - 196 * (go * 2 - 1))
        right = go < 0.5
        walk = [] if i in (0, 25) else [("person", x, right, i), ("capybara", x + 28 if right else x - 32, right, i)]
        when = at(22, 31) if i == 25 else when
        hot = ("Bedtime",) if 1 <= i < 5 else ("Dog walk is over",) if i == 25 else ()
        text = "Repaired: the light stays on" if 1 <= i < 25 else "22:30: porch off" if i == 25 else ""
        yield (
            frame(fixed, when, good, good_names, k := k + 1, text, hot, walk, i in (1, 2, 24), title="porch-fixed.avi"),
            120 if i < 25 else 1500,
        )


# the banner -----------------------------------------------------------------------------------------------------------
def photo(name: str, w: int, h: int, cx: float, cy: float, zoom: float) -> Image.Image:
    return kadr(Image.open(ASSETS / f"photos/{name}.jpg"), w, h, cx, cy, zoom)


def banner():
    house, plan = House(), load(ROOT / "examples/evening-fixed.rules")
    home = Home(plan, SATURDAY - dt.timedelta(days=2)).run(SATURDAY + dt.timedelta(days=2))
    pictures = {False: photo("off", 158, 118, 0.305, 0.44, 2.05), True: photo("powr2_on", 158, 118, 0.30, 0.462, 2.05)}
    day = SATURDAY - dt.timedelta(days=1)  # a Friday: somebody comes home at 17:00
    marks = [day + dt.timedelta(hours=16, minutes=20 + 5 * i) for i in range(76)]
    for i, when in enumerate(marks):
        state = state_at(home, when)
        s = Ostry(840, 280)
        c = s.window(8, 8, 316, 156, "iot-home-lab", "house")
        s.text(c.x + 10, c.y + 8, "iot-home-lab", "h0", o.NAVY, 42)
        s.lines(
            c.x + 11,
            c.y + 62,
            [
                "Rules of a home in a text file.",
                "A checker lets them live a year and finds",
                "the ones that contradict each other.",
            ],
            "lead",
            step=20,
        )
        c = s.window(8, 170, 316, 102, "scene log", "notepad")
        s.rect(c, o.WHITE)
        t = home.seconds(when)
        rows = [
            e
            for e in home.log
            if e.kind == "switch" and e.t <= t and home.local(e.t).date() == day.date() and home.local(e.t).hour > 12
        ]
        for j, e in enumerate(rows[-4:]):
            y = c.y + 3 + j * 18
            s.text(c.x + 6, y, f"{home.local(e.t):%H:%M:%S}", "mono", o.NAVY)
            s.text(c.x + 72, y, e.cause[-1], "ui")
            s.text(c.r - 90, y, f"{e.target} {e.value}", "uib", GREEN_D if e.value == "on" else o.RED)
        c = s.window(
            330,
            8,
            328,
            264,
            "home.avi",
            "player",
            status=["simulated", f"sunset {home.local(sun.sunset(day.date(), plan.lat, plan.lon).timestamp()):%H:%M}"],
        )
        im = house.draw(when.replace(tzinfo=ZONE), state, i)
        s.photo(Box(c.x + 1, c.y + 1, 318, 216), im.crop((166, 22, 484, 238)))
        lcd(s, c.x + 7, c.y + 7, f"{when:%H:%M}")
        c = s.window(664, 8, 168, 166, "relays.jpg", "camera_photo", status=["photo, 30.11.2026"])
        s.foto(Box(c.x + 1, c.y + 1, 158, 118), pictures[state["porch"]])
        c = s.window(664, 180, 168, 92, "power", "power")
        watts = sum(plan.relays[r].load[0][0] for r, on in state.items() if on)
        s.sunken(Box(c.x + 4, c.y + 4, c.w - 8, 34), o.BLACK)
        s.text(c.r - 12, c.y + 5, f"{watts:.0f} W", "term2", o.GREEN, anchor="ra")
        s.text(c.x + 6, c.y + 44, "lamps of 9 W, assumed", "small")
        yield s.gotowa(), 105 if i < len(marks) - 1 else 1300


# the real relays ------------------------------------------------------------------------------------------------------
RELAYS = [  # photo, blue lamp of DUALR2, blue lamp of POWR2 (pixels of the photo), state, colours of both
    ("off", (380, 485), (900, 486), "everything off", "blue", "blue"),
    ("powr2_on", (388, 514), (893, 512), "POWR2 on", "blue", "red + blue"),
    ("channel_1", (388, 433), (882, 416), "POWR2 and channel 1 on", "blue + red", "red + blue"),
    ("channel_2", (406, 413), (906, 394), "POWR2 and channel 2 on", "blue + green", "red + blue"),
    ("both_channels", (509, 508), (966, 513), "POWR2 and both channels on", "blue + yellow-green", "red + blue"),
]


def aligned(
    im: Image.Image, dual, powr, w: int, h: int, scale: float, at: tuple[float, float], on_powr=False
) -> Image.Image:
    """The photo turned and scaled so that both blue lamps are always in the same place. 520 pixels between them is scale 1."""
    v = complex(powr[0] - dual[0], powr[1] - dual[1]) / 520 / scale
    origin = complex(*(powr if on_powr else dual)) - v * complex(*at)
    return im.transform(
        (w, h), Image.AFFINE, (v.real, -v.imag, origin.real, v.imag, v.real, origin.imag), Image.BICUBIC
    )


def relays():
    views = []
    for name, dual, powr, *_ in RELAYS:
        im = Image.open(ASSETS / f"photos/{name}.jpg").convert("RGB")
        near = [
            aligned(im, dual, powr, 520, 292, 3.2, at, second)
            for at, second in (((230, 150), False), ((330, 150), True))
        ]
        soft = [v.filter(ImageFilter.GaussianBlur(2)) for v in near]
        views.append((aligned(im, dual, powr, 1076, 716, 0.66, (245, 225)), *soft))

    def panel(pictures, i):
        name, _, _, text, d_text, p_text = RELAYS[i]
        s = Ostry(840, 420)
        c = s.window(
            8,
            8,
            548,
            404,
            f"{name}.jpg",
            "camera_photo",
            status=["Laboratory, 30 November 2026", "the print on the housings is painted over"],
        )
        b = Box(c.x + 1, c.y + 1, 538, 358)
        s.foto(b, pictures[0])
        caption(s, b.x + 8, b.b - 42, text)
        for j, (title, colour) in enumerate((("DUALR2, enlarged", d_text), ("POWR2, enlarged", p_text))):
            c = s.window(562, 8 + j * 205, 270, 199, title, "lamp")
            s.foto(Box(c.x + 1, c.y + 1, 260, 146), pictures[1 + j])
            s.text(c.x + 6, c.b - 24, colour, "leadb")
        return s.gotowa()

    for i in range(len(RELAYS)):
        yield panel(views[i], i), 1600
        n = (i + 1) % len(RELAYS)
        for k in (0.3, 0.7):
            yield (
                panel([Image.blend(a, b, k) for a, b in zip(views[i], views[n], strict=True)], i if k < 0.5 else n),
                80,
            )


# a year of the garden light ---------------------------------------------------------------------------------------------
def year():
    plan = load(ROOT / "examples/evening.rules")
    home = Home(plan, dt.datetime(2026, 12, 31)).run(dt.datetime(2028, 1, 2))
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=i) for i in range(365)]
    rows, wide = 288, 2
    sky, lamp = np.zeros((rows, 365, 3), np.uint8), np.zeros((rows, 365), bool)
    on = spans(home.history["garden"], home.now)
    starts = np.array([a for a, _ in on])
    ends = np.array([b for _, b in on])
    for i, day in enumerate(days):  # a column goes from noon to noon
        t0 = home.seconds(dt.datetime.combine(day, dt.time(12)))
        for j in range(rows):
            t = t0 + j * 300 + 150
            top, low = _mix(SKY, sun.elevation(dt.datetime.fromtimestamp(t, dt.UTC), plan.lat, plan.lon))
            sky[j, i] = top * 0.55 + low * 0.45
            k = np.searchsorted(starts, t) - 1
            lamp[j, i] = k >= 0 and t < ends[k]
    both = sky.copy()
    both[lamp] = (255, 226, 96)
    hours = lamp.sum(0) * 300 / 3600
    big = [np.repeat(np.repeat(a, wide, 1), 1, 0) for a in (sky, both)]
    six = [(0, "12:00"), (72, "18:00"), (144, "24:00"), (216, "06:00"), (287, "12:00")]
    steps = [*range(0, 365, 6), 364]
    for n, i in enumerate(steps):
        s = Screen(840, 440)
        c = s.window(
            8,
            8,
            824,
            424,
            "a year of the garden light, 2027",
            "chart",
            status=[
                "yellow: the lamp is on",
                "colours: the sky over Lublin",
                "simulated, rules of examples/evening.rules",
            ],
        )
        b = Box(c.x + 48, c.y + 8, 365 * wide, rows)
        s.d.rectangle([b.x - 1, b.y - 1, b.r, b.b], outline=o.BLACK)
        a = big[0].copy()
        a[:, : (i + 1) * wide] = big[1][:, : (i + 1) * wide]
        s.im.paste(Image.fromarray(a), (b.x, b.y))
        y22 = b.y + 120
        for x in range(b.x, b.r, 6):
            s.d.line([(x, y22), (x + 2, y22)], fill=o.RED)
        s.text(b.x - 6, y22 - 7, "22:00", "uib", o.RED, anchor="ra")
        for j, label in six:
            s.text(b.x - 6, b.y + j - 7, label, "ui", anchor="ra")
        for m in range(1, 13):
            x = b.x + (dt.date(2027, m, 1) - days[0]).days * wide
            s.d.line([(x, b.b), (x, b.b + 4)], fill=o.BLACK)
            s.text(x + 30, b.b + 4, f"{dt.date(2027, m, 1):%b}", "ui", anchor="ma")
        x = b.x + i * wide
        s.d.line([(x, b.y), (x, b.b)], fill=o.WHITE)
        bad = hours[: i + 1] > 12
        lcd(s, c.x + 8, c.b - 42, f"{days[i]:%d %b}")
        text = f"on for {hours[i]:.1f} h"
        s.text(c.x + 130, c.b - 38, text, "h2", o.RED if hours[i] > 12 else o.BLACK)
        if bad.any():
            s.text(
                c.x + 300,
                c.b - 38,
                f"lit day and night, {bad.sum()} day{'s' if bad.sum() > 1 else ''} so far",
                "h2",
                o.RED,
            )
        else:
            s.text(c.x + 300, c.b - 38, "off at 22:00, as planned", "h2")
        yield (
            np.asarray(s.big()),
            3500 if n == len(steps) - 1 else 700 if days[i].month == 6 and hours[i] > 12 and bad.sum() <= 6 else 95,
        )


FILMS = {"banner": banner, "conflict": conflict, "relays": relays, "year": year}


def frames(name: str) -> tuple[Path, list[int]]:
    """Draws a film as PNG files into build/NAME, one after another, so that little memory is needed."""
    folder = ROOT / "build" / name
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.png"):
        old.unlink()
    ms = []
    for i, (picture, length) in enumerate(FILMS[name]()):
        Image.fromarray(picture).save(folder / f"{i:03}.png", compress_level=1)
        ms.append(length)
    (folder / "ms.txt").write_text(" ".join(map(str, ms)))
    print(f"{name}: {len(ms)} frames, {sum(ms) / 1000:.1f} s")
    return folder, ms


def drawn(name: str) -> tuple[Path, list[int]]:
    folder = ROOT / "build" / name
    return folder, [int(m) for m in (folder / "ms.txt").read_text().split()]


def webp(name: str) -> None:
    """Drawings without loss, photos with loss. img2webp belongs to the libwebp tools."""
    folder, ms = drawn(name)
    how = ["-lossy", "-q", "82", "-m", "4"] if name == "relays" else ["-lossless", "-q", "40", "-m", "3"]
    cmd = ["img2webp", "-loop", "0", "-kmin", "9", "-kmax", "17"]
    for i, m in enumerate(ms):
        cmd += ["-d", str(m), *how, str(folder / f"{i:03}.png")]
    out = ASSETS / f"{name}.webp"
    subprocess.run([*cmd, "-o", str(out)], check=True, capture_output=True)
    print(f"{out.name}: {out.stat().st_size / 1e6:.2f} MB")


def mp4(name: str, target: Path) -> None:
    folder, ms = drawn(name)
    lines = [f"file '{folder / f'{i:03}.png'}'\nduration {m / 1000}" for i, m in enumerate(ms)]
    (folder / "list.txt").write_text("\n".join([*lines, lines[-1].splitlines()[0]]))
    out = target / f"homerules_{name}.mp4"
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(folder / "list.txt"),
        "-an",
        "-threads",
        "1",
        "-vf",
        "fps=20",
    ]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-map_metadata",
        "-1",
    ]
    subprocess.run([*cmd, str(out)], check=True)
    print(f"{out.name}: {out.stat().st_size / 1e6:.2f} MB")


def sheet(name: str) -> None:
    """Nine frames on one picture, for a look at them."""
    folder, ms = drawn(name)
    pick = [Image.open(folder / f"{int(i):03}.png") for i in np.linspace(0, len(ms) - 1, 9)]
    w, h = pick[0].size
    out = Image.new("RGB", (w * 3 // 2, h * 3 // 2))
    for n, im in enumerate(pick):
        out.paste(im.resize((w // 2, h // 2)), (n % 3 * w // 2, n // 3 * h // 2))
    out.save(ROOT / f"build/{name}.png")


def main(argv: list[str]) -> None:
    """films.py draw|sheet|webp NAME ... or films.py mp4 FOLDER NAME ..."""
    what, *rest = argv
    target = Path(rest.pop(0)) if what == "mp4" else None
    for name in rest or list(FILMS):
        if what == "mp4":
            mp4(name, target)
        else:
            {"draw": frames, "sheet": sheet, "webp": webp}[what](name)


if __name__ == "__main__":
    main(sys.argv[1:])
