"""
Time utilities for the Vedic Hora Calculator.
Handles timezone-aware conversions (IST / UTC), Julian Day UT calculations,
date/time range parsing with midnight-crossing support, and formatting.
"""

from datetime import datetime, date, time, timedelta
import zoneinfo
from typing import Tuple, List

IST_TZ = zoneinfo.ZoneInfo("Asia/Kolkata")
UTC_TZ = zoneinfo.ZoneInfo("UTC")


def parse_date_and_time_range(
    date_str: str, from_time_str: str, to_time_str: str, tz: zoneinfo.ZoneInfo = IST_TZ
) -> Tuple[datetime, datetime]:
    """
    Parses date (YYYY-MM-DD), FROM time (HH:MM), and TO time (HH:MM).
    Supports time ranges that cross midnight (e.g. 22:00 to 04:00).
    Returns timezone-aware (start_dt, end_dt).
    Raises ValueError with a clear, user-friendly message if invalid.
    """
    date_str = date_str.strip()
    from_time_str = from_time_str.strip()
    to_time_str = to_time_str.strip()

    # Validate Date
    try:
        parsed_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"Invalid date format: '{date_str}'. Expected YYYY-MM-DD (e.g. 2026-10-13).")

    def _parse_time_str(val_str: str, label: str) -> time:
        clean = val_str.replace(".", ":").strip()
        if ":" in clean:
            parts = clean.split(":")
            if len(parts) == 2:
                try:
                    h, m = int(parts[0]), int(parts[1])
                    if 0 <= h <= 23 and 0 <= m <= 59:
                        return time(h, m)
                except ValueError:
                    pass
        elif clean.isdigit():
            if len(clean) == 4:
                h, m = int(clean[:2]), int(clean[2:])
                if 0 <= h <= 23 and 0 <= m <= 59:
                    return time(h, m)
            elif len(clean) == 3:
                h, m = int(clean[:1]), int(clean[1:])
                if 0 <= h <= 23 and 0 <= m <= 59:
                    return time(h, m)
            elif len(clean) in (1, 2):
                h = int(clean)
                if 0 <= h <= 23:
                    return time(h, 0)
        raise ValueError(f"Invalid {label} time: '{val_str}'. Expected 24-hour time e.g. 08:00 or 0800 (00:00 to 23:59).")

    from_t = _parse_time_str(from_time_str, "FROM")
    to_t = _parse_time_str(to_time_str, "TO")

    start_dt = datetime.combine(parsed_date, from_t, tzinfo=tz)

    if to_t <= from_t:
        # Crosses midnight: TO time belongs to the next calendar day
        end_date = parsed_date + timedelta(days=1)
        end_dt = datetime.combine(end_date, to_t, tzinfo=tz)
    else:
        end_dt = datetime.combine(parsed_date, to_t, tzinfo=tz)

    if end_dt <= start_dt:
        raise ValueError("End time must be after start time.")

    return start_dt, end_dt


def datetime_to_utc(dt: datetime) -> datetime:
    """
    Converts a timezone-aware datetime to UTC.
    If naive datetime is provided, assumes it is already in IST.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST_TZ)
    return dt.astimezone(UTC_TZ)


def datetime_to_jd_ut(dt: datetime) -> float:
    """
    Converts a datetime object to Julian Day (Universal Time) using exact formula.
    First ensures conversion to UTC.
    """
    utc_dt = datetime_to_utc(dt)
    y = utc_dt.year
    m = utc_dt.month
    d = utc_dt.day
    h = utc_dt.hour + utc_dt.minute / 60.0 + utc_dt.second / 3600.0 + utc_dt.microsecond / 3.6e9

    if m <= 2:
        y -= 1
        m += 12

    a = int(y / 100)
    b = 2 - a + int(a / 4)
    jd = int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + (h / 24.0) + b - 1524.5
    return jd


def jd_ut_to_datetime(jd_ut: float, tz: zoneinfo.ZoneInfo = IST_TZ) -> datetime:
    """
    Converts a Julian Day UT to a timezone-aware datetime in the requested timezone.
    """
    jd = jd_ut + 0.5
    z = int(jd)
    f = jd - z

    if z < 2299161:
        a = z
    else:
        alpha = int((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - int(alpha / 4)

    b = a + 1524
    c = int((b - 122.1) / 365.25)
    d = int(365.25 * c)
    e = int((b - d) / 30.6001)

    day_fraction = b - d - int(30.6001 * e) + f
    day = int(day_fraction)
    fraction = day_fraction - day

    if e < 14:
        month = e - 1
    else:
        month = e - 13

    if month > 2:
        year = c - 4716
    else:
        year = c - 4715

    total_seconds = fraction * 86400.0
    hour = int(total_seconds // 3600)
    total_seconds -= hour * 3600
    minute = int(total_seconds // 60)
    total_seconds -= minute * 60
    second = int(total_seconds)
    microsecond = int(round((total_seconds - second) * 1e6))

    if microsecond >= 1_000_000:
        microsecond -= 1_000_000
        second += 1
    if second >= 60:
        second -= 60
        minute += 1
    if minute >= 60:
        minute -= 60
        hour += 1

    utc_dt = datetime(year, month, day, hour, minute, second, microsecond, tzinfo=UTC_TZ)
    return utc_dt.astimezone(tz)


def format_time_hhmm(dt: datetime) -> str:
    """Formats datetime as HH:MM."""
    return dt.strftime("%H:%M")


def format_time_hhmmss(dt: datetime) -> str:
    """Formats datetime as HH:MM:SS."""
    return dt.strftime("%H:%M:%S")


def format_duration(seconds: float) -> str:
    """
    Formats a duration in seconds into a friendly string like '57m 48s' or '60m 00s'.
    """
    total_sec = round(seconds)
    minutes = int(total_sec // 60)
    secs = int(total_sec % 60)
    if secs == 0:
        return f"{minutes} min"
    return f"{minutes}m {secs:02d}s"


def get_overlapping_clock_minutes(
    interval_start: datetime, interval_end: datetime
) -> List[Tuple[datetime, str, int]]:
    """
    Returns all clock minutes that overlap [interval_start, interval_end].
    Each entry is a tuple: (minute_start_dt, 'HH:MM' label, minute_int).
    For example, for 08:16:00 to 08:24:34, returns minutes from 08:16 up to 08:24.
    """
    if interval_end <= interval_start:
        return []

    # Floor start to beginning of clock minute
    curr_min = interval_start.replace(second=0, microsecond=0)
    results = []

    while True:
        next_min = curr_min + timedelta(minutes=1)
        # Check if [curr_min, next_min) overlaps [interval_start, interval_end)
        if curr_min < interval_end and next_min > interval_start:
            label = curr_min.strftime("%H:%M")
            minute_num = curr_min.minute
            results.append((curr_min, label, minute_num))
        if curr_min >= interval_end:
            break
        curr_min = next_min

    return results
