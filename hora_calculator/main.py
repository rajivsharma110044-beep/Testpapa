"""
Main interactive terminal application for Vedic Hora and Sukshma Hora Calculator.
Prompts for location, date, and time range; performs Swiss Ephemeris calculations;
displays terminal summaries; and exports the spreadsheet-style Excel report.
"""

import sys
import os
from datetime import datetime, date, timedelta
from typing import Optional

# Ensure package can be run directly or as a module
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Reconfigure stdout for UTF-8 on Windows terminals
if sys.platform == "win32":
    try:
        if sys.stdout.encoding.lower() != "utf-8":
            sys.stdout.reconfigure(encoding="utf-8")
        if sys.stderr.encoding.lower() != "utf-8":
            sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from hora_calculator.config import DEFAULT_TIMEZONE
from hora_calculator.location_manager import prompt_location_interactive, Location
from hora_calculator.time_utils import (
    parse_date_and_time_range,
    format_time_hhmmss,
    format_time_hhmm,
    format_duration,
    IST_TZ,
)
from hora_calculator.swiss_ephemeris import (
    init_swiss_ephemeris,
    get_solar_rise_set,
    get_ephemeris_engine_name,
)
from hora_calculator.hora_calculator import get_horas_for_interval
from hora_calculator.nakshatra import calculate_nakshatra_report
from hora_calculator.excel_exporter import export_to_excel


def print_banner():
    banner = """
================================================================================
             VEDIC HORA & SUKSHMA HORA CALCULATOR (SWISS EPHEMERIS)
================================================================================
- Planetary Horas from Local Sunrise/Sunset (Traditional Chaldean Order)
- 7 Equal Sukshma Hora Subdivisions per Main Hora (Zero Timing Drift)
- Moon Nakshatra & Pada Transitions (Lahiri / Chitrapaksha Sidereal Zodiac)
- Full Spreadsheet-Style Excel Export (.xlsx)
================================================================================
"""
    print(banner)


def prompt_date_and_time_range():
    """
    Interactively prompts for date (YYYY-MM-DD), FROM time (HH:MM), and TO time (HH:MM).
    Loops until valid inputs are provided.
    """
    print("\n--- Enter Date and Time Range ---")
    while True:
        date_str = input("Enter date (YYYY-MM-DD): ").strip()
        from_str = input("Enter FROM time (HH:MM): ").strip()
        to_str = input("Enter TO time (HH:MM): ").strip()

        try:
            start_dt, end_dt = parse_date_and_time_range(date_str, from_str, to_str)
            return start_dt, end_dt
        except ValueError as e:
            print(f"\n[Error] {e}")
            print("Please re-enter the date and times.\n")


