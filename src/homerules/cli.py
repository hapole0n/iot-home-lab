"""homerules check | run | day | sun | cut"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from zoneinfo import ZoneInfo

from . import sun
from .check import check
from .engine import Home, energy, spans
from .powercut import MEMORIES, table
from .rules import Plan, RuleError, load


def day_lines(plan: Plan, day: dt.date) -> list[str]:
    """One line per relay, 96 characters for the 24 hours, # is on."""
    home = Home(plan, dt.datetime.combine(day - dt.timedelta(days=2), dt.time())).run(
        dt.datetime.combine(day, dt.time(23, 59))
    )
    t0 = home.seconds(dt.datetime.combine(day, dt.time()))
    rows = [" " * 9 + "".join(f"{h:<8d}" for h in range(0, 24, 2))]
    for r, h in home.history.items():
        on = spans(h, home.now)
        rows.append(
            f"{r:8.8} "
            + "".join(
                "#" if any(a < t0 + (i + 1) * 900 and b > t0 + i * 900 for a, b in on) else "." for i in range(96)
            )
        )
    return rows


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="homerules", description="Rules of a home: run them on a virtual clock and find contradictions."
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    texts = {
        "check": "find rules that contradict each other, exit code 1 when there is an error",
        "run": "log of the virtual home",
        "day": "one day as a picture made of characters",
        "cut": "hours in the wrong state after a power cut",
    }
    subs = {n: sub.add_parser(n, help=h) for n, h in texts.items()}
    for s in subs.values():
        s.add_argument("file")
        s.add_argument(
            "--from",
            dest="start",
            type=dt.date.fromisoformat,
            default=dt.date(2027, 1, 1),
            help="first day, 2027-01-01",
        )
    for n, d in (("check", 365), ("run", 1)):
        subs[n].add_argument("--days", type=int, default=d)
    subs["cut"].add_argument("relay")
    s = sub.add_parser("sun", help="sunrise and sunset")
    s.add_argument("day", type=dt.date.fromisoformat)
    s.add_argument("--lat", type=float, default=51.2465)
    s.add_argument("--lon", type=float, default=22.5684)
    s.add_argument("--zone", default="Europe/Warsaw")
    a = p.parse_args(argv)
    if a.cmd == "sun":
        for name, f in (("sunrise", sun.sunrise), ("sunset", sun.sunset)):
            t = f(a.day, a.lat, a.lon)
            print(f"{name:8}", f"{t.astimezone(ZoneInfo(a.zone)):%H:%M:%S}" if t else "none on this day")
        return 0
    try:
        plan = load(a.file)
    except (RuleError, OSError) as e:
        print(f"{a.file}: {e}", file=sys.stderr)
        return 2
    if a.cmd == "check":
        found = check(plan, a.start, a.days)
        print("\n".join(map(str, found)) or "nothing found")
        n = {level: sum(f.level == level for f in found) for level in ("error", "warning", "note")}
        counts = ", ".join(f"{k} {level}{'' if k == 1 else 's'}" for level, k in n.items())
        print(f"\n{len(plan.rules)} rules, {a.days} days: {counts}")
        return 1 if n["error"] else 0
    if a.cmd == "day":
        print("\n".join(day_lines(plan, a.start)))
    elif a.cmd == "cut":
        rows = table(plan, a.relay, a.start.year, step=3)
        for m in MEMORIES:
            r = rows[m]
            print(
                f"{m:5} wrong after {r['wrong_cuts']:3} of {r['cuts']} cuts, mean {r['mean_h']:5.2f} h, worst {r['worst_h']:5.2f} h ({r['worst_cut']})"
            )
    else:
        home = Home(plan, dt.datetime.combine(a.start, dt.time())).run(
            dt.datetime.combine(a.start + dt.timedelta(days=a.days), dt.time())
        )
        for e in home.log:
            print(f"{home.local(e.t):%Y-%m-%d %H:%M:%S}  {e.kind:7} {e.target:18} {e.value:4} {' > '.join(e.cause)}")
        for n, r in plan.relays.items():
            print(f"{n}: {energy(r, home.history[n], home.now):.3f} kWh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
