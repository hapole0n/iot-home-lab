"""Charts of the README from results.json and data/: python tools/charts.py"""

from __future__ import annotations

import csv
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "tools/style")]

import numpy as np  # noqa: E402
from okna import Box  # noqa: E402
from ostre import Ostry  # noqa: E402
from PIL import Image  # noqa: E402
from wykres import GOLD, GREEN, NAVY, RED, TEAL, okno, plt  # noqa: E402

from homerules import load, sun  # noqa: E402
from homerules.classlog import compare, read_log, replay  # noqa: E402
from homerules.engine import Home, spans  # noqa: E402
from homerules.powercut import MEMORIES, with_memory, wrong_hours  # noqa: E402

OUT = ROOT / "docs/assets"
LAT, LON = 51.2465, 22.5684


def minutes(clock: str) -> float:
    h, m, *s = map(int, clock.split(":"))
    return h * 60 + m + (s[0] / 60 if s else 0)


def class_log() -> None:
    """The afternoon of 30 November: screenshots, sunset, and the log beside the log of the engine."""
    log = read_log(ROOT / "data/scene_log.csv")
    r = compare(replay(load(ROOT / "examples/class.rules"), log), log)
    with open(ROOT / "data/timeline.csv", encoding="utf-8", newline="") as f:
        shots = [(minutes(x["clock"]), x["source"]) for x in csv.DictReader(f)]
    fig, (a, b) = plt.subplots(2, 1, figsize=(8.6, 5.0), height_ratios=(1, 1.35))
    a.scatter(
        [m for m, s in shots if s == "screenshot"],
        [1] * sum(s == "screenshot" for _, s in shots),
        marker="s",
        s=52,
        color=NAVY,
    )
    a.scatter(
        [m for m, s in shots if s == "photo"], [0] * sum(s == "photo" for _, s in shots), marker="D", s=52, color=TEAL
    )
    down = sun.sunset(dt.date(2026, 11, 30), LAT, LON).timestamp() % 86400 / 60 + 60
    a.axvline(down, color=GOLD, lw=3)
    a.axvline(minutes("15:12"), color=GREEN, lw=1.6, ls="--")
    a.annotate("schedule 15:12", (minutes("15:12"), 1.62), (4, 0), textcoords="offset points", color=GREEN, va="center")
    a.annotate(
        "sunset 15:26, calculated", (down, 1.62), (6, 0), textcoords="offset points", color="#8a5a00", va="center"
    )
    a.annotate(
        "no automatic\nscene yet",
        (minutes("15:24"), 1),
        (-8, -24),
        textcoords="offset points",
        ha="right",
        va="center",
        fontsize=9,
    )
    a.annotate(
        "Sunset OFF and\nSunrise ON exist",
        (minutes("15:30"), 1),
        (8, -24),
        textcoords="offset points",
        va="center",
        fontsize=9,
    )
    a.set(
        yticks=[0, 1],
        yticklabels=["photos", "screenshots"],
        ylim=(-0.6, 2.0),
        xlim=(903, 941),
        title="30 November 2026, clock of the telephone",
    )
    ticks = range(905, 941, 5)
    a.set_xticks(ticks, [f"{t // 60}:{t % 60:02d}" for t in ticks])
    level = {"Notification": 0, "Power double off": 1}
    for clock, scene in r["both"]:
        t = minutes(clock) * 60 - minutes("15:35") * 60
        b.scatter(t, level[scene] + 0.13, s=62, color=NAVY, zorder=3)
        b.scatter(t, level[scene] - 0.13, s=62, color=GREEN, zorder=3)
    for clock, scene in r["only_engine"]:
        t = minutes(clock) * 60 - minutes("15:35") * 60
        b.scatter(t, level[scene] - 0.13, s=62, color=GREEN, zorder=3)
        b.scatter(t, level[scene] + 0.13, s=78, facecolors="none", edgecolors=RED, linewidths=1.8, zorder=3)
    middle = np.mean([minutes(c) for c, _ in r["only_engine"]]) * 60 - minutes("15:35") * 60
    text = " and ".join(c for c, _ in r["only_engine"]) + ": not in the log"
    b.annotate(
        text, (middle, -0.13), (0, -22), textcoords="offset points", ha="center", va="center", color=RED, fontsize=9
    )
    b.scatter([], [], s=62, color=NAVY, label="log on the screenshot")
    b.scatter([], [], s=62, color=GREEN, label="virtual home")
    b.legend(loc="upper left", ncols=2)
    t = [0, 30, 60, 90, 120]
    b.set_xticks(t, [f"15:{35 + x // 60}:{x % 60:02d}" for x in t])
    b.set(
        yticks=[0, 1],
        yticklabels=["Notification", "Power\ndouble off"],
        ylim=(-0.85, 1.95),
        xlim=(8, 128),
        title="Scenes that ran between 15:35 and 15:37",
    )
    okno(
        fig,
        OUT / "class_log.png",
        "class_log.png",
        "notepad",
        ["9 entries on the screenshot, 9 of them in the virtual home", "2 more in the virtual home"],
    )


