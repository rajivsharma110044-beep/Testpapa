"""
Nakshatra Calendar calculation and export module.
Calculates high-precision start and end times for any selected Nakshatra
over arbitrary date ranges (single day, month, single year, multi-year)
using Swiss Ephemeris under the Lahiri / Chitrapaksha sidereal zodiac.

Accurately handles occurrences spanning multiple calendar days, month-ends,
year-ends, and leap years, with sub-second bisection boundary refinement.
"""

from dataclasses import dataclass
from datetime import datetime, date, timedelta
import zoneinfo
import csv
import io
from typing import List, Tuple, Dict, Any, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from .config import NAKSHATRAS
from .swiss_ephemeris import get_moon_sidereal_longitude, ensure_init
from .time_utils import IST_TZ, UTC_TZ

NAKSHATRA_SPAN_DEG = 360.0 / 27.0  # 13° 20' = 13.333333333333334°

# LRU cache for computed query ranges to ensure lightning fast repeat queries
_OCCURRENCE_CACHE: Dict[Tuple[int, date, date], List["NakshatraOccurrence"]] = {}
_MAX_CACHE_ENTRIES = 128


@dataclass
class NakshatraOccurrence:
    index: int
    nakshatra_index: int  # 1 to 27
    nakshatra_name: str
    nakshatra_ruler: str
    start_time: datetime  # Timezone-aware in IST
    end_time: datetime    # Timezone-aware in IST
    duration_seconds: float
    start_weekday: str
    end_weekday: str

    @property
    def duration_formatted(self) -> str:
        """Duration formatted as 'Xh Ym' or 'Xh Ym Zs'."""
        total_sec = round(self.duration_seconds)
        hours = total_sec // 3600
        rem_sec = total_sec % 3600
        mins = rem_sec // 60
        secs = rem_sec % 60
        if secs == 0:
            return f"{hours}h {mins:02d}m" if hours > 0 else f"{mins}m"
        return f"{hours}h {mins:02d}m"

    @property
    def duration_verbose(self) -> str:
        total_sec = round(self.duration_seconds)
        hours = total_sec // 3600
        mins = (total_sec % 3600) // 60
        return f"{hours} hours and {mins} minutes"

    @property
    def start_date_str(self) -> str:
        return self.start_time.strftime("%b %d, %Y")

    @property
    def start_time_12h(self) -> str:
        return self.start_time.strftime("%I:%M %p")

    @property
    def start_time_24h(self) -> str:
        return self.start_time.strftime("%H:%M")

    @property
    def end_date_str(self) -> str:
        return self.end_time.strftime("%b %d, %Y")

    @property
    def end_time_12h(self) -> str:
        return self.end_time.strftime("%I:%M %p")

    @property
    def end_time_24h(self) -> str:
        return self.end_time.strftime("%H:%M")

    @property
    def spans_multiple_days(self) -> bool:
        return self.start_time.date() != self.end_time.date()

    @property
    def crosses_midnight(self) -> bool:
        return self.spans_multiple_days

    @property
    def crosses_month(self) -> bool:
        return (self.start_time.year, self.start_time.month) != (self.end_time.year, self.end_time.month)

    @property
    def crosses_year(self) -> bool:
        return self.start_time.year != self.end_time.year

    @property
    def active_dates(self) -> List[str]:
        """Returns list of ISO date strings (YYYY-MM-DD) on which this occurrence was active."""
        cur = self.start_time.date()
        end_d = self.end_time.date()
        dates = []
        while cur <= end_d:
            dates.append(cur.strftime("%Y-%m-%d"))
            cur += timedelta(days=1)
        return dates

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "nakshatra_index": self.nakshatra_index,
            "nakshatra_name": self.nakshatra_name,
            "nakshatra_ruler": self.nakshatra_ruler,
            "start_date": self.start_date_str,
            "start_time": self.start_time_12h,
            "start_time_24h": self.start_time_24h,
            "start_iso": self.start_time.isoformat(),
            "start_weekday": self.start_weekday,
            "end_date": self.end_date_str,
            "end_time": self.end_time_12h,
            "end_time_24h": self.end_time_24h,
            "end_iso": self.end_time.isoformat(),
            "end_weekday": self.end_weekday,
            "duration": self.duration_formatted,
            "duration_verbose": self.duration_verbose,
            "duration_seconds": self.duration_seconds,
            "spans_multiple_days": self.spans_multiple_days,
            "crosses_midnight": self.crosses_midnight,
            "crosses_month": self.crosses_month,
            "crosses_year": self.crosses_year,
            "active_dates": self.active_dates,
        }


