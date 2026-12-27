"""Sunrise and sunset after the equations of the NOAA solar calculator (Meeus, low precision), without any library.

The sun counts as risen when its centre stands at -0.833 degrees: 0.567 for refraction, 0.266 for the radius of the disc.
"""

from __future__ import annotations

import datetime as dt
from math import acos, asin, cos, degrees, radians, sin, tan

HORIZON = -0.833


def _sun(jd: float) -> tuple[float, float]:
    """Declination in radians and equation of time in minutes for a Julian day."""
    t = (jd - 2451545.0) / 36525
    mean_long = radians((280.46646 + t * (36000.76983 + 0.0003032 * t)) % 360)
    mean_anom = radians(357.52911 + t * (35999.05029 - 0.0001537 * t))
    ecc = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    centre = (
        sin(mean_anom) * (1.914602 - t * (0.004817 + 0.000014 * t))
        + sin(2 * mean_anom) * (0.019993 - 0.000101 * t)
        + sin(3 * mean_anom) * 0.000289
    )
    node = radians(125.04 - 1934.136 * t)
    apparent = mean_long + radians(centre - 0.00569 - 0.00478 * sin(node))
    tilt = radians(23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60 + 0.00256 * cos(node))
    decl = asin(sin(tilt) * sin(apparent))
    y = tan(tilt / 2) ** 2
    eot = 4 * degrees(
        y * sin(2 * mean_long)
        - 2 * ecc * sin(mean_anom)
        + 4 * ecc * y * sin(mean_anom) * cos(2 * mean_long)
        - 0.5 * y * y * sin(4 * mean_long)
        - 1.25 * ecc * ecc * sin(2 * mean_anom)
    )
    return decl, eot


def event(day: dt.date, lat: float, lon: float, rising: bool) -> dt.datetime | None:
    """Moment of sunrise or sunset in UTC, None when the sun stays up or down all day."""
    midnight = day.toordinal() + 1721424.5
    minutes = 720 - 4 * lon
    for _ in range(3):  # the position of the sun is taken at the event itself, not at noon
        decl, eot = _sun(midnight + minutes / 1440)
        phi = radians(lat)
        c = (sin(radians(HORIZON)) - sin(phi) * sin(decl)) / (cos(phi) * cos(decl))
        if not -1 <= c <= 1:
            return None
        half = degrees(acos(c))
        minutes = 720 - 4 * (lon + (half if rising else -half)) - eot
    return dt.datetime.combine(day, dt.time(), dt.UTC) + dt.timedelta(minutes=minutes)


def elevation(when: dt.datetime, lat: float, lon: float) -> float:
    """Height of the centre of the sun above the horizon in degrees, without refraction."""
    seconds = when.timestamp()
    decl, eot = _sun(seconds / 86400 + 2440587.5)
    hour_angle = radians((seconds % 86400 / 60 + eot + 4 * lon) / 4 - 180)
    phi = radians(lat)
    return degrees(asin(sin(phi) * sin(decl) + cos(phi) * cos(decl) * cos(hour_angle)))


def sunrise(day: dt.date, lat: float, lon: float) -> dt.datetime | None:
    return event(day, lat, lon, True)


def sunset(day: dt.date, lat: float, lon: float) -> dt.datetime | None:
    return event(day, lat, lon, False)