def day() -> None:
    """One Friday in June: the rules with the mistakes and the repaired ones, one line for every relay."""
    when = dt.datetime(2027, 6, 18)
    fig, axes = plt.subplots(2, 1, figsize=(8.6, 5.0), sharex=True)
    names = ["porch", "garden", "stairs", "heater"]
    up, down = (f(when.date(), LAT, LON).timestamp() for f in (sun.sunrise, sun.sunset))
    for ax, file, title in zip(
        axes,
        ("evening", "evening-fixed"),
        ("evening.rules, 18 June 2027", "evening-fixed.rules, the same day"),
        strict=True,
    ):
        home = Home(load(ROOT / f"examples/{file}.rules"), when - dt.timedelta(days=3)).run(when + dt.timedelta(days=1))
        t0 = home.seconds(when)
        ax.axvspan(0, (up - t0) / 3600, color="#d8dcea", lw=0)
        ax.axvspan((down - t0) / 3600, 24, color="#d8dcea", lw=0)
        for i, n in enumerate(names):
            for a, b in spans(home.history[n], home.now):
                a, b = max(0, (a - t0) / 3600), min(24, (b - t0) / 3600)
                if b > a:
                    ax.barh(
                        i,
                        max(b - a, 0.035),
                        left=a,
                        height=0.62,
                        color=RED if n == "heater" else GOLD,
                        edgecolor="black",
                        linewidth=0.5,
                    )
        ax.set(yticks=range(4), yticklabels=names, xlim=(0, 24), ylim=(3.6, -0.6), title=title)
        ax.set_xticks(range(0, 25, 2), [f"{h}:00" for h in range(0, 25, 2)])
        ax.tick_params(labelbottom=True)
    okno(
        fig,
        OUT / "day.png",
        "one_day.png",
        "chart",
        ["yellow: lamp on, red: heater on", "grey: the sun is down", "simulated"],
    )


def power_cut() -> None:
    """Hours in the wrong state after a cut of ten minutes, by hour of the day and month, for the garden light."""
    plan = load(ROOT / "examples/evening-fixed.rules")
    fig, axes = plt.subplots(1, 3, figsize=(8.6, 3.7), sharey=True)
    for ax, memory in zip(axes, MEMORIES, strict=True):
        p = with_memory(plan, memory)
        z = np.array(
            [[wrong_hours(p, "garden", dt.datetime(2027, m, 15, h, 55)) for m in range(1, 13)] for h in range(24)]
        )
        im = ax.pcolormesh(
            np.arange(13) + 0.5, np.arange(25), z, cmap="YlOrRd", vmin=0, vmax=24, edgecolors="white", linewidth=0.4
        )
        ax.set(title=f"{memory}: {z.mean():.2f} h on average", xlabel="month", xticks=range(1, 13, 2), ylim=(24, 0))
        rows = [*range(0, 24, 3), 23]
        ax.set_yticks([h + 0.5 for h in rows], [f"{h}:55" for h in rows])
        ax.grid(False)
    axes[0].set_ylabel("the mains fail at")
    fig.colorbar(im, ax=axes, label="hours in the wrong state", ticks=range(0, 25, 6))
    okno(
        fig,
        OUT / "power_cut.png",
        "power_cut.png",
        "plug",
        ["garden light, cut of 10 minutes", "15th of every month, 288 cuts per memory", "simulated"],
    )


