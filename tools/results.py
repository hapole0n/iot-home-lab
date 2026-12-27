"""Every number of the README: python tools/results.py writes results.json (under a minute)."""

from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import ephem

from homerules import check, load, sun
from homerules.classlog import compare, read_log, replay
from homerules.engine import Home, energy, spans
from homerules.powercut import table
from homerules.rules import parse

ROOT = Path(__file__).parent.parent
LAT, LON, Z = 51.2465, 22.5684, ZoneInfo("Europe/Warsaw")
PRICE = 1.10  # PLN for a kWh, assumed
YEAR = dt.datetime(2027, 1, 1), dt.datetime(2028, 1, 1)


def clock(t: dt.datetime) -> str:
    return f"{t.astimezone(Z):%H:%M:%S}"


def reference(day: dt.date, rising: bool) -> dt.datetime:
    o = ephem.Observer()
    o.lat, o.lon, o.pressure, o.horizon = str(LAT), str(LON), 0, "-0:49:58.8"
    o.date = dt.datetime.combine(day, dt.time()) - dt.timedelta(hours=LON / 15)
    f = o.next_rising if rising else o.next_setting
    return f(ephem.Sun(), use_center=True).datetime().replace(tzinfo=dt.UTC)


def sun_numbers() -> dict:
    days = [dt.date(2027, 1, 1) + dt.timedelta(days=i) for i in range(365)]
    signed = [(sun.event(d, LAT, LON, r) - reference(d, r)).total_seconds() for d in days for r in (True, False)]
    diff = [abs(x) for x in signed]
    length = {d: (sun.sunset(d, LAT, LON) - sun.sunrise(d, LAT, LON)).total_seconds() for d in days}
    longest, shortest = max(length, key=length.get), min(length, key=length.get)
    return {
        "compared_events": len(diff),
        "largest_difference_s": round(max(diff), 1),
        "from_to_s": [round(min(signed), 1), round(max(signed), 1)],
        "mean_difference_s": round(sum(diff) / len(diff), 1),
        "longest_day": [str(longest), str(dt.timedelta(seconds=round(length[longest])))],
        "shortest_day": [str(shortest), str(dt.timedelta(seconds=round(length[shortest])))],
        "class_day_sunset": clock(sun.sunset(dt.date(2026, 11, 30), LAT, LON)),
        "next_sunrise": clock(sun.sunrise(dt.date(2026, 12, 1), LAT, LON)),
        "next_sunset": clock(sun.sunset(dt.date(2026, 12, 1), LAT, LON)),
    }


def porch() -> dict:
    """The conflict of 22:00 in both orders."""
    plan, out = load(ROOT / "examples/evening.rules"), {}
    for name, back in (("file_order", False), ("other_order", True)):
        home = Home(plan, YEAR[0], backwards=back).run(YEAR[1])
        kwh = energy(plan.relays["porch"], home.history["porch"], home.now)
        ten = [b - a for a, b in spans(home.history["porch"], home.now) if home.local(a).strftime("%H:%M") == "22:00"]
        out[name] = {
            "porch_kwh": round(kwh, 1),
            "porch_pln": round(kwh * PRICE, 2),
            "on_at_22_nights": len(ten),
            "lit_after_22_s": round(sum(ten) / len(ten)) if ten else None,
        }
        winter = [
            b - a for a, b in spans(home.history["porch"], home.now) if home.local(a).strftime("%m %H:%M") == "12 22:00"
        ]
        out[name]["lit_after_22_december"] = str(dt.timedelta(seconds=round(winter[0]))) if winter else None
    return out


def garden() -> dict:
    """The garden light after the order of two rules has changed in June."""
    plan = load(ROOT / "examples/evening.rules")
    home = Home(plan, YEAR[0]).run(YEAR[1])
    on = spans(home.history["garden"], home.now)
    long = [(a, b) for a, b in on if b - a > 6 * 3600]
    kwh = energy(plan.relays["garden"], home.history["garden"], home.now)
    return {
        "long_nights": len(long),
        "from": f"{home.local(long[0][0]):%Y-%m-%d}",
        "to": f"{home.local(long[-1][0]):%Y-%m-%d}",
        "hours_in_long_nights": round(sum(b - a for a, b in long) / 3600),
        "hours_all_year": round(sum(b - a for a, b in on) / 3600),
        "hours_other_days": round(sum(b - a for a, b in on if b - a <= 6 * 3600) / 3600),
        "kwh": round(kwh, 2),
    }


def class_rules() -> dict:
    """The rules of the laboratory for a year, with an assumed lamp of 9 W, and the same rules the other way round."""
    text = (
        (ROOT / "examples/class.rules")
        .read_text(encoding="utf-8")
        .replace("relay  powr2   load 0 W", "relay  powr2   load 9 W")
    )
    turned = (
        text.replace("-> powr2 off", "-> powr2 xx")
        .replace("-> powr2 on", "-> powr2 off")
        .replace("powr2 xx", "powr2 on")
    )
    out = {}
    for name, t in (("as_in_class", text), ("turned_round", turned)):
        plan = parse(t)
        home = Home(plan, YEAR[0]).run(YEAR[1])
        dark = lit = 0.0
        for a, b in spans(home.history["powr2"], home.now):
            lit += b - a
            m = a
            while m < b:  # one minute is fine enough here
                day = home.local(m).date()
                if not sun.sunrise(day, LAT, LON).timestamp() <= m < sun.sunset(day, LAT, LON).timestamp():
                    dark += min(60, b - m)
                m += 60
        out[name] = {
            "hours_on": round(lit / 3600),
            "hours_on_in_the_dark": round(dark / 3600),
            "kwh_9w_assumed": round(energy(plan.relays["powr2"], home.history["powr2"], home.now), 1),
        }
    return out


def main() -> None:
    t = time.perf_counter()
    evening, fixed, lab = (load(ROOT / f"examples/{n}.rules") for n in ("evening", "evening-fixed", "class"))
    log = read_log(ROOT / "data/scene_log.csv")
    r = compare(replay(lab, log), log)
    t0 = time.perf_counter()
    year = Home(evening, YEAR[0]).run(YEAR[1])
    speed = time.perf_counter() - t0
    result = {
        "note": "simulated unless the key says measured or assumed; measured values were read from the application in class on 2026-11-30",
        "measured_in_class": {"voltage_v": [232.41, 231.77], "power_w": 0.0, "current_a": 0.0, "log_entries": len(log)},
        "assumed": {"price_pln_per_kwh": PRICE, "lamp_w": 9, "year": 2027},
        "checker": {
            n: {"rules": len(p.rules), "findings": [[f.level, f.kind, list(f.rules), f.text] for f in check(p, d)]}
            for n, p, d in (
                ("evening", evening, YEAR[0].date()),
                ("evening-fixed", fixed, YEAR[0].date()),
                ("class", lab, dt.date(2026, 12, 1)),
            )
        },
        "class_log": {"both": len(r["both"]), "only_engine": r["only_engine"], "only_class": r["only_class"]},
        "class_year": class_rules(),
        "porch_22": porch(),
        "garden_june": garden(),
        "power_cut_10_min": {n: table(fixed, n, 2027) for n in ("porch", "garden")},
        "sun": sun_numbers(),
        "speed": {"year_of_evening_rules_s": round(speed, 2), "log_lines": len(year.log)},
    }
    (ROOT / "results.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        json.dumps({k: v for k, v in result.items() if k != "checker"}, indent=1), f"\n{time.perf_counter() - t:.1f} s"
    )


if __name__ == "__main__":
    main()