def angle_diff(lon: float, target: float) -> float:
    """
    Returns signed angular distance (lon - target) in range (-180, 180].
    Negative when lon is before target; positive when lon is after target.
    Handles the 360°/0° wraparound seamlessly.
    """
    return (lon - target + 180.0) % 360.0 - 180.0


def find_boundary_crossing(
    target_deg: float,
    t_low: datetime,
    t_high: datetime,
    tol_seconds: float = 0.05,
    max_iter: int = 40,
) -> datetime:
    """
    Refines the boundary crossing instant where Moon's sidereal longitude crosses target_deg.
    Uses bisection root-finding to reach sub-second accuracy (< tol_seconds).
    """
    low = t_low
    high = t_high

    for _ in range(max_iter):
        mid = low + (high - low) / 2
        lon, _, _ = get_moon_sidereal_longitude(mid)
        d = angle_diff(lon, target_deg)

        if d < 0:
            low = mid
        else:
            high = mid

        if (high - low).total_seconds() <= tol_seconds:
            break

    return high


def get_nakshatra_info(nakshatra_id: int) -> Dict[str, Any]:
    """Retrieves metadata for a given 1-based Nakshatra index (1 to 27)."""
    if not (1 <= nakshatra_id <= 27):
        raise ValueError(f"Invalid Nakshatra index: {nakshatra_id}. Must be between 1 and 27.")
    return NAKSHATRAS[nakshatra_id - 1]


