"""
Swiss Ephemeris wrapper for the Vedic Hora Calculator.
Ensures Lahiri / Chitrapaksha sidereal zodiac mode, Universal Time conversion,
geocentric Moon position calculations, and precise local solar rise and set times.
"""

from datetime import datetime, date, time
import os
import zoneinfo
from typing import Tuple, Dict, Any, Optional

import swisseph as swe

from .config import AYANAMSHA_MODE, SWISS_EPHE_PATH, SOLAR_CALC_METHOD
from .location_manager import Location
from .time_utils import IST_TZ, UTC_TZ, datetime_to_utc

_EPHEMERIS_INITIALIZED = False
_EPHEMERIS_MODEL_NAME = "Moshier (Built-in Analytical Ephemeris)"


def init_swiss_ephemeris(ephe_path: Optional[str] = SWISS_EPHE_PATH) -> Dict[str, Any]:
    """
    Initializes the Swiss Ephemeris library with Lahiri sidereal mode.
    Handles custom ephemeris file paths and detects active ephemeris engine.
    """
    global _EPHEMERIS_INITIALIZED, _EPHEMERIS_MODEL_NAME

    if ephe_path and os.path.exists(ephe_path):
        swe.set_ephe_path(ephe_path)
    elif "EPHE_PATH" in os.environ and os.path.exists(os.environ["EPHE_PATH"]):
        swe.set_ephe_path(os.environ["EPHE_PATH"])

    # Set Lahiri (Chitrapaksha) Sidereal Ayanamsha Mode
    swe.set_sid_mode(swe.SIDM_LAHIRI)

    # Test calculation to verify engine (Moshier vs Swiss Ephemeris files)
    jd_test = swe.julday(2026, 1, 1, 0.0)
    pos, ret_flags = swe.calc_ut(jd_test, swe.MOON, swe.FLG_SIDEREAL | swe.FLG_SWIEPH)

    if ret_flags & swe.FLG_SWIEPH:
        _EPHEMERIS_MODEL_NAME = "Swiss Ephemeris (.se1 High Precision Files)"
    else:
        _EPHEMERIS_MODEL_NAME = "Moshier Ephemeris (Built-in High Precision Fallback)"

    _EPHEMERIS_INITIALIZED = True
    return {
        "ayanamsha": "Lahiri / Chitrapaksha (SIDM_LAHIRI)",
        "zodiac": "Sidereal",
        "engine": _EPHEMERIS_MODEL_NAME,
    }


def ensure_init():
    """Ensures that the ephemeris library is initialized before calculations."""
    if not _EPHEMERIS_INITIALIZED:
        init_swiss_ephemeris()


def get_ephemeris_engine_name() -> str:
    """Returns the descriptive name of the currently active ephemeris engine."""
    ensure_init()
    return _EPHEMERIS_MODEL_NAME


def get_ayanamsa_at(dt: datetime) -> float:
    """
    Returns Lahiri Ayanamsha in decimal degrees for a given timezone-aware datetime.
    """
    ensure_init()
    utc_dt = datetime_to_utc(dt)
    h_float = utc_dt.hour + utc_dt.minute / 60.0 + utc_dt.second / 3600.0 + utc_dt.microsecond / 3.6e9
    jd_ut = swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, h_float)
    return swe.get_ayanamsa_ut(jd_ut)


