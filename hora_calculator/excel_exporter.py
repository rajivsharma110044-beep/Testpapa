"""
Excel exporter for Vedic Hora and Sukshma Hora calculations.
Generates an executive, spreadsheet-style .xlsx workbook using openpyxl,
faithfully matching the reference screenshot layout:
- Column A: Subdivision name (vertically centered).
- Column B: Subdivision start and end time (vertically centered).
- Columns C onwards: Individual minute boxes starting at Column C for every subdivision row.
- Minute numbers aligned at the top of each cell with ample blank writing space below.
- Clear thin borders, white writing area backgrounds, and soft planetary tints.
- Full A4 Portrait page setup, margins, print titles, page breaks, and footers.
- Supports both HANDWRITING MODE (default) and COMPACT MODE.
- Automatically exports to PDF via Excel COM when available on Windows.
"""

from datetime import datetime
import os
import sys
from typing import List, Dict, Any, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.pagebreak import Break

from .config import (
    DEFAULT_TIMEZONE,
    PRINT_MODE,
    HANDWRITING_ROW_HEIGHT,
    COMPACT_ROW_HEIGHT,
    MINUTE_COL_WIDTH,
    HORAS_PER_PAGE,
)
from .hora_calculator import Hora
from .location_manager import Location
from .nakshatra import NakshatraReport
from .time_utils import format_time_hhmmss, format_time_hhmm, format_duration, get_overlapping_clock_minutes

# Soft pastel background tints for planets
PLANET_PASTEL_FILLS = {
    "Chandra": "EBF8FF",  # Soft Sky Blue
    "Shani": "EDF2F7",    # Soft Slate Grey
    "Guru": "FEFCBF",     # Soft Goldenrod
    "Mangal": "FFF5F5",   # Soft Coral Rose
    "Surya": "FFFAF0",    # Soft Warm Amber
    "Shukra": "E6FFFA",   # Soft Mint Teal
    "Budh": "F0FFF4",     # Soft Spring Green
}

# Richer banner background tints for Hora headers
PLANET_HEADER_FILLS = {
    "Chandra": "BEE3F8",  # Sky Blue accent
    "Shani": "CBD5E0",    # Slate accent
    "Guru": "FAF089",     # Gold accent
    "Mangal": "FEB2B2",   # Coral accent
    "Surya": "FBD38D",    # Warm Amber accent
    "Shukra": "B2F5EA",   # Mint Teal accent
    "Budh": "9AE6B4",     # Green accent
}


def _create_borders():
    thin_side = Side(style="thin", color="A0AEC0")
    medium_side = Side(style="medium", color="4A5568")
    double_side = Side(style="double", color="2D3748")

    box_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    header_border = Border(left=thin_side, right=thin_side, top=medium_side, bottom=medium_side)
    bottom_double_border = Border(bottom=double_side)
    return box_border, header_border, bottom_double_border


