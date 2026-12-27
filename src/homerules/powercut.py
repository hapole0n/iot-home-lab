"""What the home looks like after a power cut, for the three memories that a relay can have: off, on, last state."""

from __future__ import annotations

import datetime as dt
from dataclasses import replace

from .engine import Home, different
from .rules import Plan

MEMORIES = ("off", "on", "last")


def with_memory(plan: Plan, memory: str) -> Plan:
    return replace(plan, relays={n: replace(r, after_cut=memory) for n, r in plan.relays.items()})


def wrong_hours(plan: Plan, relay: str, cut: dt.datetime, minutes: float = 10, watch: int = 24) -> float:
    """Hours after the cut in which the relay is not in the state it would have without the cut."""
    start = cut - dt.timedelta(days=2)
    end = cut + dt.timedelta(hours=watch, minutes=minutes)
    normal = Home(plan, start).run(end)
    hit = Home(plan, start).cut(cut, minutes * 60).run(end)
    return (
        different(normal.history[relay], hit.history[relay], normal.seconds(cut) + minutes * 60, normal.seconds(end))
        / 3600
    )


def table(plan: Plan, relay: str, year: int, minutes: float = 10, step: int = 1) -> dict[str, dict]:
    """Cuts at every hour of the 15th of every month. Mean and worst hours with the wrong state, for every memory."""
    out = {}
    for memory in MEMORIES:
        p = with_memory(plan, memory)
        cuts = [dt.datetime(year, m, 15, h, 55) for m in range(1, 13) for h in range(0, 24, step)]
        hours = [wrong_hours(p, relay, c, minutes) for c in cuts]
        worst = max(range(len(hours)), key=hours.__getitem__)
        out[memory] = {
            "mean_h": round(sum(hours) / len(hours), 2),
            "worst_h": round(hours[worst], 2),
            "worst_cut": cuts[worst].isoformat(" ", "minutes"),
            "wrong_cuts": sum(h > 0 for h in hours),
            "cuts": len(hours),
        }
    return out