def get_solar_rise_set(d: date, loc: Location) -> Tuple[datetime, datetime, datetime]:
    """
    Calculates local sunrise, sunset, and next morning's sunrise for a given date and location.
    Uses Swiss Ephemeris solar rise/set calculations (swe.rise_trans).
    Returns (sunrise_today, sunset_today, sunrise_tomorrow) as timezone-aware IST datetimes.
    """
    ensure_init()
    loc_tz = zoneinfo.ZoneInfo(loc.timezone_str)

    # Local midnight of date d in UTC
    local_midnight = datetime.combine(d, time(0, 0), tzinfo=loc_tz)
    utc_midnight = local_midnight.astimezone(UTC_TZ)
    h_float = utc_midnight.hour + utc_midnight.minute / 60.0 + utc_midnight.second / 3600.0
    jd_start = swe.julday(utc_midnight.year, utc_midnight.month, utc_midnight.day, h_float)

    # Determine rise/set flag
    rsmi_rise = swe.CALC_RISE
    rsmi_set = swe.CALC_SET
    if SOLAR_CALC_METHOD == "DISC_CENTER":
        rsmi_rise |= swe.BIT_DISC_CENTER
        rsmi_set |= swe.BIT_DISC_CENTER

    geopos = (loc.longitude, loc.latitude, loc.elevation)

    # 1. Sunrise today
    res_rise, tret_rise = swe.rise_trans(jd_start, swe.SUN, rsmi_rise, geopos, 0.0, 0.0, swe.FLG_SWIEPH)
    if res_rise != 0:
        raise RuntimeError(f"Swiss Ephemeris failed to calculate sunrise for {loc.name} on {d}.")

    # 2. Sunset today (search forward from sunrise today)
    res_set, tret_set = swe.rise_trans(tret_rise[0], swe.SUN, rsmi_set, geopos, 0.0, 0.0, swe.FLG_SWIEPH)
    if res_set != 0:
        raise RuntimeError(f"Swiss Ephemeris failed to calculate sunset for {loc.name} on {d}.")

    # 3. Next Sunrise (search forward from sunset today)
    res_next_rise, tret_next_rise = swe.rise_trans(tret_set[0], swe.SUN, rsmi_rise, geopos, 0.0, 0.0, swe.FLG_SWIEPH)
    if res_next_rise != 0:
        raise RuntimeError(f"Swiss Ephemeris failed to calculate next sunrise for {loc.name} on {d}.")

    def _jd_to_local_dt(jd_val: float) -> datetime:
        y, m, day_val, h_ut = swe.revjul(jd_val)
        h = int(h_ut)
        rem = (h_ut - h) * 60.0
        mn = int(rem)
        sec_rem = (rem - mn) * 60.0
        s = int(sec_rem)
        us = int(round((sec_rem - s) * 1e6))
        if us >= 1_000_000:
            us -= 1_000_000
            s += 1
        if s >= 60:
            s -= 60
            mn += 1
        if mn >= 60:
            mn -= 60
            h += 1
        utc_dt = datetime(y, m, day_val, h, mn, s, us, tzinfo=UTC_TZ)
        return utc_dt.astimezone(loc_tz)

    sr_today = _jd_to_local_dt(tret_rise[0])
    ss_today = _jd_to_local_dt(tret_set[0])
    sr_tomorrow = _jd_to_local_dt(tret_next_rise[0])

    return sr_today, ss_today, sr_tomorrow


def get_moon_sidereal_longitude(dt: datetime) -> Tuple[float, float, str]:
    """
    Calculates the geocentric sidereal longitude of the Moon using Lahiri ayanamsha.
    Converts local datetime to UTC before passing to Swiss Ephemeris.
    Returns:
        (longitude_deg, speed_deg_per_day, engine_name)
    """
    ensure_init()
    utc_dt = datetime_to_utc(dt)
    h_float = utc_dt.hour + utc_dt.minute / 60.0 + utc_dt.second / 3600.0 + utc_dt.microsecond / 3.6e9
    jd_ut = swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, h_float)

    pos, flags = swe.calc_ut(jd_ut, swe.MOON, swe.FLG_SIDEREAL | swe.FLG_SWIEPH | swe.FLG_SPEED)

    lon_deg = pos[0] % 360.0
    speed = pos[3]  # degrees per day

    engine = "Swiss Ephemeris" if (flags & swe.FLG_SWIEPH) else "Moshier Ephemeris"
    return lon_deg, speed, engine
