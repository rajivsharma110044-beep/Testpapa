"""Whole-sign D1 and classical Parashari D9 from one Lahiri astronomical state."""
from bisect import bisect_right
from datetime import datetime
import math

from .d2 import SIGNS, calculate_sidereal_positions, calculate_sidereal_ascendant
from .moon_tracker import STANDARD_IST
from .nakshatra import nakshatra_from_longitude
from .swiss_ephemeris import init_swiss_ephemeris
from .time_utils import UTC_TZ, datetime_to_jd_ut

# Compare the original absolute longitude with boundaries directly. Subtracting
# a sign start first can lose precision at exact 3°20′ boundaries in later signs.
# No epsilon or rounding is allowed: the preceding float stays in the old part.
NAVAMSA_BOUNDARIES = tuple(part * 10 / 3 for part in range(1, 108))


def normalized_longitude(longitude: float) -> float:
    if not math.isfinite(longitude):
        raise ValueError("Longitude must be finite.")
    return longitude % 360


def calculate_navamsa_sign(sidereal_longitude: float) -> int:
    longitude = normalized_longitude(sidereal_longitude)
    sign_index = int(longitude // 30)
    segment = bisect_right(NAVAMSA_BOUNDARIES, longitude) % 9
    # Zero-based modalities repeat movable, fixed, dual. Ninth and fifth
    # counted inclusively are offsets 8 and 4 respectively.
    start = sign_index + (0, 8, 4)[sign_index % 3]
    return (start + segment) % 12 + 1


def whole_sign_house(sign: int, ascendant_sign: int) -> int:
    return (sign - ascendant_sign) % 12 + 1


def _chart(division, timestamp, positions):
    asc_sign = positions[0][f"{division}_sign"]
    return {
        "division": division.upper(), "timestamp": timestamp.isoformat(),
        "ascendant_sign": asc_sign, "ascendant_sign_name": SIGNS[asc_sign - 1],
        "positions": positions,
        "houses": [{"house": house, "sign": (asc_sign + house - 2) % 12 + 1,
                    "occupants": [p["abbreviation"] for p in positions
                                  if p[f"{division}_house"] == house]}
                   for house in range(1, 13)],
    }


def generate_d1_d9_charts(timestamp: datetime, location) -> dict:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Chart timestamp must include an explicit timezone offset.")
    # Match the existing Moon lookup's explicit IST promise even before 1906.
    timestamp = timestamp.astimezone(STANDARD_IST)
    init_swiss_ephemeris()
    asc = calculate_sidereal_ascendant(timestamp, location, initialize=False)
    positions = [{"name": "Ascendant", "abbreviation": "Asc", "longitude": asc,
                  "speed": None, "ephemeris": "Local sidereal horizon"}]
    positions.extend(calculate_sidereal_positions(timestamp, location, initialize=False))
    d1_asc = int(asc // 30) + 1
    d9_asc = calculate_navamsa_sign(asc)
    for position in positions:
        longitude = position["longitude"]
        d1_sign = int(longitude // 30) + 1
        d9_sign = calculate_navamsa_sign(longitude)
        position.update(
            d1_sign=d1_sign, d1_sign_name=SIGNS[d1_sign - 1],
            degrees_in_sign=longitude % 30,
            d1_house=whole_sign_house(d1_sign, d1_asc),
            navamsa_segment=bisect_right(NAVAMSA_BOUNDARIES, longitude) % 9 + 1,
            d9_sign=d9_sign, d9_sign_name=SIGNS[d9_sign - 1],
            d9_house=whole_sign_house(d9_sign, d9_asc),
            retrograde=None if position["speed"] is None else position["speed"] < 0,
        )
    moon = next(p for p in positions if p["abbreviation"] == "Mo")
    nak = nakshatra_from_longitude(moon["longitude"], timestamp)
    engines = sorted({p["ephemeris"] for p in positions[1:]})
    return {
        "success": True, "timestamp": timestamp.isoformat(),
        "timestamp_utc": timestamp.astimezone(UTC_TZ).isoformat(),
        "julian_day_ut": datetime_to_jd_ut(timestamp),
        "timezone": "Asia/Kolkata", "input_clock": "IST (UTC+05:30)",
        "location": {"name": location.name, "latitude": location.latitude,
                     "longitude": location.longitude, "elevation": location.elevation},
        "ayanamsha": "Lahiri / Chitrapaksha", "zodiac": "Sidereal",
        "house_system": "Whole sign", "planetary_frame": "Geocentric",
        "node_convention": "Mean Rahu; Ketu exactly 180° opposite",
        "method": "Classical Parashari Navamsa", "ephemeris_engines": engines,
        "ephemeris_note": ("Moshier analytical ephemeris used where Swiss .se1 files are unavailable; "
                           "this is the application's existing fallback." if "Moshier" in engines
                           else "Swiss Ephemeris .se1 files used."),
        "sidereal_ascendant": asc, "positions": positions,
        "moon_nakshatra": {"name": nak.nakshatra_name, "pada": nak.pada,
                           "ruler": nak.nakshatra_ruler},
        "d1": _chart("d1", timestamp, positions),
        "d9": _chart("d9", timestamp, positions),
    }