def export_to_excel(
    horas: List[Hora],
    nakshatra_report: NakshatraReport,
    loc: Location,
    query_start: datetime,
    query_end: datetime,
    output_dir: Optional[str] = None,
    print_mode: str = PRINT_MODE,
) -> str:
    """
    Exports calculated Horas and Sukshma Horas into an executive-styled Excel worksheet
    strictly matching the reference photo layout and A4 portrait printing specifications.
    Returns the absolute path of the generated .xlsx workbook.
    """
    wb = openpyxl.Workbook()
    box_border, header_border, bottom_double_border = _create_borders()
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

    # Determine row height and settings based on mode
    is_handwriting = print_mode.upper() == "HANDWRITING"
    sub_row_height = HANDWRITING_ROW_HEIGHT if is_handwriting else COMPACT_ROW_HEIGHT

    # ----------------------------------------------------
    # Sheet 1: Hora Schedule (Simple Continuous Table)
    # ----------------------------------------------------
    ws_hora = wb.active
    ws_hora.title = "Hora & Sukshma Schedule"
    ws_hora.views.sheetView[0].showGridLines = True

    # Row 1: Simple Column Headings
    # Column A: Subdivision
    # Column B: Time
    # Columns C onwards: Individual minute boxes
    ws_hora.cell(row=1, column=1, value="Subdivision")
    ws_hora.cell(row=1, column=1).font = Font(name="Segoe UI", size=10, bold=True, color="1A202C")
    ws_hora.cell(row=1, column=1).alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_hora.cell(row=1, column=1).border = box_border

    ws_hora.cell(row=1, column=2, value="Time")
    ws_hora.cell(row=1, column=2).font = Font(name="Segoe UI", size=10, bold=True, color="1A202C")
    ws_hora.cell(row=1, column=2).alignment = Alignment(horizontal="center", vertical="center")
    ws_hora.cell(row=1, column=2).border = box_border

    ws_hora.row_dimensions[1].height = 20

    current_row = 1
    max_col_used = 2

    # Render All Consecutive Subdivisions within [query_start, query_end]
    # No main Hora heading rows, no metadata banners, no blank separator rows.
    for hora in horas:
        for sub in hora.sukshma_horas:
            # Include only subdivisions overlapping the requested time range
            if sub.end_time <= query_start or sub.start_time >= query_end:
                continue

            current_row += 1

            # Colour only the main Hora ruler:
            # The 1st subdivision (subdivision_index == 1) represents the main Hora ruler.
            # Highlight only Column A with the subtle pastel tint; keep all other cells white.
            is_main_ruler = (sub.subdivision_index == 1)
            if is_main_ruler:
                tint = PLANET_PASTEL_FILLS.get(sub.ruler_vedic, "FEFCBF")
                sub_fill = PatternFill(start_color=tint, end_color=tint, fill_type="solid")
            else:
                sub_fill = white_fill

            # Column A: Subdivision name (vertically centered, bold)
            c1 = ws_hora.cell(row=current_row, column=1, value=sub.display_name)
            c1.font = Font(name="Segoe UI", size=10, bold=True, color="1A202C")
            c1.fill = sub_fill
            c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
            c1.border = box_border

            # Column B: Full subdivision start and end time (vertically centered)
            time_display = f"{format_time_hhmm(sub.start_time)}–{format_time_hhmm(sub.end_time)}"
            c2 = ws_hora.cell(row=current_row, column=2, value=time_display)
            c2.font = Font(name="Segoe UI", size=9.5, color="2D3748")
            c2.fill = white_fill
            c2.alignment = Alignment(horizontal="center", vertical="center")
            c2.border = box_border

            # Columns C onwards: Individual minute boxes starting at Column C
            eff_start = max(sub.start_time, query_start)
            eff_end = min(sub.end_time, query_end)
            sub_minutes = get_overlapping_clock_minutes(eff_start, eff_end)

            for box_idx, (min_dt, min_label, min_int) in enumerate(sub_minutes):
                col_idx = 3 + box_idx  # Column C = 3, D = 4, etc.
                cell = ws_hora.cell(row=current_row, column=col_idx)
                # Format as 2-digit number (e.g. 15, 16, ..., 59, 00, 01)
                cell.value = f"{min_int:02d}"
                cell.font = Font(name="Segoe UI", size=9.5, bold=True, color="1A202C")
                cell.alignment = Alignment(horizontal="center", vertical="top")
                cell.fill = white_fill
                cell.border = box_border
                max_col_used = max(max_col_used, col_idx)

            ws_hora.row_dimensions[current_row].height = sub_row_height

    # Complete header border across minute columns
    for col_i in range(3, max_col_used + 1):
        cell_h = ws_hora.cell(row=1, column=col_i)
        cell_h.border = box_border

    # ----------------------------------------------------
    # Column Widths
    # ----------------------------------------------------
    ws_hora.column_dimensions["A"].width = 16
    ws_hora.column_dimensions["B"].width = 14
    for col_i in range(3, max_col_used + 2):
        col_letter = get_column_letter(col_i)
        ws_hora.column_dimensions[col_letter].width = MINUTE_COL_WIDTH

    # ----------------------------------------------------
    # Page Setup & A4 Portrait Printing Specifications
    # ----------------------------------------------------
    ws_hora.page_setup.paperSize = ws_hora.PAPERSIZE_A4
    ws_hora.page_setup.orientation = ws_hora.ORIENTATION_PORTRAIT
    ws_hora.page_margins.left = 0.25
    ws_hora.page_margins.right = 0.25
    ws_hora.page_margins.top = 0.35
    ws_hora.page_margins.bottom = 0.35
    ws_hora.page_margins.header = 0.2
    ws_hora.page_margins.footer = 0.2
    ws_hora.print_options.horizontalCentered = True
    ws_hora.print_options.verticalCentered = False

    # Repeat Row 1 headings (Subdivision, Time) on subsequent printed pages
    ws_hora.print_title_rows = "1:1"

    # Print footer: Date in center, Page &P of &N on right
    date_str = query_start.strftime("%Y-%m-%d")
    ws_hora.oddFooter.left.text = "Vedic Sukshma Hora Schedule"
    ws_hora.oddFooter.center.text = f"Date: {date_str}"
    ws_hora.oddFooter.right.text = "Page &P of &N"

    # Explicit Print Area
    max_col_letter = get_column_letter(max_col_used)
    ws_hora.print_area = f"A1:{max_col_letter}{current_row}"

    # Page scaling: Fit single-page width, allow multi-page height in Handwriting mode
    ws_hora.page_setup.fitToPage = True
    ws_hora.page_setup.fitToWidth = 1
    if is_handwriting:
        ws_hora.page_setup.fitToHeight = 0
    else:
        ws_hora.page_setup.fitToHeight = 1
    ws_hora.sheet_properties.pageSetUpPr.fitToPage = True

    # Freeze panes on C2: Row 1 stays pinned vertically, Columns A & B pinned horizontally
    ws_hora.freeze_panes = "C2"

    # ----------------------------------------------------
    # Sheet 2: Nakshatra & Moon Report
    # ----------------------------------------------------
    ws_nak = wb.create_sheet(title="Moon Nakshatra Report")
    ws_nak.views.sheetView[0].showGridLines = True

    ws_nak.merge_cells("A1:G1")
    nak_title = ws_nak["A1"]
    nak_title.value = "MOON NAKSHATRA & PADA REPORT (LAHIRI SIDEREAL)"
    nak_title.font = Font(name="Segoe UI", size=14, bold=True, color="FFFFFF")
    nak_title.fill = PatternFill(start_color="2B6CB0", end_color="2B6CB0", fill_type="solid")
    nak_title.alignment = Alignment(horizontal="center", vertical="center")
    ws_nak.row_dimensions[1].height = 28

    ws_nak.cell(row=3, column=1, value="At FROM Time:").font = Font(name="Segoe UI", size=10, bold=True)
    ws_nak.cell(row=3, column=2, value=f"{format_time_hhmmss(nakshatra_report.start_time)}")
    ws_nak.cell(row=3, column=3, value=f"Nakshatra: {nakshatra_report.start_position.display_title}")
    ws_nak.cell(row=3, column=4, value=f"Moon Longitude: {nakshatra_report.start_position.formatted_longitude}")
    ws_nak.cell(row=3, column=5, value=f"Ruler: {nakshatra_report.start_position.nakshatra_ruler}")

    ws_nak.cell(row=4, column=1, value="At TO Time:").font = Font(name="Segoe UI", size=10, bold=True)
    ws_nak.cell(row=4, column=2, value=f"{format_time_hhmmss(nakshatra_report.end_time)}")
    ws_nak.cell(row=4, column=3, value=f"Nakshatra: {nakshatra_report.end_position.display_title}")
    ws_nak.cell(row=4, column=4, value=f"Moon Longitude: {nakshatra_report.end_position.formatted_longitude}")
    ws_nak.cell(row=4, column=5, value=f"Ruler: {nakshatra_report.end_position.nakshatra_ruler}")

    ws_nak.cell(row=6, column=1, value="CHRONOLOGICAL NAKSHATRA & PADA PERIODS").font = Font(name="Segoe UI", size=11, bold=True, color="2D3748")
    span_headers = ["Span #", "Nakshatra", "Pada", "Start Time", "End Time", "Duration (min)"]
    for idx, h_text in enumerate(span_headers, start=1):
        c = ws_nak.cell(row=7, column=idx, value=h_text)
        c.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill(start_color="4A5568", end_color="4A5568", fill_type="solid")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = header_border

    s_row = 8
    for idx, span in enumerate(nakshatra_report.spans, start=1):
        ws_nak.cell(row=s_row, column=1, value=idx).alignment = Alignment(horizontal="center")
        ws_nak.cell(row=s_row, column=2, value=span.nakshatra_name)
        ws_nak.cell(row=s_row, column=3, value=span.pada).alignment = Alignment(horizontal="center")
        ws_nak.cell(row=s_row, column=4, value=format_time_hhmmss(span.start_time)).alignment = Alignment(horizontal="center")
        ws_nak.cell(row=s_row, column=5, value=format_time_hhmmss(span.end_time)).alignment = Alignment(horizontal="center")
        ws_nak.cell(row=s_row, column=6, value=f"{span.duration_seconds / 60.0:.1f} min").alignment = Alignment(horizontal="center")
        for col_i in range(1, 7):
            ws_nak.cell(row=s_row, column=col_i).border = box_border
        s_row += 1

    s_row += 2
    ws_nak.cell(row=s_row, column=1, value="DETECTED TRANSITIONS (EXACT TIMINGS)").font = Font(name="Segoe UI", size=11, bold=True, color="2D3748")
    s_row += 1

    if nakshatra_report.transitions:
        trans_headers = ["Event #", "Exact Transition Time", "From Position", "To Position", "Boundary Longitude", "Event Type"]
        for idx, h_text in enumerate(trans_headers, start=1):
            c = ws_nak.cell(row=s_row, column=idx, value=h_text)
            c.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
            c.fill = PatternFill(start_color="2C5282", end_color="2C5282", fill_type="solid")
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = header_border
        s_row += 1

        for idx, tr in enumerate(nakshatra_report.transitions, start=1):
            ws_nak.cell(row=s_row, column=1, value=idx).alignment = Alignment(horizontal="center")
            ws_nak.cell(row=s_row, column=2, value=format_time_hhmmss(tr.transition_time)).alignment = Alignment(horizontal="center")
            ws_nak.cell(row=s_row, column=3, value=f"{tr.from_nakshatra} (Pada {tr.from_pada})")
            ws_nak.cell(row=s_row, column=4, value=f"{tr.to_nakshatra} (Pada {tr.to_pada})")
            ws_nak.cell(row=s_row, column=5, value=f"{tr.boundary_longitude_deg:.4f}°").alignment = Alignment(horizontal="center")
            ws_nak.cell(row=s_row, column=6, value="Nakshatra & Pada Change" if tr.is_nakshatra_change else "Pada Change")
            for col_i in range(1, 7):
                ws_nak.cell(row=s_row, column=col_i).border = box_border
            s_row += 1
    else:
        ws_nak.cell(row=s_row, column=1, value="No Nakshatra or Pada boundary transitions occurred during this specific interval.").font = Font(name="Segoe UI", size=10, italic=True, color="718096")
        s_row += 1

    ws_nak.column_dimensions["A"].width = 12
    ws_nak.column_dimensions["B"].width = 24
    ws_nak.column_dimensions["C"].width = 24
    ws_nak.column_dimensions["D"].width = 24
    ws_nak.column_dimensions["E"].width = 22
    ws_nak.column_dimensions["F"].width = 26

    # Page Setup for Nakshatra Sheet (A4 Portrait)
    ws_nak.page_setup.paperSize = ws_nak.PAPERSIZE_A4
    ws_nak.page_setup.orientation = ws_nak.ORIENTATION_PORTRAIT
    ws_nak.page_setup.fitToPage = True
    ws_nak.page_setup.fitToWidth = 1
    ws_nak.page_setup.fitToHeight = 0

    # ----------------------------------------------------
    # Save Workbook
    # ----------------------------------------------------
    if output_dir is None:
        output_dir = os.getcwd()

    base_filename = f"Hora_Report_{date_str}.xlsx"
    target_path = os.path.join(output_dir, base_filename)

    counter = 1
    while True:
        try:
            wb.save(target_path)
            break
        except PermissionError:
            target_path = os.path.join(output_dir, f"Hora_Report_{date_str}_{counter}.xlsx")
            counter += 1

    abs_xlsx_path = os.path.abspath(target_path)

    # Optional automatic PDF rendering if Excel is available on Windows
    try:
        render_to_pdf(abs_xlsx_path)
    except Exception:
        pass

    return abs_xlsx_path