def find_nakshatra_occurrences(
    nakshatra_id: int,
    from_date: date,
    to_date: date,
    tz: zoneinfo.ZoneInfo = IST_TZ,
) -> List[NakshatraOccurrence]:
    """
    Finds every occurrence of the selected Nakshatra overlapping the date range [from_date, to_date].
    
    Key rules:
    - Overlap logic: Includes any occurrence active during the interval, even if it began
      before from_date or finishes after to_date.
    - Continuous occurrence: Exactly one entry per occurrence, even when spanning 2 calendar days.
    - Full timestamps: True start and end timestamps are preserved without artificial truncation.
    - Extreme performance: Employs lunar orbital leap stepping (~20 day skip after each occurrence),
      identifying multi-year queries in milliseconds.
    """
    ensure_init()

    if not (1 <= nakshatra_id <= 27):
        raise ValueError(f"Invalid Nakshatra index: {nakshatra_id}. Must be between 1 and 27.")

    if to_date < from_date:
        raise ValueError(f"To Date ({to_date}) cannot be before From Date ({from_date}).")

    # Check cache
    cache_key = (nakshatra_id, from_date, to_date)
    if cache_key in _OCCURRENCE_CACHE:
        return _OCCURRENCE_CACHE[cache_key]

    nak_info = get_nakshatra_info(nakshatra_id)
    nak_name = nak_info["name"]
    nak_ruler = nak_info["ruler"]

    target_start_deg = (nakshatra_id - 1) * NAKSHATRA_SPAN_DEG
    target_end_deg = (nakshatra_id * NAKSHATRA_SPAN_DEG) % 360.0

    # User's query interval in local timezone (IST)
    range_start = datetime.combine(from_date, datetime.min.time(), tzinfo=tz)
    range_end = datetime.combine(to_date + timedelta(days=1), datetime.min.time(), tzinfo=tz)

    # Search window starts 48 hours prior to catch any occurrence active at range_start
    t_curr = range_start - timedelta(hours=48)
    occurrences_raw: List[Tuple[datetime, datetime]] = []

    safety_counter = 50000

    while t_curr < range_end and safety_counter > 0:
        safety_counter -= 1
        lon, _, _ = get_moon_sidereal_longitude(t_curr)

        # Angular distance from target_start_deg to current Moon longitude in [0, 360)
        dist_from_start = (lon - target_start_deg) % 360.0

        if dist_from_start < NAKSHATRA_SPAN_DEG:
            # Current time t_curr is already inside the Nakshatra!
            # 1. Bracket backwards to find start crossing
            t_b = t_curr
            step = timedelta(hours=2)
            t_a = t_b - step
            while angle_diff(get_moon_sidereal_longitude(t_a)[0], target_start_deg) >= 0:
                t_b = t_a
                t_a = t_a - step
            t_start = find_boundary_crossing(target_start_deg, t_a, t_b)

            # 2. Bracket forwards to find end crossing
            t_a = t_curr
            t_b = t_a + step
            while angle_diff(get_moon_sidereal_longitude(t_b)[0], target_end_deg) < 0:
                t_a = t_b
                t_b = t_b + step
            t_end = find_boundary_crossing(target_end_deg, t_a, t_b)

            # Check overlap with [range_start, range_end]
            if t_end > range_start and t_start < range_end:
                occurrences_raw.append((t_start, t_end))

            # Skip ahead by 20 days (Moon takes >= 22.3 days to orbit 346.7°)
            t_curr = t_end + timedelta(days=20)
            continue

        # Outside Nakshatra:
        # Distance the Moon needs to travel to reach target_start_deg
        dist_to_start = (target_start_deg - lon) % 360.0

        if dist_to_start > 15.0:
            # Fast leap forward: travel at conservative max rate of 15.5 deg/day
            days_to_skip = (dist_to_start - 12.0) / 15.5
            if days_to_skip < 0.25:
                days_to_skip = 0.25
            t_curr = t_curr + timedelta(days=days_to_skip)
        else:
            # Within 15°: step in 1-hour increments to bracket the start crossing
            t_prev = t_curr
            while True:
                t_next = t_prev + timedelta(hours=1)
                lon_next, _, _ = get_moon_sidereal_longitude(t_next)
                if angle_diff(lon_next, target_start_deg) >= 0:
                    t_start = find_boundary_crossing(target_start_deg, t_prev, t_next)
                    break
                t_prev = t_next

            # Find end crossing: start searching around t_start + 18 hours
            t_a = t_start + timedelta(hours=18)
            step = timedelta(hours=1)
            while angle_diff(get_moon_sidereal_longitude(t_a)[0], target_end_deg) >= 0:
                t_a = t_a - step
            t_b = t_a + step
            while angle_diff(get_moon_sidereal_longitude(t_b)[0], target_end_deg) < 0:
                t_a = t_b
                t_b = t_b + step
            t_end = find_boundary_crossing(target_end_deg, t_a, t_b)

            # Check overlap with [range_start, range_end]
            if t_end > range_start and t_start < range_end:
                occurrences_raw.append((t_start, t_end))

            if t_start >= range_end:
                break

            t_curr = t_end + timedelta(days=20)

    # Build rich NakshatraOccurrence list
    results: List[NakshatraOccurrence] = []
    for idx, (st, en) in enumerate(occurrences_raw, 1):
        dur_sec = (en - st).total_seconds()
        start_wk = st.strftime("%A")
        end_wk = en.strftime("%A")
        results.append(
            NakshatraOccurrence(
                index=idx,
                nakshatra_index=nakshatra_id,
                nakshatra_name=nak_name,
                nakshatra_ruler=nak_ruler,
                start_time=st,
                end_time=en,
                duration_seconds=dur_sec,
                start_weekday=start_wk,
                end_weekday=end_wk,
            )
        )

    # Maintain cache size
    if len(_OCCURRENCE_CACHE) >= _MAX_CACHE_ENTRIES:
        _OCCURRENCE_CACHE.pop(next(iter(_OCCURRENCE_CACHE)))
    _OCCURRENCE_CACHE[cache_key] = results

    return results


