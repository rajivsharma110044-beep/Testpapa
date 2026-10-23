"""Exact, shared live/selected-time Moon service (no interpolation)."""
from datetime import datetime, timedelta, timezone
import math

from .config import NAKSHATRAS
from .swiss_ephemeris import get_moon_sidereal_longitude, init_swiss_ephemeris
from .time_utils import UTC_TZ

# The lookup explicitly promises IST (UTC+05:30), including dates before
# standardization. Do not relabel old Kolkata local-mean-time offsets as IST.
STANDARD_IST = timezone(timedelta(hours=5, minutes=30), "IST")

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")


def format_longitude(value: float, within_sign=False) -> str:
    """Round total arcseconds before splitting, carrying through 360°.

    Within-sign rounding is capped at the final arcsecond so the display
    cannot imply entry into the next sign before the unrounded position does.
    """
    if not math.isfinite(value):
        raise ValueError("Longitude must be finite.")
    seconds = math.floor((value % (30 if within_sign else 360)) * 3600 + .5)
    seconds = min(seconds, 30 * 3600 - 1) if within_sign else seconds % (360 * 3600)
    degrees, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{degrees:02d}° {minutes:02d}′ {seconds:02d}″"


def moon_position(timestamp: datetime) -> dict:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Timestamp must include an explicit timezone offset.")
    utc = timestamp.astimezone(UTC_TZ)
    local = timestamp.astimezone(STANDARD_IST)
    # Some Swiss builds keep configuration per thread. Initialize in the
    # calling worker using the application's existing path and Lahiri mode.
    init_swiss_ephemeris()
    longitude, _, engine = get_moon_sidereal_longitude(utc)
    longitude %= 360
    sign_index = int(longitude / 30)
    pada_index = min(107, int(longitude * 3 / 10))
    nakshatra_index = pada_index // 4
    fallback = engine != "Swiss Ephemeris"
    return {
        "timestamp_utc": utc.isoformat(),
        "timestamp_ist": local.isoformat(),
        "formatted_ist": local.strftime("%d %B %Y, %I:%M:%S %p IST"),
        "selected_date": local.strftime("%d %B %Y"),
        "selected_time": local.strftime("%I:%M:%S %p IST"),
        "longitude": longitude,
        "longitude_dms": format_longitude(longitude),
        "longitude_within_sign": longitude % 30,
        "within_sign_dms": format_longitude(longitude % 30, within_sign=True),
        "zodiac_sign": SIGNS[sign_index],
        "nakshatra": NAKSHATRAS[nakshatra_index]["name"],
        "pada": pada_index % 4 + 1,
        "ayanamsha": "Lahiri / Chitrapaksha",
        "ephemeris_status": {
            "success": True, "engine": engine, "fallback": fallback,
            "note": ("Moshier analytical ephemeris used; Swiss .se1 files are unavailable for this instant."
                     if fallback else "Calculated using Swiss Ephemeris .se1 files."),
        },
    }
