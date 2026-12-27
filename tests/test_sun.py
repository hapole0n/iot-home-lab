"""Own formula against PyEphem (VSOP87 theory, other authors, other method) and against facts of astronomy."""

import datetime as dt
import math

import ephem
import pytest

from homerules import sun

LUBLIN = (51.2465, 22.5684)
YEAR = [dt.date(2027, 1, 1) + dt.timedelta(days=i) for i in range(365)]


def by_ephem(day, lat, lon, rising):
    o = ephem.Observer()
    o.lat, o.lon, o.pressure, o.horizon = str(lat), str(lon), 0, "-0:49:58.8"  # the same -0.833 degrees
    o.date = dt.datetime.combine(day, dt.time()) - dt.timedelta(hours=lon / 15)
    e = o.next_rising(ephem.Sun(), use_center=True) if rising else o.next_setting(ephem.Sun(), use_center=True)
    return e.datetime().replace(tzinfo=dt.UTC)


@pytest.mark.parametrize("rising", [True, False])
def test_every_day_of_a_year_in_lublin(rising):
    worst = max(abs((sun.event(d, *LUBLIN, rising) - by_ephem(d, *LUBLIN, rising)).total_seconds()) for d in YEAR)
    assert worst < 15


@pytest.mark.parametrize("place", [(0.0, 0.0), (-33.9, 18.4), (60.2, 24.9), (40.7, -74.0)])
def test_other_places(place):
    for d in YEAR[::15]:
        for rising in (True, False):
            assert abs((sun.event(d, *place, rising) - by_ephem(d, *place, rising)).total_seconds()) < 25


def length(d):
    return (sun.sunset(d, *LUBLIN) - sun.sunrise(d, *LUBLIN)).total_seconds() / 3600


def test_longest_and_shortest_day_are_the_solstices():
    assert max(YEAR, key=length) == dt.date(2027, 6, 21)
    assert min(YEAR, key=length) in (dt.date(2027, 12, 21), dt.date(2027, 12, 22))


def test_day_at_the_equator_is_a_little_longer_than_twelve_hours():
    d = dt.date(2027, 3, 20)
    hours = (sun.sunset(d, 0, 0) - sun.sunrise(d, 0, 0)).total_seconds() / 3600
    assert hours == pytest.approx(12 + 2 * 0.833 / 15, abs=0.02)


def test_the_earliest_sunset_is_before_the_shortest_day():
    clock = {d: sun.sunset(d, *LUBLIN).timestamp() % 86400 for d in YEAR}
    assert dt.date(2027, 12, 10) <= min(clock, key=clock.get) <= dt.date(2027, 12, 15)


def test_polar_day_and_night_have_no_event():
    assert sun.sunrise(dt.date(2027, 6, 21), 69.6, 18.9) is None
    assert sun.sunset(dt.date(2027, 12, 21), 69.6, 18.9) is None
    assert not math.isnan(length(dt.date(2028, 2, 29)))


def test_height_of_the_sun_fits_to_the_events():
    for d in YEAR[::20]:
        for rising in (True, False):
            assert sun.elevation(sun.event(d, *LUBLIN, rising), *LUBLIN) == pytest.approx(sun.HORIZON, abs=0.01)
    noon = dt.datetime(2027, 6, 21, 10, 31, tzinfo=dt.UTC)
    assert sun.elevation(noon, *LUBLIN) == pytest.approx(90 - 51.2465 + 23.44, abs=0.05)