def render_to_pdf(xlsx_path: str) -> Optional[str]:
    """
    Renders the exported .xlsx workbook to a high-quality printable PDF using Excel COM
    (available natively on Windows when Microsoft Excel is installed) strictly in Portrait orientation.
    Returns the absolute path of the generated .pdf file, or None if unavailable.
    """
    if sys.platform != "win32":
        return None

    try:
        import win32com.client
        pdf_path = os.path.splitext(xlsx_path)[0] + ".pdf"

        excel = win32com.client.Dispatch("Excel.Application")
        excel.Visible = False
        excel.DisplayAlerts = False

        wb = excel.Workbooks.Open(os.path.abspath(xlsx_path))
        # Ensure PageSetup is explicitly Portrait (xlPortrait = 1, xlPaperA4 = 9)
        ws_schedule = wb.Worksheets("Hora & Sukshma Schedule")
        ws_schedule.PageSetup.Orientation = 1  # xlPortrait
        ws_schedule.PageSetup.PaperSize = 9    # xlPaperA4
        ws_schedule.PageSetup.Zoom = False
        ws_schedule.PageSetup.FitToPagesWide = 1
        ws_schedule.PageSetup.FitToPagesTall = False

        # Export Sheet 1 (the printable schedule) directly to PDF in Portrait
        ws_schedule.ExportAsFixedFormat(0, os.path.abspath(pdf_path))
        wb.Close(False)
        excel.Quit()

        if os.path.exists(pdf_path):
            return os.path.abspath(pdf_path)
    except Exception:
        pass

    return None
