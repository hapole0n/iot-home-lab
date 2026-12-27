import datetime as dt
from pathlib import Path

import pytest

from homerules import check, load
from homerules.check import circles
from homerules.classlog import compare, read_log, replay
from homerules.cli import main
from homerules.engine import Home
from homerules.powercut import table
from homerules.rules import parse

ROOT = Path(__file__).parent.parent
DAY = dt.date(2027, 1, 1)
AB = "relay a\nrelay b\nrelay c\n"


def kinds(text, days=30, start=DAY):
    return [(f.level, f.kind, set(f.rules)) for f in check(parse(AB + text), start, days)]


def test_conflict_in_the_same_minute():
    f = check(parse(AB + 'rule "in" at 22:00 -> a on\nrule "out" at 22:00 -> a off'), DAY, 30)[0]
    assert (f.level, f.kind, f.days, f.data["order"]) == ("error", "conflict", 30, 30)


def test_conflict_hidden_in_a_scene_names_the_rule():
    found = kinds('scene "night" -> a off\nrule "in" at 22:00 -> a on\nrule "bed" at 22:00 -> run "night"')
    assert ("error", "conflict", {"in", "bed"}) in found


def test_conflict_hidden_in_a_scene_of_a_scene():
    text = 'scene "all" -> a off, b off\nscene "night" -> run "all"\n'
    found = kinds(text + 'rule "in" at 22:00 -> a on\nrule "bed" at 22:00 -> run "night"')
    assert ("error", "conflict", {"in", "bed"}) in found


def test_no_conflict_on_different_days_relays_or_with_the_same_value():
    assert kinds('rule "in" at 22:00 mon-fri -> a on\nrule "out" at 22:00 sat,sun -> a off') == []
    assert not [
        k for k in kinds('rule "in" at 22:00 -> a on\nrule "out" at 22:00 -> a off after 2m') if k[1] == "conflict"
    ]


def test_order_changes_in_june_only():
    text = 'rule "dusk" at sunset+1:15 -> a on\nrule "night" at 22:00 -> a off'
    f = next(f for f in check(parse(AB + text), DAY) if f.kind == "order")
    assert f.data["from"].month == 6 and f.data["to"].month == 7 and 20 < f.days < 35
    assert not [k for k in kinds(text, 90) if k[1] == "order"]
    assert [k[1] for k in kinds(text, 365)] == [
        "order"
    ]  # the few days when both meet at 22:00 are not a second finding


def test_endless_loop_and_a_circle_that_stops():
    endless = 'rule "saver" when a on for 3m -> a off\nrule "never dark" when a off -> a on after 10s'
    assert ("error", "loop", {"saver", "never dark"}) in kinds(endless)
    calm = 'rule "one" when a on -> b on\nrule "two" when b on -> a on'
    assert ("note", "loop", {"one", "two"}) in kinds(calm)
    assert [k[1] for k in kinds(endless) if k[0] != "note"] == ["loop"]
    assert circles(parse(AB + 'rule "one" when a on -> b on\nrule "two" when b off -> a on')) == []


def test_scene_that_runs_itself():
    assert ("error", "loop", {"s"}) in kinds('scene "s" -> run "s"')


def test_added_twice():
    assert ("warning", "twice", {"one", "two"}) in kinds('rule "one" at 7:00 -> a on\nrule "two" at 07:00 -> a on')
    assert ("error", "twice", {"one", "two"}) in kinds(
        'rule "one" at 7:00 -> a toggle\nrule "two" at 07:00 -> a toggle'
    )


def test_never_and_useless():
    found = kinds(
        'rule "old" once 2020-01-01 10:00 -> a on\nrule "grey" at 10:00 disabled -> a on\n'
        'rule "real" at 10:00 -> b on, b off after 1h\nrule "late" at 10:05 -> b on\nrule "hand" when c on -> a on'
    )
    assert ("warning", "never", {"old"}) in found and ("warning", "never", {"grey"}) in found
    assert ("warning", "useless", {"late"}) in found and ("note", "never", {"hand"}) in found
    assert not any("real" in f[2] for f in found)