def export_nakshatra_calendar_to_excel(
    occurrences: List[NakshatraOccurrence],
    nakshatra_name: str,
    from_date_str: str,
    to_date_str: str,
    location_name: str = "Indian Standard Time",
) -> bytes:
    """
    Generates a beautifully styled, executive-grade Excel workbook (.xlsx)
    using openpyxl for the Nakshatra Calendar results.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"{nakshatra_name} Calendar"

    # Ensure grid lines are visible
    ws.views.sheetView[0].showGridLines = True

    # Styling definitions
    font_family = "Segoe UI"
    title_font = Font(name=font_family, size=15, bold=True, color="1E293B")
    subtitle_font = Font(name=font_family, size=9.5, italic=True, color="64748B")
    meta_label_font = Font(name=font_family, size=9.5, bold=True, color="334155")
    meta_val_font = Font(name=font_family, size=9.5, color="0F172A")

    header_font = Font(name=font_family, size=10, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")

    row_font = Font(name=font_family, size=9.5, color="1E293B")
    bold_font = Font(name=font_family, size=9.5, bold=True, color="0F172A")
    alt_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

    border_thin = Side(border_style="thin", color="CBD5E1")
    cell_border = Border(left=border_thin, right=border_thin, top=border_thin, bottom=border_thin)

    center_align = Alignment(horizontal="center", vertical="center")
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")

    # 1. Document Title
    ws.merge_cells("A1:G1")
    ws["A1"] = f"NAKSHATRA CALENDAR — {nakshatra_name.upper()}"
    ws["A1"].font = title_font
    ws["A1"].alignment = left_align
    ws.row_dimensions[1].height = 28

    ws.merge_cells("A2:G2")
    ws["A2"] = "Swiss Ephemeris · Lahiri Sidereal Zodiac (Chitrapaksha) · Indian Standard Time (IST, UTC+5:30)"
    ws["A2"].font = subtitle_font
    ws["A2"].alignment = left_align
    ws.row_dimensions[2].height = 18

    # 2. Metadata Block
    ws["A4"] = "Nakshatra:"
    ws["A4"].font = meta_label_font
    ws["B4"] = nakshatra_name
    ws["B4"].font = bold_font

    ws["C4"] = "Date Range:"
    ws["C4"].font = meta_label_font
    ws["D4"] = f"{from_date_str} to {to_date_str}"
    ws["D4"].font = meta_val_font

    ws["E4"] = "Total Occurrences:"
    ws["E4"].font = meta_label_font
    ws["F4"] = len(occurrences)
    ws["F4"].font = bold_font

    ws["A5"] = "Lord / Ruler:"
    ws["A5"].font = meta_label_font
    ws["B5"] = occurrences[0].nakshatra_ruler if occurrences else "—"
    ws["B5"].font = meta_val_font

    ws["C5"] = "Location Preset:"
    ws["C5"].font = meta_label_font
    ws["D5"] = location_name
    ws["D5"].font = meta_val_font

    ws["E5"] = "Timezone:"
    ws["E5"].font = meta_label_font
    ws["F5"] = "Asia/Kolkata (IST)"
    ws["F5"].font = meta_val_font

    for r in (4, 5):
        ws.row_dimensions[r].height = 20

    # 3. Table Header
    headers = [
        ("No.", center_align, 8),
        ("Start Date", center_align, 15),
        ("Start Time (IST)", center_align, 16),
        ("End Date", center_align, 15),
        ("End Time (IST)", center_align, 16),
        ("Duration", center_align, 14),
        ("Start Weekday", center_align, 15),
    ]

    header_row_idx = 7
    ws.row_dimensions[header_row_idx].height = 24

    for col_idx, (h_title, h_align, col_w) in enumerate(headers, 1):
        cell = ws.cell(row=header_row_idx, column=col_idx, value=h_title)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = h_align
        cell.border = cell_border
        col_letter = get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = col_w

    # 4. Data Rows
    current_row = 8
    for occ in occurrences:
        ws.row_dimensions[current_row].height = 22
        fill = alt_fill if (occ.index % 2 == 0) else white_fill

        row_vals = [
            (occ.index, center_align, row_font),
            (occ.start_date_str, center_align, row_font),
            (occ.start_time_12h, center_align, bold_font),
            (occ.end_date_str, center_align, row_font),
            (occ.end_time_12h, center_align, bold_font),
            (occ.duration_formatted, center_align, row_font),
            (occ.start_weekday, center_align, row_font),
        ]

        for col_idx, (val, cell_align, cell_font) in enumerate(row_vals, 1):
            cell = ws.cell(row=current_row, column=col_idx, value=val)
            cell.font = cell_font
            cell.fill = fill
            cell.alignment = cell_align
            cell.border = cell_border

        current_row += 1

    # Save to bytes
    stream = io.BytesIO()
    wb.save(stream)
    return stream.getvalue()


def export_nakshatra_calendar_to_csv(occurrences: List[NakshatraOccurrence]) -> str:
    """Generates a comma-separated values (CSV) string matching the results table."""
    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow([
        "No.",
        "Start Date",
        "Start Time (IST)",
        "End Date",
        "End Time (IST)",
        "Duration",
        "Start Weekday",
        "Nakshatra",
        "Ruler",
    ])

    for occ in occurrences:
        writer.writerow([
            occ.index,
            occ.start_date_str,
            occ.start_time_12h,
            occ.end_date_str,
            occ.end_time_12h,
            occ.duration_formatted,
            occ.start_weekday,
            occ.nakshatra_name,
            occ.nakshatra_ruler,
        ])

    return output.getvalue()
