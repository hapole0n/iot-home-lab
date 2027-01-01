"""A virtual home: relays, a power meter, scenes and a clock that jumps from event to event.

What a real application leaves open is fixed here and written down: rules of the same second run in the order of the file
(or backwards with `backwards=True`, the checker compares both), a command that comes too soon after the last switch waits
until the gap of the relay is over, commands sent during a power cut are lost.
"""

from __future__ import annotations

import datetime as dt
import heapq
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from zoneinfo import ZoneInfo

from . import sun
from .rules import Action, At, Every, Plan, Power, Relay, Rule, When

CHAIN_LIMIT = 40  # a chain of rules that is longer than this has no end


@dataclass(frozen=True)
class Entry:
    """One line of the log. `cause` is the chain of rules, ("by hand",) for a person at the button."""

    t: float  # seconds since 1970, UTC
    kind: str  # "rule", "switch", "same", "wait", "notify", "lost", "cut", "back", "loop"
    target: str
    value: str
    cause: tuple[str, ...]


@lru_cache(maxsize=20000)
def _sun(day: dt.date, lat: float, lon: float, rising: bool) -> float | None:
    e = sun.event(day, lat, lon, rising)
    return e.timestamp() if e else None


def to_utc(day: dt.date, minutes: int, zone: ZoneInfo) -> float:
    """Clock time to UTC. 02:30 in the night when the clocks go forward becomes 03:30, a time that comes twice runs once."""
    local = dt.datetime.combine(day, dt.time(minutes // 60, minutes % 60), zone)
    return local.timestamp()


def moments(trigger: At | Every, day: dt.date, plan: Plan) -> list[float]:
    """All moments of a time trigger on a local day, in UTC seconds."""
    zone = ZoneInfo(plan.zone)
    if isinstance(trigger, Every):
        if day.weekday() not in trigger.days:
            return []
        t, end = to_utc(day, trigger.start, zone), to_utc(day, trigger.end, zone)
        return [t + i * trigger.period for i in range(int((end - t) // trigger.period) + 1)] if end >= t else []
    if trigger.date is not None and day != trigger.date or day.weekday() not in trigger.days:
        return []
    if trigger.base == "clock":
        return [to_utc(day, trigger.minutes, zone)]
    t0 = _sun(day, plan.lat, plan.lon, trigger.base == "sunrise")
    return [] if t0 is None else [t0 + trigger.minutes * 60]


class Home:
    """`Home(plan, start).run(until)`; times are local datetimes without a zone or UTC seconds."""

    def __init__(
        self, plan: Plan, start: dt.datetime | float, backwards: bool = False, state: dict[str, bool] | None = None
    ):
        self.plan, self.zone, self.backwards = plan, ZoneInfo(plan.zone), backwards
        self.start = self.now = self.seconds(start)
        self.state = {r: False for r in plan.relays} | (state or {})
        self.online = True
        self.log: list[Entry] = []
        self.history: dict[str, list[tuple[float, bool]]] = {r: [(self.start, v)] for r, v in self.state.items()}
        self._last = dict.fromkeys(plan.relays, float("-inf"))
        self._token = dict.fromkeys(plan.relays, 0)  # grows with every switch, so that waiting checks know they are old
        self._watts = {n: r.load[0][0] if self.state[n] else 0.0 for n, r in plan.relays.items()}
        self._crossing: dict[str, int] = {}
        self._queue: list[tuple[float, int, int, Callable[[], None]]] = []
        self._count = 0
        self._next_day = self.local(self.start).date()
        self._before_cut: dict[str, bool] = {}
        self.names = {r.name for r in plan.rules}

    # clock
    def seconds(self, t: dt.datetime | float) -> float:
        return t.replace(tzinfo=self.zone).timestamp() if isinstance(t, dt.datetime) else float(t)

    def local(self, t: float) -> dt.datetime:
        return dt.datetime.fromtimestamp(t, self.zone)

    def _put(self, t: float, what: Callable[[], None], rank: int = 1_000_000) -> None:
        self._count += 1
        heapq.heappush(self._queue, (t, rank, self._count, what))

    def _plan_day(self) -> None:
        for i, r in enumerate(self.plan.rules):
            if r.enabled and isinstance(r.trigger, At | Every):
                for t in moments(r.trigger, self._next_day, self.plan):
                    if t >= self.start and self._active(r, t):
                        self._put(t, lambda r=r: self._fire(r, ()), -i if self.backwards else i)
        self._next_day += dt.timedelta(days=1)

    def run(self, until: dt.datetime | float) -> Home:
        end = self.seconds(until)
        while True:
            # two days ahead: an offset can move an event of tomorrow to today
            while to_utc(self._next_day, 0, self.zone) - 86400 <= (self._queue[0][0] if self._queue else end):
                if to_utc(self._next_day, 0, self.zone) - 86400 > end:
                    break
                self._plan_day()
            if not self._queue or self._queue[0][0] > end:
                break
            t, _, _, what = heapq.heappop(self._queue)
            self.now = max(self.now, t)
            what()
        self.now = end
        return self

    # a person and the power company
    def press(self, t: dt.datetime | float, relay: str, value: str) -> Home:
        """Somebody presses the button of a relay, on the housing or in the application."""
        self._put(self.seconds(t), lambda: self._switch(relay, value, ("by hand",)))
        return self

    def play(self, t: dt.datetime | float, scene: str) -> Home:
        self._put(self.seconds(t), lambda: self._fire(self.plan.rule(scene), ("by hand",)))
        return self

    def cut(self, t: dt.datetime | float, seconds: float) -> Home:
        """No mains for some time: everything is off, commands are lost, then every relay follows its `after-cut`."""
        t0 = self.seconds(t)
        self._put(t0, self._cut)
        self._put(t0 + seconds, self._back)
        return self

    def _cut(self) -> None:
        self._before_cut = dict(self.state)
        self._note("cut", "home", "", ())
        for r in self.plan.relays:
            self._set(r, False, ("power cut",), "cut")
        self.online = False

    def _back(self) -> None:
        self.online = True
        self._note("back", "home", "", ())
        for r in self.plan.relays.values():
            if r.after_cut == "on" or (r.after_cut == "last" and self._before_cut.get(r.name)):
                self._set(r.name, True, ("power is back",), "switch")

    # rules
    def _active(self, r: Rule, t: float) -> bool:
        return r.enabled and (r.since is None or t >= self.seconds(r.since))

    def _note(self, kind: str, target: str, value: str, cause: tuple[str, ...]) -> None:
        self.log.append(Entry(self.now, kind, target, value, cause))

    def _fire(self, r: Rule, cause: tuple[str, ...]) -> None:
        cause = (*cause, r.name)
        if len(cause) > CHAIN_LIMIT:
            self._note("loop", r.name, "", cause)
            return
        self._note("rule", r.name, "", cause)
        for a in r.actions:
            if a.delay:
                self._put(self.now + a.delay, lambda a=a: self._act(a, cause))
            else:
                self._act(a, cause)

    def _act(self, a: Action, cause: tuple[str, ...]) -> None:
        if a.kind == "switch":
            self._switch(a.target, a.value, cause)
        elif a.kind == "notify":
            self._note("notify", a.target, "", cause)
        else:
            self._fire(self.plan.rule(a.target), cause)

    def _switch(self, relay: str, value: str, cause: tuple[str, ...]) -> None:
        if not self.online:
            self._note("lost", relay, value, cause)
            return
        ready = self._last[relay] + self.plan.relays[relay].gap
        new = not self.state[relay] if value == "toggle" else value == "on"
        if new != self.state[relay] and self.now < ready:
            self._note("wait", relay, value, cause)
            self._put(ready, lambda: self._switch(relay, value, cause))
        elif new == self.state[relay]:
            self._note("same", relay, "on" if new else "off", cause)
        else:
            self._set(relay, new, cause, "switch")

    def _set(self, relay: str, on: bool, cause: tuple[str, ...], kind: str) -> None:
        if self.state[relay] == on:
            return
        self.state[relay] = on
        self._last[relay] = self.now
        self._token[relay] += 1
        self.history[relay].append((self.now, on))
        self._note(kind, relay, "on" if on else "off", cause)
        token = self._token[relay]
        for r in self.plan.rules:
            w = r.trigger
            if isinstance(w, When) and w.relay == relay and w.on == on and self._active(r, self.now):
                if w.hold:
                    self._put(self.now + w.hold, lambda r=r: self._token[relay] == token and self._fire(r, cause))
                else:
                    self._put(self.now, lambda r=r: self._fire(r, cause))
        self._load(relay, token, 0 if on else None, cause)

    # power meter
    def _load(self, relay: str, token: int, step: int | None, cause: tuple[str, ...]) -> None:
        if self._token[relay] != token:
            return
        load = self.plan.relays[relay].load
        old, new = self._watts[relay], 0.0 if step is None else load[step][0]
        self._watts[relay] = new
        if step is not None and load[step][1] is not None:
            self._put(self.now + load[step][1], lambda: self._load(relay, token, step + 1, cause))
        for r in self.plan.rules:
            p = r.trigger
            if not isinstance(p, Power) or p.relay != relay:
                continue
            was, is_ = ((v < p.watts) if p.below else (v > p.watts) for v in (old, new))
            if was == is_:
                continue
            self._crossing[r.name] = mark = self._crossing.get(r.name, 0) + 1
            if is_ and self._active(r, self.now):
                self._put(
                    self.now + p.hold, lambda r=r, mark=mark: self._crossing[r.name] == mark and self._fire(r, cause)
                )


def spans(history: list[tuple[float, bool]], end: float) -> list[tuple[float, float]]:
    """Times when a relay was on, as (from, to)."""
    out = []
    for i, (t, on) in enumerate(history):
        stop = history[i + 1][0] if i + 1 < len(history) else end
        if on and stop > t:
            out.append((t, stop))
    return out


def energy(relay: Relay, history: list[tuple[float, bool]], end: float) -> float:
    """Energy in kWh, from the load written in the plan."""
    joule = 0.0
    for a, b in spans(history, end):
        left = b - a
        for watts, length in relay.load:
            part = left if length is None else min(left, length)
            joule += watts * part
            left -= part
    return joule / 3.6e6


def different(a: list[tuple[float, bool]], b: list[tuple[float, bool]], start: float, end: float) -> float:
    """Seconds between start and end in which two histories of one relay do not agree."""

    def at(h: list[tuple[float, bool]], t: float) -> bool:
        value = h[0][1]
        for when, on in h:
            if when > t:
                break
            value = on
        return value

    marks = sorted({start, end, *(t for t, _ in (*a, *b) if start < t < end)})
    return sum(y - x for x, y in zip(marks, marks[1:], strict=False) if at(a, x) != at(b, x))