def test_the_examples():
    bad = check(load(ROOT / "examples/evening.rules"), DAY)
    assert [f.kind for f in bad if f.level == "error"] == ["conflict", "order", "loop"]
    assert [f.kind for f in bad if f.level == "warning"] == ["twice", "never"]
    assert not [f for f in check(load(ROOT / "examples/evening-fixed.rules"), DAY) if f.level != "note"]


def test_rules_of_the_laboratory():
    found = {(f.kind, *f.rules) for f in check(load(ROOT / "examples/class.rules"), dt.date(2026, 12, 1))}
    assert found == {("useless", "Schedule 15:12"), ("useless", "Power double off"), ("never", "Timer 15 h 17 min")}


def test_log_of_the_laboratory():
    log = read_log(ROOT / "data/scene_log.csv")
    r = compare(replay(load(ROOT / "examples/class.rules"), log), log)
    assert len(r["both"]) == 9 and r["only_class"] == []
    assert r["only_engine"] == [("15:36:40", "Notification"), ("15:36:49", "Notification")]


def test_scenes_of_the_laboratory():
    """The four buttons, and the two screenshots of 15:39 before and after "Power double off"."""
    t = dt.datetime(2026, 11, 30, 15, 39)
    home = Home(load(ROOT / "examples/class.rules"), t).play(t, "L1_On").play(t + dt.timedelta(seconds=5), "L2_ON")
    assert home.run(t + dt.timedelta(seconds=10)).state == {"powr2": False, "ch1": True, "ch2": True}
    home.press(t + dt.timedelta(seconds=20), "powr2", "on").run(t + dt.timedelta(seconds=30))
    assert home.state == {"powr2": True, "ch1": False, "ch2": False}


def test_first_evening_after_the_laboratory():
    """With the rules of the class the relay goes off at sunset and on at sunrise, 15:12 changes nothing."""
    home = Home(load(ROOT / "examples/class.rules"), dt.datetime(2026, 12, 1), state={"powr2": True})
    home.run(dt.datetime(2026, 12, 3))
    assert [(home.local(t).strftime("%d %H:%M"), on) for t, on in home.history["powr2"][1:]] == [
        ("01 15:25", False),
        ("02 07:13", True),
        ("02 15:24", False),
    ]


def test_power_cut_table():
    t = table(
        parse(AB + 'rule "in" at 18:00 -> a on\nrule "out" at 22:00 -> a off'), "a", 2027, step=6
    )  # 0:55, 6:55, 12:55, 18:55
    assert t["last"]["mean_h"] == 0 and t["off"]["wrong_cuts"] == 12
    assert t["off"]["worst_h"] == pytest.approx(22 - 19 - 5 / 60, abs=0.01)
    assert t["on"]["worst_h"] == pytest.approx(22 - 1 - 5 / 60 - 4, abs=0.01)  # from 1:05, right again at 18:00


@pytest.mark.parametrize(
    "args, code, text",
    [
        (["check", "examples/evening.rules"], 1, "3 errors"),
        (["check", "examples/evening-fixed.rules"], 0, "0 errors"),
        (["run", "examples/class.rules", "--from", "2026-12-01"], 0, "Sunrise ON"),
        (["day", "examples/class.rules"], 0, "powr2"),
        (["sun", "2026-11-30"], 0, "15:26"),
        (["cut", "examples/evening-fixed.rules", "garden"], 0, "288 cuts, mean  0.88 h, worst 23.21 h"),
        (["check", "README.nothing"], 2, ""),
    ],
)
def test_command_line(args, code, text, capsys, monkeypatch):
    monkeypatch.chdir(ROOT)
    assert main(args) == code and text in capsys.readouterr().out
