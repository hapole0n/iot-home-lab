"""The numbers in both READMEs are the numbers of results.json."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))


def numbers():
    porch, garden, cut = R["porch_22"], R["garden_june"], R["power_cut_10_min"]["garden"]
    yield from (porch["file_order"]["porch_kwh"], porch["other_order"]["porch_kwh"])
    yield from (f"{porch[k]['porch_pln']:.2f}" for k in ("file_order", "other_order"))
    yield from (garden["hours_in_long_nights"], garden["hours_other_days"], garden["long_nights"])
    yield from (cut[m]["mean_h"] for m in ("off", "on", "last"))
    yield round(cut["last"]["worst_h"], 1)
    yield from (R["class_year"][k]["hours_on"] for k in ("as_in_class", "turned_round"))
    yield from (R["sun"]["largest_difference_s"], R["sun"]["compared_events"], R["sun"]["class_day_sunset"])
    yield from (f"{v:.2f}" for v in R["measured_in_class"]["voltage_v"])
    yield from R["class_log"]["only_engine"][0][:1] + R["class_log"]["only_engine"][1][:1]


@pytest.mark.parametrize("file", ["README.md", "README.pl.md"])
def test_numbers(file):
    text = (ROOT / file).read_text(encoding="utf-8")
    text = text.replace(",", ".") if file.endswith("pl.md") else text
    assert not [n for n in map(str, numbers()) if n not in text]


def test_no_lamp_by_night_in_the_laboratory():
    year = R["class_year"]
    assert year["as_in_class"]["hours_on_in_the_dark"] == 0
    assert year["turned_round"]["hours_on_in_the_dark"] == year["turned_round"]["hours_on"]


@pytest.mark.parametrize("file", ["README.md", "README.pl.md"])
def test_pictures_exist(file):
    import re

    text = (ROOT / file).read_text(encoding="utf-8")
    links = [x for x in re.findall(r"\]\(([^)#]+)\)", text) if not x.startswith("http")]
    assert len(links) > 12 and not [x for x in links if not (ROOT / x).exists()]
