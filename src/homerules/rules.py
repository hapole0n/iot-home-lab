"""The text file with rules: devices, scenes and rules, one per line.

    place  Lublin 51.2465 22.5684 Europe/Warsaw
    relay  porch  load 9 W  after-cut last  gap 1 s
    relay  washer load 2000 W 20m, 150 W 60m, 2 W
    scene  "Good night"                                  -> porch off, hall off
    rule   "Evening light" at sunset+0:30                -> porch on
    rule   "Night"         at 22:00 mon-fri              -> run "Good night"
    rule   "Loop"          every 10m from 18:00 to 20:00 -> hall toggle
    rule   "One timer"     once 2026-12-01 06:33         -> hall off
    rule   "Stairs"        when hall on                  -> stairs on, stairs off after 5m
    rule   "Washer ready"  when washer below 5 W for 3m  -> notify "ready"

Before the arrow a rule may also say `disabled` or `since 2026-11-30 15:36` (the moment when somebody added it).
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
EVERY_DAY = frozenset(range(7))


class RuleError(ValueError):
    """A line that cannot be understood, with its number."""


@dataclass(frozen=True)
class At:
    """A time of the day, or sunrise and sunset with an offset in minutes, on some days of the week or once."""

    base: str  # "clock", "sunrise", "sunset"
    minutes: int
    days: frozenset[int] = EVERY_DAY
    date: dt.date | None = None

    def __str__(self) -> str:
        if self.base == "clock":
            text = f"{self.minutes // 60:02d}:{self.minutes % 60:02d}"
        else:
            sign, m = "+" if self.minutes >= 0 else "-", abs(self.minutes)
            text = self.base + (f"{sign}{m // 60}:{m % 60:02d}" if m else "")
        return f"once {self.date} {text}" if self.date else f"at {text}" + _days(self.days)


@dataclass(frozen=True)
class Every:
    period: int  # seconds
    start: int  # minutes of the day
    end: int
    days: frozenset[int] = EVERY_DAY

    def __str__(self) -> str:
        return f"every {_span(self.period)} from {_hm(self.start)} to {_hm(self.end)}" + _days(self.days)


@dataclass(frozen=True)
class When:
    """A relay was switched on or off and stayed so for `hold` seconds."""

    relay: str
    on: bool
    hold: int = 0

    def __str__(self) -> str:
        return f"when {self.relay} {'on' if self.on else 'off'}" + (f" for {_span(self.hold)}" if self.hold else "")


@dataclass(frozen=True)
class Power:
    """The power of a relay with a meter crosses a limit and stays there for `hold` seconds."""

    relay: str
    below: bool
    watts: float
    hold: int = 0

    def __str__(self) -> str:
        text = f"when {self.relay} {'below' if self.below else 'above'} {self.watts:g} W"
        return text + (f" for {_span(self.hold)}" if self.hold else "")


@dataclass(frozen=True)
class Action:
    kind: str  # "switch", "run", "notify"
    target: str
    value: str = ""  # "on", "off", "toggle"
    delay: int = 0

    def __str__(self) -> str:
        text = f"{self.target} {self.value}" if self.kind == "switch" else f'{self.kind} "{self.target}"'
        return text + (f" after {_span(self.delay)}" if self.delay else "")


@dataclass(frozen=True)
class Rule:
    name: str
    trigger: At | Every | When | Power | None  # None: a scene that starts only by hand or from a rule
    actions: tuple[Action, ...]
    line: int = 0
    enabled: bool = True
    since: dt.datetime | None = None

    def __str__(self) -> str:
        return f"{self.trigger or 'by hand'} -> {', '.join(map(str, self.actions))}"


@dataclass(frozen=True)
class Relay:
    name: str
    load: tuple[tuple[float, int | None], ...] = ((0.0, None),)  # (watts, seconds), the last step has no end
    after_cut: str = "last"  # "off", "on" or "last"
    gap: float = 1.0  # seconds between two switches


@dataclass
class Plan:
    place: str = "Lublin"
    lat: float = 51.2465
    lon: float = 22.5684
    zone: str = "Europe/Warsaw"
    relays: dict[str, Relay] = field(default_factory=dict)
    rules: list[Rule] = field(default_factory=list)

    def rule(self, name: str) -> Rule:
        return next(r for r in self.rules if r.name == name)


def _hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _span(s: float) -> str:
    return f"{s / 3600:g}h" if s >= 3600 and s % 1800 == 0 else f"{s / 60:g}m" if s >= 60 and s % 30 == 0 else f"{s:g}s"


def _days(d: frozenset[int]) -> str:
    return "" if d == EVERY_DAY else " " + ",".join(DAYS[i] for i in sorted(d))


def _seconds(text: str) -> int:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(s|m|h)", text)
    if not m:
        raise ValueError(f"no length of time: {text}")
    return round(float(m[1]) * {"s": 1, "m": 60, "h": 3600}[m[2]])


def _clock(text: str) -> int:
    m = re.fullmatch(r"(\d{1,2}):(\d\d)", text)
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise ValueError(f"no time of the day: {text}")
    return int(m[1]) * 60 + int(m[2])


def _weekdays(text: str) -> frozenset[int]:
    if text in ("", "daily"):
        return EVERY_DAY
    out: set[int] = set()
    for part in text.split(","):
        a, _, b = part.partition("-")
        if a not in DAYS or (b and b not in DAYS):
            raise ValueError(f"no day of the week: {part}")
        i, j = DAYS.index(a), DAYS.index(b or a)
        out |= {k % 7 for k in range(i, (j if j >= i else j + 7) + 1)}
    return frozenset(out)


def _trigger(text: str) -> At | Every | When | Power:
    text = " ".join(text.split())
    if m := re.fullmatch(r"at (sunrise|sunset)(?:([+-])(\d{1,2}:\d\d))?(?: ([\w,-]+))?", text):
        return At(m[1], (_clock(m[3]) if m[3] else 0) * (-1 if m[2] == "-" else 1), _weekdays(m[4] or ""))
    if m := re.fullmatch(r"at ([\d:]+)(?: ([\w,-]+))?", text):
        return At("clock", _clock(m[1]), _weekdays(m[2] or ""))
    if m := re.fullmatch(r"once (\d{4}-\d\d-\d\d) ([\d:]+)", text):
        return At("clock", _clock(m[2]), date=dt.date.fromisoformat(m[1]))
    if m := re.fullmatch(r"every (\S+) from ([\d:]+) to ([\d:]+)(?: ([\w,-]+))?", text):
        period, a, b = _seconds(m[1]), _clock(m[2]), _clock(m[3])
        if b <= a or not period:
            raise ValueError("a loop needs a period and has to end after it starts, on the same day")
        return Every(period, a, b, _weekdays(m[4] or ""))
    if m := re.fullmatch(r"when (\S+) (on|off)(?: for (\S+))?", text):
        return When(m[1], m[2] == "on", _seconds(m[3]) if m[3] else 0)
    if m := re.fullmatch(r"when (\S+) (below|above) ([\d.]+) W(?: for (\S+))?", text):
        return Power(m[1], m[2] == "below", float(m[3]), _seconds(m[4]) if m[4] else 0)
    raise ValueError(f"no trigger: {text or 'empty'}")


def _action(text: str) -> Action:
    text = text.strip()
    if m := re.fullmatch(r'(run|notify) "([^"]+)"(?: after (\S+))?', text):
        return Action(m[1], m[2], delay=_seconds(m[3]) if m[3] else 0)
    if m := re.fullmatch(r"(\S+) (on|off|toggle)(?: after (\S+))?", text):
        return Action("switch", m[1], m[2], _seconds(m[3]) if m[3] else 0)
    raise ValueError(f"no action: {text or 'empty'}")


def _relay(text: str) -> Relay:
    name, _, rest = text.partition(" ")
    load: list[tuple[float, int | None]] = []
    if m := re.search(r"load ((?:[\d.]+ W(?: [\d.]+[smh])?(?:, )?)+)", rest):
        for step in m[1].strip().rstrip(",").split(", "):
            w = step.split()
            load.append((float(w[0]), _seconds(w[2]) if len(w) > 2 else None))
        rest = rest.replace(m[0], "")
        if load[-1][1] is not None or any(s is None for _, s in load[:-1]):
            raise ValueError("every step of a load but the last one needs a length")
    cut, gap = "last", 1.0
    if m := re.search(r"after-cut (on|off|last)", rest):
        cut, rest = m[1], rest.replace(m[0], "")
    if m := re.search(r"gap ([\d.]+) s\b", rest):
        gap, rest = float(m[1]), rest.replace(m[0], "")
    if rest.strip() or not name:
        raise ValueError(f"unknown words: {rest.strip() or text}")
    return Relay(name, tuple(load) or ((0.0, None),), cut, gap)


def _split(text: str) -> list[str]:
    return re.findall(r'(?:[^,"]|"[^"]*")+', text)


def parse(text: str) -> Plan:
    """Reads a plan. A mistake raises RuleError with the number of the line."""
    plan = Plan()
    names: set[str] = set()
    for no, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r'#(?=(?:[^"]*"[^"]*")*[^"]*$).*', "", raw).strip()
        if not line or line.startswith("#"):
            continue
        word, _, rest = line.partition(" ")
        rest = rest.strip()
        try:
            if word == "place":
                plan.place, lat, lon, plan.zone = rest.split()
                plan.lat, plan.lon = float(lat), float(lon)
            elif word == "relay":
                relay = _relay(rest)
                if relay.name in plan.relays:
                    raise ValueError(f"relay {relay.name} exists already")
                plan.relays[relay.name] = relay
            elif word in ("rule", "scene"):
                m = re.fullmatch(r'"([^"]+)"\s*(.*?)\s*->\s*(.+)', rest)
                if not m:
                    raise ValueError(f'expected {word} "name" ... -> actions')
                name, head, tail = m.groups()
                if name in names:
                    raise ValueError(f"the name {name} is used twice")
                names.add(name)
                since, enabled = None, True
                if s := re.search(r"\s*\bsince (\d{4}-\d\d-\d\d \d\d:\d\d(?::\d\d)?)", head):
                    since, head = dt.datetime.fromisoformat(s[1]), head.replace(s[0], "")
                if re.search(r"\bdisabled\b", head):
                    enabled, head = False, re.sub(r"\s*\bdisabled\b", "", head)
                if word == "scene" and head.strip():
                    raise ValueError("a scene has no trigger, use rule")
                trigger = _trigger(head) if word == "rule" else None
                plan.rules.append(Rule(name, trigger, tuple(map(_action, _split(tail))), no, enabled, since))
            else:
                raise ValueError(f"unknown word {word}")
        except ValueError as e:
            raise RuleError(f"line {no}: {e}") from None
    for r in plan.rules:
        used = [a.target for a in r.actions if a.kind == "switch"]
        if isinstance(r.trigger, When | Power):
            used.append(r.trigger.relay)
        for u in used:
            if u not in plan.relays:
                raise RuleError(f"line {r.line}: there is no relay {u}")
        for a in r.actions:
            if a.kind == "run" and a.target not in names:
                raise RuleError(f"line {r.line}: there is no scene {a.target}")
    return plan


def load(path: str | Path) -> Plan:
    return parse(Path(path).read_text(encoding="utf-8"))
