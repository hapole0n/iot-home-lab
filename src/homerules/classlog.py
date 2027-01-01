"""The afternoon in the laboratory, 30 November 2026, played again and compared with the log on the screenshot."""

from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

from .engine import Home
from .rules import Plan


def read_log(path: str | Path) -> list[tuple[str, str]]:
    """(time, scene) of the screenshot, oldest first."""
    with open(path, encoding="utf-8", newline="") as f:
        return sorted((r["time"], r["scene"]) for r in csv.DictReader(f))


def replay(plan: Plan, log: list[tuple[str, str]], off_before: float = 2.0) -> Home:
    """Every second with an entry means that POWR2 was switched on then. That it was switched off `off_before`
    seconds earlier is an assumption: the log shows no switching off, but without it a relay cannot be switched on again."""
    day = dt.date(2026, 11, 30)
    home = Home(plan, dt.datetime.combine(day, dt.time(15, 0)))
    for t in sorted({t for t, _ in log}):
        on = dt.datetime.combine(day, dt.time.fromisoformat(t))
        home.press(on - dt.timedelta(seconds=off_before), "powr2", "off").press(on, "powr2", "on")
    return home.run(dt.datetime.combine(day, dt.time(15, 38)))


def compare(home: Home, log: list[tuple[str, str]]) -> dict[str, list[tuple[str, str]]]:
    first = min(t for t, _ in log)
    mine = [(f"{home.local(e.t):%H:%M:%S}", e.target) for e in home.log if e.kind == "rule"]
    mine = [m for m in mine if m[0] >= first]
    return {
        "both": [m for m in mine if m in log],
        "only_engine": [m for m in mine if m not in log],
        "only_class": [x for x in log if x not in mine],
    }
