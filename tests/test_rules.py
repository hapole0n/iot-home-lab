import datetime as dt

import pytest

from homerules.rules import Action, At, Every, Power, RuleError, When, parse

HEAD = "relay a load 9 W after-cut off gap 2 s\nrelay w load 2000 W 20m, 150 W 1h, 2 W\n"


def one(line):
    return parse(HEAD + line).rules[0]


def test_triggers():
    assert one('rule "x" at 22:00 mon-fri -> a off').trigger == At("clock", 1320, frozenset(range(5)))
    assert one('rule "x" at sunset-0:30 fri-mon -> a on').trigger == At("sunset", -30, frozenset({4, 5, 6, 0}))
    assert one('rule "x" every 10m from 18:00 to 20:00 -> a toggle').trigger == Every(600, 1080, 1200)
    assert one('rule "x" when a on for 90s -> a off').trigger == When("a", True, 90)
    assert one('rule "x" when w below 5 W for 3m -> notify "ready"').trigger == Power("w", True, 5.0, 180)
    assert one('rule "x" once 2026-12-01 06:33 -> a off').trigger.date == dt.date(2026, 12, 1)


def test_actions_and_flags():
    r = one('rule "x" at 22:00 disabled since 2026-11-30 15:36 -> a on, a off after 5m, notify "one, two"  # note')
    assert r.actions == (Action("switch", "a", "on"), Action("switch", "a", "off", 300), Action("notify", "one, two"))
    assert not r.enabled and r.since == dt.datetime(2026, 11, 30, 15, 36)


def test_relays():
    p = parse(HEAD)
    assert p.relays["a"].after_cut == "off" and p.relays["a"].gap == 2
    assert p.relays["w"].load == ((2000.0, 1200), (150.0, 3600), (2.0, None))


@pytest.mark.parametrize(
    "line, why",
    [
        ('rule "x" at 25:00 -> a on', "no time of the day"),
        ('rule "x" at 22:00 xyz -> a on', "no day of the week"),
        ('rule "x" at 22:00 -> b on', "no relay b"),
        ('rule "x" at 22:00 -> run "nothing"', "no scene nothing"),
        ('rule "x" at 22:00 -> a maybe', "no action"),
        ('rule "x" at 22:00 a on', "expected rule"),
        ("lamp a", "unknown word"),
        ('scene "x" at 22:00 -> a on', "no trigger"),
        ('rule "x" every 5m from 20:00 to 18:00 -> a on', "after it starts"),
        ("relay a", "exists already"),
        ("relay b colour red", "unknown words"),
    ],
)
def test_a_mistake_names_the_line(line, why):
    with pytest.raises(RuleError, match=rf"line 3: .*{why}"):
        parse(HEAD + line)


def test_a_comment_may_have_one_quotation_mark():
    assert parse('# a pipe of 5" in the garden\n').rules == []


def test_a_rule_can_be_written_back():
    for line in (
        "at 22:00 mon,tue -> a off",
        "at sunset+0:30 -> a on, a off after 5m",
        'when w below 5 W for 3m -> notify "x"',
        "every 10m from 18:00 to 20:00 -> a toggle",
        'when a off for 1.5h -> run "x"',
    ):
        first = one(f'rule "x" {line}')
        assert one(f'rule "x" {first}').trigger == first.trigger
        assert one(f'rule "x" {first}').actions == first.actions
