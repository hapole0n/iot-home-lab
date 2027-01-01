"""Finds rules that look harmless one by one and do something wrong together.

The checker does not guess from the text. It runs the home for a year, once with the rules of one second in the order of
the file and once backwards, and reads both logs. Only the search for circles starts from the text, every circle is then
tried out in the virtual home.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations, product
from zoneinfo import ZoneInfo

from .engine import Entry, Home, moments
from .rules import At, Every, Plan, Power, Rule, When

WINDOW = 60.0  # seconds: two commands closer than this meet each other


@dataclass
class Finding:
    level: str  # "error", "warning", "note"
    kind: str  # "conflict", "order", "loop", "twice", "never", "useless"
    rules: tuple[str, ...]
    text: str
    days: int = 0
    first: dt.datetime | None = None
    data: dict = field(default_factory=dict)

    def __str__(self) -> str:
        return f"{self.level:7} {self.kind:8} {' + '.join(self.rules)}\n        {self.text}"


def effects(plan: Plan, rule: Rule, seen: frozenset[str] = frozenset()) -> set[tuple[str, str]]:
    """Every (relay, value) that a rule commands, also through scenes."""
    out: set[tuple[str, str]] = set()
    for a in rule.actions:
        if a.kind == "switch":
            out.add((a.target, a.value))
        elif a.kind == "run" and a.target not in seen:
            out |= effects(plan, plan.rule(a.target), seen | {rule.name})
    return out


def author(plan: Plan, cause: tuple[str, ...]) -> str:
    """The rule behind a command: a scene is only its tool, so the name of the rule that started it is given."""
    ruled = [n for n in cause if any(r.name == n and r.trigger for r in plan.rules)]
    return ruled[-1] if ruled else cause[-1]


def _commands(home: Home) -> dict[str, list[tuple[float, str, Entry]]]:
    out = defaultdict(list)
    for e in home.log:
        if e.kind in ("switch", "same", "wait") and e.cause and e.cause[-1] in home.names:
            out[e.target].append((e.t, e.value, e))
    return out


def _state_at(history: list[tuple[float, bool]], times: list[float]) -> list[bool]:
    out, i = [], 0
    for t in times:
        while i + 1 < len(history) and history[i + 1][0] <= t:
            i += 1
        out.append(history[i][1])
    return out


def conflicts(plan: Plan, a: Home, b: Home) -> list[Finding]:
    """Two rules that send different commands to one relay within a minute."""
    hits: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for relay, cmds in _commands(a).items():
        for i, (t, value, e) in enumerate(cmds):
            for t2, value2, e2 in cmds[i + 1 :]:
                if t2 - t >= WINDOW:
                    break
                one, two = author(plan, e.cause), author(plan, e2.cause)
                if one != two and value != value2 and "toggle" not in (value, value2):
                    key = (relay, *sorted((one, two)))
                    if not hits[key] or t - hits[key][-1] >= WINDOW:
                        hits[key].append(t)
    out = []
    for (relay, one, two), times in hits.items():
        after = [t + 2 * WINDOW for t in times]
        order = sum(
            x != y for x, y in zip(_state_at(a.history[relay], after), _state_at(b.history[relay], after), strict=True)
        )
        days = len({a.local(t).date() for t in times})
        first = a.local(times[0])
        text = f"both switch {relay} at {first:%H:%M}, on {days} days, the first is {first:%Y-%m-%d}"
        text += f"; on {order} of them the order of the two commands decides whether it stays on" if order else ""
        data = {"relay": relay, "order": order}
        out.append(Finding("error" if order else "warning", "conflict", (one, two), text, days, first, data))
    return out


def order_changes(plan: Plan, start: dt.date, days: int) -> list[Finding]:
    """A pair "on" and "off" whose order is not the same in summer and in winter."""
    zone, out = ZoneInfo(plan.zone), []
    timed = [r for r in plan.rules if r.enabled and isinstance(r.trigger, At) and r.trigger.date is None]
    for a, b in combinations(timed, 2):
        ea, eb = effects(plan, a), effects(plan, b)
        relays = sorted({x for x, v in ea for y, w in eb if x == y and {v, w} == {"on", "off"}})
        if not relays or not a.trigger.days & b.trigger.days:
            continue
        before, after = [], []
        for i in range(days):
            day = start + dt.timedelta(days=i)
            ta, tb = moments(a.trigger, day, plan), moments(b.trigger, day, plan)
            if ta and tb:
                (before if ta[0] < tb[0] else after).append(day)
        if before and after:
            rare, usual = sorted((before, after), key=len)
            first, last = (a, b) if rare is before else (b, a)
            text = (
                f"on {len(usual)} days {last.name} comes before {first.name}, on {len(rare)} days "
                f"({rare[0]:%d.%m} to {rare[-1]:%d.%m}) it is the other way round, relay {', '.join(relays)}"
            )
            when = dt.datetime.combine(rare[0], dt.time(), zone)
            out.append(
                Finding(
                    "error",
                    "order",
                    (a.name, b.name),
                    text,
                    len(rare),
                    when,
                    {"relays": relays, "from": rare[0], "to": rare[-1]},
                )
            )
    return out


def _starts(plan: Plan, rule: Rule) -> set[str]:
    """Names of the rules that this rule can set off directly."""
    out = {a.target for a in rule.actions if a.kind == "run"}
    for a in rule.actions:
        if a.kind != "switch":
            continue
        for r in plan.rules:
            w = r.trigger
            if not r.enabled:
                continue
            if isinstance(w, When) and w.relay == a.target and a.value in ("toggle", "on" if w.on else "off"):
                out.add(r.name)
            if isinstance(w, Power) and w.relay == a.target:
                out.add(r.name)
    return out


def circles(plan: Plan) -> list[tuple[str, ...]]:
    """Closed ways in the graph "this rule can set off that rule"."""
    graph = {r.name: _starts(plan, r) for r in plan.rules if r.enabled}
    order = list(graph)
    found: list[tuple[str, ...]] = []

    def walk(first: str, way: tuple[str, ...]) -> None:
        for n in sorted(graph.get(way[-1], ()), key=order.index):
            if n == first:
                found.append(way)
            elif n not in way and order.index(n) > order.index(first) and len(way) < 12:
                walk(first, (*way, n))

    for name in order:
        walk(name, (name,))
    return found


def loops(plan: Plan, start: dt.date) -> list[Finding]:
    """Every circle is tried from every starting state of its relays: only one that never stops is an error."""
    out = []
    quiet = Plan(
        plan.place,
        plan.lat,
        plan.lon,
        plan.zone,
        plan.relays,
        [
            r if not isinstance(r.trigger, At | Every) else Rule(r.name, None, r.actions, r.line, r.enabled)
            for r in plan.rules
        ],
    )
    t0 = dt.datetime.combine(start, dt.time(12))
    for way in circles(plan):
        relays = sorted({x for n in way for x, _ in effects(plan, plan.rule(n))})[:6]
        endless = None
        for states in product((False, True), repeat=len(relays)):
            home = Home(quiet, t0, state=dict(zip(relays, states, strict=True))).play(t0, way[0])
            home.run(t0 + dt.timedelta(days=2))
            if any(e.kind == "loop" for e in home.log):
                endless = home
                break
        if endless:
            n = sum(e.kind == "switch" for e in endless.log)
            took = next(e.t for e in endless.log if e.kind == "loop") - endless.start
            text = f"the circle never stops: {' -> '.join((*way, way[0]))}; {n} switches in {took:.0f} s until the test stopped it"
            out.append(Finding("error", "loop", way, text, data={"switches": n, "seconds": took}))
        else:
            out.append(
                Finding(
                    "note", "loop", way, f"a circle in the text, but it stops by itself: {' -> '.join((*way, way[0]))}"
                )
            )
    return out


def twice(plan: Plan) -> list[Finding]:
    """The same trigger with the same actions under two names."""
    out = []
    for a, b in combinations([r for r in plan.rules if r.trigger and r.enabled], 2):
        if a.trigger == b.trigger and set(a.actions) == set(b.actions):
            flip = any(v == "toggle" for _, v in effects(plan, a))
            text = f"the same rule was added twice (lines {a.line} and {b.line})"
            text += ", two toggles cancel each other" if flip else ""
            out.append(Finding("error" if flip else "warning", "twice", (a.name, b.name), text))
    return out


def idle(plan: Plan, home: Home) -> list[Finding]:
    """Rules that never run and rules that run and change nothing."""
    fired: dict[str, int] = defaultdict(int)
    worked: set[str] = set()
    for e in home.log:
        if e.kind == "rule":
            fired[e.target] += 1
        elif e.kind in ("switch", "wait", "notify"):
            worked.update(e.cause)
    out = []
    for r in plan.rules:
        if r.trigger is None:
            continue
        if not r.enabled:
            out.append(Finding("warning", "never", (r.name,), "it is switched off in the application"))
        elif not fired[r.name]:
            if isinstance(r.trigger, When | Power):
                out.append(
                    Finding(
                        "note",
                        "never",
                        (r.name,),
                        f"no rule sets it off, it waits for somebody at the button of {r.trigger.relay}",
                    )
                )
            else:
                late = isinstance(r.trigger, At) and r.trigger.date is not None
                why = f"its date {r.trigger.date} is not in the tested time" if late else "its time never comes"
                out.append(Finding("warning", "never", (r.name,), why))
        elif r.name not in worked:
            text = f"it ran {fired[r.name]} times and never changed anything, the relay was in that state already"
            out.append(Finding("warning", "useless", (r.name,), text, fired[r.name]))
    return out


def _said_already(f: Finding, found: list[Finding]) -> bool:
    """A conflict inside a circle or at a changing order, and a useless double, are parts of the bigger finding."""
    for g in found:
        if f.kind == "conflict" and g.level == "error":
            if g.kind == "loop" and set(f.rules) <= set(g.rules):
                return True
            if g.kind == "order" and set(f.rules) == set(g.rules) and f.data["relay"] in g.data["relays"]:
                return True
        if f.kind == "useless" and g.kind == "twice" and set(f.rules) <= set(g.rules):
            return True
    return False


def check(plan: Plan, start: dt.date, days: int = 365) -> list[Finding]:
    """All findings for `days` days from `start`, the serious ones first."""
    t0 = dt.datetime.combine(start, dt.time())
    end = t0 + dt.timedelta(days=days)
    a, b = Home(plan, t0).run(end), Home(plan, t0, backwards=True).run(end)
    found = conflicts(plan, a, b) + order_changes(plan, start, days) + loops(plan, start) + twice(plan) + idle(plan, a)
    found = [f for f in found if not _said_already(f, found)]
    return sorted(found, key=lambda f: ("error", "warning", "note").index(f.level))


def summary(plan: Plan, found: list[Finding], days: int = 365) -> str:
    """The last line of a check: how many findings of every level."""
    n = {level: sum(f.level == level for f in found) for level in ("error", "warning", "note")}
    counts = ", ".join(f"{k} {level}{'' if k == 1 else 's'}" for level, k in n.items())
    return f"{len(plan.rules)} rules, {days} days: {counts}"