def display_terminal_summary(
    loc: Location,
    query_start: datetime,
    query_end: datetime,
    horas: list,
    nakshatra_report,
):
    """Prints a structured, readable summary in the terminal."""
    sr_today, ss_today, sr_tomorrow = get_solar_rise_set(query_start.date(), loc)

    print("\n" + "=" * 80)
    print("CALCULATION SUMMARY & ASTRONOMICAL PARAMETERS")
    print("=" * 80)
    print(f"Location:       {loc.name}")
    print(f"Coordinates:    {loc.latitude:.4f}° N, {loc.longitude:.4f}° E")
    print(f"Time Zone:      {loc.timezone_str} (UTC+5:30)")
    print(f"Query Interval: {query_start.strftime('%Y-%m-%d')} from {format_time_hhmmss(query_start)} to {format_time_hhmmss(query_end)}")
    if query_end.date() > query_start.date():
        print("                (Interval crosses midnight into the next calendar day)")
    print(f"Ephemeris Mode: {get_ephemeris_engine_name()}")
    print(f"Local Sunrise:  {format_time_hhmmss(sr_today)} IST")
    print(f"Local Sunset:   {format_time_hhmmss(ss_today)} IST")
    print(f"Next Sunrise:   {format_time_hhmmss(sr_tomorrow)} IST")
    day_dur = (ss_today - sr_today).total_seconds()
    print(f"Daylight:       {format_duration(day_dur)} (Day Hora duration: {format_duration(day_dur / 12.0)})")
    night_dur = (sr_tomorrow - ss_today).total_seconds()
    print(f"Night length:   {format_duration(night_dur)} (Night Hora duration: {format_duration(night_dur / 12.0)})")

    # Nakshatra Summary
    print("\n" + "-" * 80)
    print("MOON NAKSHATRA & PADA REPORT (LAHIRI SIDEREAL)")
    print("-" * 80)
    start_pos = nakshatra_report.start_position
    end_pos = nakshatra_report.end_position
    print(f"At FROM time ({format_time_hhmmss(query_start)}):")
    print(f"  Nakshatra: {start_pos.nakshatra_name} (Pada {start_pos.pada}), Ruler: {start_pos.nakshatra_ruler}")
    print(f"  Longitude: {start_pos.formatted_longitude} ({start_pos.longitude_deg:.4f}°)")

    if nakshatra_report.transitions:
        print("\nTransitions detected during selected interval:")
        for idx, tr in enumerate(nakshatra_report.transitions, start=1):
            event_lbl = "Nakshatra & Pada Change" if tr.is_nakshatra_change else "Pada Change"
            print(f"  [{idx}] {format_time_hhmmss(tr.transition_time)}: {tr.from_nakshatra} P{tr.from_pada} -> {tr.to_nakshatra} P{tr.to_pada} ({event_lbl})")
    else:
        print("\nNo Nakshatra or Pada boundary changes occurred during this interval.")

    print(f"\nAt TO time ({format_time_hhmmss(query_end)}):")
    print(f"  Nakshatra: {end_pos.nakshatra_name} (Pada {end_pos.pada}), Ruler: {end_pos.nakshatra_ruler}")
    print(f"  Longitude: {end_pos.formatted_longitude} ({end_pos.longitude_deg:.4f}°)")

    # Horas and Sukshma Horas Summary
    print("\n" + "=" * 80)
    print("PLANETARY HORAS & 7-PART SUKSHMA HORAS (PREVIEW)")
    print("=" * 80)

    for h_idx, hora in enumerate(horas, start=1):
        print(f"\n[{h_idx}] {hora.title}")
        print(f"    Time Range: {format_time_hhmmss(hora.start_time)} to {format_time_hhmmss(hora.end_time)}")
        print(f"    Duration:   {format_duration(hora.duration_seconds)} | Weekday: {hora.weekday_name}")
        print("    " + "-" * 72)
        print(f"    {'Subdivision':<15} {'Exact Time Range':<22} {'Minutes Active':<30}")
        print("    " + "-" * 72)

        eff_start = max(hora.start_time, query_start)
        eff_end = min(hora.end_time, query_end)

        for sub in hora.sukshma_horas:
            sub_time_str = f"{format_time_hhmmss(sub.start_time)}–{format_time_hhmmss(sub.end_time)}"
            # Clock minutes
            active_mins = [m_int for _, _, m_int in sub.get_overlapping_clock_minutes(eff_start, eff_end)]
            if active_mins:
                mins_str = ", ".join(f"{m:02d}" for m in active_mins)
            else:
                mins_str = "(Outside interval)"

            print(f"    {sub.display_name:<15} {sub_time_str:<22} {mins_str}")

    print("\n" + "=" * 80)


def run_app():
    """Main execution workflow."""
    print_banner()

    # Initialize Swiss Ephemeris
    init_info = init_swiss_ephemeris()
    print(f"Swiss Ephemeris Initialized: {init_info['ayanamsha']} | Engine: {init_info['engine']}\n")

    # Step 1: Select Location
    location = prompt_location_interactive()

    # Step 2: Enter Date and Time Range
    start_dt, end_dt = prompt_date_and_time_range()

    print("\nCalculating astronomical Horas and Sukshma subdivisions...")

    # Step 3: Calculate Horas & Sukshma Horas
    horas = get_horas_for_interval(start_dt, end_dt, location)

    # Step 4: Calculate Nakshatra Report
    nakshatra_report = calculate_nakshatra_report(start_dt, end_dt)

    # Step 5: Terminal Summary Preview
    display_terminal_summary(location, start_dt, end_dt, horas, nakshatra_report)

    # Step 6: Export to Excel
    print("Generating Excel report...")
    saved_file_path = export_to_excel(
        horas=horas,
        nakshatra_report=nakshatra_report,
        loc=location,
        query_start=start_dt,
        query_end=end_dt,
    )

    print("\n" + "=" * 80)
    print("SUCCESS! EXCEL WORKBOOK SAVED:")
    print(f"Path: {saved_file_path}")
    print("=" * 80)
    print("You can open this file in Microsoft Excel or VS Code Excel Viewer to view the")
    print("complete spreadsheet-style horizontal minute table with full styling.\n")


if __name__ == "__main__":
    try:
        run_app()
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user. Exiting.")
        sys.exit(0)
    except Exception as exc:
        print(f"\n[Unexpected Error] {exc}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