def sun_check() -> None:
    """NOAA formula of the package minus PyEphem for every day of 2027."""
    import ephem

    days = [dt.date(2027, 1, 1) + dt.timedelta(days=i) for i in range(365)]
    fig, ax = plt.subplots(figsize=(8.6, 2.9))
    for rising, colour, label in ((True, GOLD, "sunrise"), (False, NAVY, "sunset")):
        diff = []
        for d in days:
            o = ephem.Observer()
            o.lat, o.lon, o.pressure, o.horizon = str(LAT), str(LON), 0, "-0:49:58.8"
            o.date = dt.datetime.combine(d, dt.time()) - dt.timedelta(hours=LON / 15)
            e = (
                (o.next_rising if rising else o.next_setting)(ephem.Sun(), use_center=True)
                .datetime()
                .replace(tzinfo=dt.UTC)
            )
            diff.append((sun.event(d, LAT, LON, rising) - e).total_seconds())
        ax.plot(days, diff, color=colour, label=label)
    ax.axhline(0, color="black", lw=0.8)
    ax.set(ylabel="seconds", title="NOAA formula minus PyEphem, Lublin 2027", ylim=(-6, 6))
    ax.legend(ncols=2, loc="upper right")
    okno(fig, OUT / "sun.png", "sun.png", "sun", ["730 sunrises and sunsets"])


def telephone() -> None:
    """What was on the table and on the telephone: one photo and four screenshots from the report."""
    s = Ostry(840, 458)
    screens = ROOT / "coursework/screens"

    def show(x, y, w, h, title, icon, status, path, rows=None):
        c = s.window(x, y, w, h, title, icon, status=status)
        b = Box(c.x + 1, c.y + 1, c.w - 2, c.h - 2)
        im = Image.open(path).convert("RGB")
        im = im.crop((0, rows[0], im.width, rows[1])) if rows else im
        high = round(im.height * 2 * b.w / im.width)
        page = Image.new("RGB", (2 * b.w, 2 * b.h), (244, 246, 250))
        page.paste(im.resize((2 * b.w, high), Image.LANCZOS), (0, 0))
        s.foto(b, page)

    text = "15:13, the schedule has switched POWR2 on: 0 W, 0 A, 231.77 V"
    show(8, 8, 420, 239, "POWR2 after 15:12", "camera_photo", text, OUT / "photos/after_schedule.jpg", (0, 895))
    show(8, 253, 207, 197, "schedule", "window", "every day, 15:12, on", screens / "r08b_harmonogram.jpg", (240, 1130))
    show(
        221, 253, 207, 197, "timers", "window", "off in 15 h 17 min, on in 1 min", screens / "r10_timery.jpg", (0, 832)
    )
    show(434, 8, 196, 442, "scenes", "house", "4 by hand, sunset, sunrise", screens / "r13_sceny_auto.jpg")
    show(636, 8, 196, 442, "scene log", "notepad", "9 lines, all successful", screens / "r19_dziennik_scen.jpg")
    Image.fromarray(s.gotowa()).save(OUT / "telephone.jpg", quality=90, optimize=True)


if __name__ == "__main__":
    for f in (telephone, class_log, day, sun_check, power_cut):
        f()
        print(f.__name__)
