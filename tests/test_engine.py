import datetime as dt

import pytest

from homerules.engine import Home, energy, moments, spans
from homerules.rules import parse

D = dt.datetime


def life(text, start, end, relays="relay a load 100 W gap 1 s\nrelay b gap 1 s\n", **kw):
    return Home(parse(relays + text), start, **kw).run(end)


def switches(home, relay="a"):
    return [(home.local(t).strftime("%d %H:%M:%S"), on) for t, on in home.history[relay][1:]]


def test_days_of_the_week():
    h = life('rule "x" at 08:00 mon-fri -> a toggle', D(2027, 3, 1), D(2027, 3, 8))  # Monday to Sunday
    assert [s[0] for s in switches(h)] == [f"0{d} 08:00:00" for d in range(1, 6)]


def test_delay_and_loop():
    h = life('rule "x" every 10m from 18:00 to 19:00 -> a on, a off after 4m', D(2027, 3, 1), D(2027, 3, 2))
    assert len(switches(h)) == 14 and switches(h)[:2] == [("01 18:00:00", True), ("01 18:04:00", False)]
    assert energy(h.plan.relays["a"], h.history["a"], h.now) == pytest.approx(0.1 * 7 * 4 / 60)


def test_night_when_an_hour_is_missing():
    """28 March 2027: 02:00 to 03:00 does not exist in Poland. The rule runs once, at 03:30."""
    h = life('rule "x" at 02:30 -> a toggle', D(2027, 3, 27), D(2027, 3, 30))
    assert [s[0] for s in switches(h)] == ["27 02:30:00", "28 03:30:00", "29 02:30:00"]


def test_night_when_an_hour_comes_twice():
    h = life('rule "x" at 02:30 -> a toggle', D(2027, 10, 30), D(2027, 11, 2))
    assert [s[0] for s in switches(h)] == ["30 02:30:00", "31 02:30:00", "01 02:30:00"]
    assert h.history["a"][2][0] - h.history["a"][1][0] == 86400
    assert h.history["a"][3][0] - h.history["a"][2][0] == 90000


def test_loop_over_the_missing_hour_keeps_its_period():
    p = parse('relay a\nrule "x" every 30m from 01:00 to 04:00 -> a toggle')
    t = moments(p.rules[0].trigger, dt.date(2027, 3, 28), p)
    assert len(t) == 5 and {b - a for a, b in zip(t, t[1:], strict=False)} == {1800}


def test_sunset_moves_with_the_day():
    h = life('rule "x" at sunset+0:30 -> a on, a off after 1m', D(2027, 6, 1), D(2027, 6, 11))
    on = [t % 86400 for t, v in h.history["a"][1:] if v]
    assert len(on) == 10 and on == sorted(on)


def test_the_gap_makes_two_commands_of_one_second_visible():
    text = 'rule "in" at 22:00 -> a on\nrule "out" at 22:00 -> a off'
    h = life(text, D(2027, 3, 1), D(2027, 3, 2))
    assert switches(h) == [("01 22:00:00", True), ("01 22:00:01", False)]
    assert switches(life(text, D(2027, 3, 1), D(2027, 3, 2), backwards=True)) == [("01 22:00:00", True)]


def test_state_rule_with_a_waiting_time_starts_again():
    h = life('rule "x" when a on for 3m -> a off', D(2027, 3, 1, 12), D(2027, 3, 1, 13))
    h = Home(h.plan, D(2027, 3, 1, 12)).press(D(2027, 3, 1, 12, 0), "a", "on").press(D(2027, 3, 1, 12, 2), "a", "off")
    h.press(D(2027, 3, 1, 12, 2, 30), "a", "on").run(D(2027, 3, 1, 13))
    assert switches(h)[-1] == ("01 12:05:30", False)


def test_switching_on_what_is_on_starts_no_scene():
    h = Home(parse('relay a\nrelay b\nrule "x" when a on -> b toggle'), D(2027, 3, 1))
    for m in range(5):
        h.press(D(2027, 3, 1, 12, m), "a", "on")
    assert len(switches(h.run(D(2027, 3, 2)), "b")) == 1


def test_washing_machine():
    text = 'relay w load 2000 W 20m, 150 W 70m, 2 W\nrule "x" when w below 5 W for 3m -> notify "ready"'
    h = Home(parse(text), D(2027, 3, 1)).press(D(2027, 3, 1, 10), "w", "on").run(D(2027, 3, 1, 13))
    assert [h.local(e.t).strftime("%H:%M") for e in h.log if e.kind == "notify"] == ["11:33"]
    kwh = 2 * 20 / 60 + 0.15 * 70 / 60 + 0.002 * 1.5
    assert energy(h.plan.relays["w"], h.history["w"], h.now) == pytest.approx(kwh)


@pytest.mark.parametrize("memory, after", [("off", False), ("on", True), ("last", True)])
def test_power_cut(memory, after):
    h = Home(parse(f"relay a after-cut {memory}"), D(2027, 3, 1), state={"a": True}).cut(D(2027, 3, 1, 10), 600)
    assert h.run(D(2027, 3, 1, 10, 5)).state["a"] is False
    assert h.run(D(2027, 3, 1, 11)).state["a"] is after


def test_a_command_during_the_cut_is_lost():
    h = Home(parse('relay a\nrule "x" at 22:00 -> a off'), D(2027, 3, 1), state={"a": True}).cut(
        D(2027, 3, 1, 21, 55), 600
    )
    h.run(D(2027, 3, 1, 23))
    assert h.state["a"] and any(e.kind == "lost" for e in h.log)


def test_scene_that_starts_a_scene():
    h = life(
        'scene "one" -> run "two"\nscene "two" -> a on\nrule "x" at 10:00 -> run "one"', D(2027, 3, 1), D(2027, 3, 2)
    )
    assert [e.cause for e in h.log if e.kind == "switch"] == [("x", "one", "two")]


def test_spans_reach_to_the_end():
    assert spans([(0, False), (10, True), (15, False), (20, True)], 30) == [(10, 15), (20, 30)]


def test_running_in_pieces_gives_the_same_log():
    text = 'rule "x" at sunset -> a on\nrule "y" at 23:00 -> a off\nrule "z" when a on for 1h -> b toggle'
    whole = life(text, D(2027, 3, 1), D(2027, 4, 1))
    parts = Home(whole.plan, D(2027, 3, 1))
    for d in range(1, 32):
        parts.run(D(2027, 3, d, 17))
    assert parts.run(D(2027, 4, 1)).log == whole.log
