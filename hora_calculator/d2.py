"""Lahiri geocentric positions and classical Parashari D2, independent of UI.

Planetary Hora selects an instant only; it never determines a D2 placement.
All signs are numbered 1..12 and all intervals are half-open.
"""
from datetime import datetime, timedelta
from functools import lru_cache
import math

import swisseph as swe

from .hora_calculator import get_horas_for_interval
from .location_manager import Location
from .swiss_ephemeris import init_swiss_ephemeris
from .time_utils import IST_TZ, datetime_to_jd_ut, parse_date_and_time_range

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
PLANETS = (("Sun", "Su", swe.SUN), ("Moon", "Mo", swe.MOON),
           ("Mars", "Ma", swe.MARS), ("Mercury", "Me", swe.MERCURY),
           ("Jupiter", "Ju", swe.JUPITER), ("Venus", "Ve", swe.VENUS),
           ("Saturn", "Sa", swe.SATURN), ("Rahu", "Ra", swe.MEAN_NODE))
FLAGS = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED


def calculate_parashari_d2(sidereal_longitude: float) -> int:
    """First half of odd signs -> Leo; first half of even signs -> Cancer.

    Exactly 15 degrees belongs to the second half. No rounding or epsilon is
    applied before determining a boundary. Return the resulting D2 sign number.
    """
    if not math.isfinite(sidereal_longitude):
        raise ValueError("Longitude must be finite.")
    longitude = sidereal_longitude % 360.0
    odd_sign = int(longitude // 30) % 2 == 0
    first_half = longitude % 30 < 15.0
    return 5 if odd_sign == first_half else 4


def d2_house(sign: int, ascendant_sign: int) -> int:
    return (sign - ascendant_sign) % 12 + 1


def calculate_sidereal_positions(timestamp: datetime, location: Location, initialize=True) -> list:
    # Swiss configuration is thread-local in some builds; initialize in the
    # calculation thread, using the original path and Lahiri setup.
    if initialize:
        init_swiss_ephemeris()
    positions = [calculate_sidereal_position(abbreviation, timestamp, location, initialize=False)
                 for _, abbreviation, _ in PLANETS]
    rahu = positions[-1]
    return positions + [{**rahu, "name": "Ketu", "abbreviation": "Ke",
                         "longitude": (rahu["longitude"] + 180) % 360}]


def calculate_sidereal_position(abbreviation, timestamp, location, initialize=True):
    """Shared exact state for charts and searches; speeds are degrees/day."""
    if initialize:
        init_swiss_ephemeris()
    jd = datetime_to_jd_ut(timestamp)
    if abbreviation == "Asc":
        _, ascmc, _, speeds = swe.houses_ex2(jd, location.latitude, location.longitude,
                                            b"W", swe.FLG_SIDEREAL)
        return {"name": "Ascendant", "abbreviation": "Asc", "longitude": ascmc[0] % 360,
                "speed": speeds[0], "ephemeris": "Local sidereal horizon"}
    if abbreviation == "Ke":
        rahu = calculate_sidereal_position("Ra", timestamp, location, initialize=False)
        return {**rahu, "name": "Ketu", "abbreviation": "Ke",
                "longitude": (rahu["longitude"] + 180) % 360}
    name, _, body = next(p for p in PLANETS if p[1] == abbreviation)
    values, flags = swe.calc_ut(jd, body, FLAGS)
    return {"name": name, "abbreviation": abbreviation, "longitude": values[0] % 360,
            "speed": values[3],
            "ephemeris": "Swiss Ephemeris" if flags & swe.FLG_SWIEPH else "Moshier"}


def calculate_sidereal_ascendant(timestamp: datetime, location: Location, initialize=True) -> float:
    if initialize:
        init_swiss_ephemeris()
    # Geographic horizon at the observer's coordinates; no planetary TOPOCTR
    # flag. houses_ex already returns sidereal longitude: do not subtract aya.
    _, ascmc = swe.houses_ex(datetime_to_jd_ut(timestamp), location.latitude,
                            location.longitude, b"W", swe.FLG_SIDEREAL)
    return ascmc[0] % 360


def build_d2_chart(timestamp: datetime, location: Location) -> dict:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Chart timestamp must include a timezone offset.")
    return _cached_chart(timestamp.astimezone(IST_TZ), location.name,
                         location.latitude, location.longitude, location.elevation)


@lru_cache(maxsize=2048)
def _cached_chart(timestamp, name, latitude, longitude, elevation):
    location = Location(name, latitude, longitude, elevation)
    asc = calculate_sidereal_ascendant(timestamp, location)
    asc_sign = calculate_parashari_d2(asc)
    positions = [{"name": "Ascendant", "abbreviation": "Asc", "longitude": asc,
                  "speed": None, "ephemeris": "Local sidereal horizon"}]
    positions.extend(calculate_sidereal_positions(timestamp, location))
    for position in positions:
        lon = position["longitude"]
        d1_sign = int(lon // 30) + 1
        d2_sign = calculate_parashari_d2(lon)
        position.update(d1_sign=d1_sign, d1_sign_name=SIGNS[d1_sign - 1],
                        degrees_in_sign=lon % 30, d2_sign=d2_sign,
                        d2_sign_name=SIGNS[d2_sign - 1],
                        d2_house=d2_house(d2_sign, asc_sign),
                        retrograde=position["speed"] is not None and position["speed"] < 0)
    return {"timestamp": timestamp.isoformat(), "julian_day_ut": datetime_to_jd_ut(timestamp),
            "method": "Classical Parashari D2", "ayanamsha": "Lahiri / Chitrapaksha",
            "node_convention": "Mean Rahu; Ketu exactly 180° opposite",
            "ascendant_sign": asc_sign, "ascendant_sign_name": SIGNS[asc_sign - 1],
            "positions": positions,
            "houses": [{"house": house, "sign": (asc_sign + house - 2) % 12 + 1,
                        "occupants": [p["abbreviation"] for p in positions if p["d2_house"] == house]}
                       for house in range(1, 13)]}


@lru_cache(maxsize=128)
def _cached_schedule(start, end, name, latitude, longitude, elevation):
    init_swiss_ephemeris()
    location = Location(name, latitude, longitude, elevation)
    # Include the endpoint's active Hora too, for an exact TO simulation result.
    return tuple(get_horas_for_interval(start, end + timedelta(seconds=1), location))


def hora_schedule(start, end, location):
    return _cached_schedule(start, end, location.name, location.latitude,
                            location.longitude, location.elevation)


def hora_data(hora):
    return {"ruler": hora.ruler_vedic, "ruler_english": hora.ruler_english,
            "start": hora.start_time.isoformat(), "end": hora.end_time.isoformat(),
            "is_daytime": hora.is_daytime}


def active_hora(timestamp, schedule):
    # At Vedic day joins the existing engine can have a ~40us overlap. Prefer
    # the later start so this remains deterministic without changing that engine.
    matches = [h for h in schedule if h.start_time <= timestamp < h.end_time]
    return hora_data(max(matches, key=lambda h: h.start_time)) if matches else None


def generate_hora_wise_d2_charts(date, location, from_time, to_time):
    start, end = parse_date_and_time_range(date, from_time, to_time)
    schedule = hora_schedule(start, end, location)
    overlapping = [h for h in schedule if h.start_time < end and h.end_time > start]
    return {"success": True, "timezone": "Asia/Kolkata",
            "start": start.isoformat(), "end": end.isoformat(),
            "location": {"name": location.name, "latitude": location.latitude,
                         "longitude": location.longitude, "elevation": location.elevation},
            "horas": [hora_data(h) for h in schedule],
            "charts": [{"hora": hora_data(h), "chart": build_d2_chart(h.start_time, location)}
                       for h in overlapping],
            "initial_chart": build_d2_chart(start, location),
            "active_hora": active_hora(start, schedule)}
