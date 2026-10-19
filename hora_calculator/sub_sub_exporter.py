"""Simple A4 portrait reports, using the same rows as the web preview."""

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from .excel_exporter import PLANET_PASTEL_FILLS
from .sub_sub_hora import TABLE_COLUMNS, table_values


def export_sub_sub_excel(rows: list) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Sub-Sub Hora"
    ws.append(TABLE_COLUMNS)
    border = Border(**{edge: Side(style="thin", color="CBD5E1")
                       for edge in ("left", "right", "top", "bottom")})
    for values in table_values(rows):
        ws.append(values)
    for cells in ws:
        for cell in cells:
            cell.font = Font(name="Segoe UI", size=11, bold=cell.row == 1)
            cell.border = border
            cell.alignment = Alignment(vertical="center", horizontal="center")
        ws.row_dimensions[cells[0].row].height = 24
        if cells[0].row == 1:
            for cell in cells:
                cell.fill = PatternFill("solid", fgColor="F1F5F9")
        else:
            cells[0].fill = PatternFill(
                "solid", fgColor=PLANET_PASTEL_FILLS[cells[0].value]
            )
    for column, width in zip("ABCDE", (17, 17, 19, 17, 17)):
        ws.column_dimensions[column].width = width
    ws.freeze_panes = "A2"
    ws.print_title_rows = "1:1"
    ws.print_area = f"A1:E{ws.max_row}"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = ws.ORIENTATION_PORTRAIT
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = ws.page_margins.right = 0.3
    ws.oddFooter.right.text = "Page &P of &N"
    result = io.BytesIO()
    wb.save(result)
    return result.getvalue()


def export_sub_sub_pdf(rows: list) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import LongTable, SimpleDocTemplate, TableStyle

    result = io.BytesIO()
    doc = SimpleDocTemplate(
        result, pagesize=A4, leftMargin=28, rightMargin=28,
        topMargin=28, bottomMargin=28, title="Sub-Sub Hora (IST)"
    )
    table = LongTable(
        [list(TABLE_COLUMNS)] + table_values(rows),
        colWidths=[104, 104, 115, 108, 108], repeatRows=1,
        splitByRow=1, hAlign="CENTER",
    )
    styles = [
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]
    for index, row in enumerate(rows, 1):
        styles.append(("BACKGROUND", (0, index), (0, index),
                       colors.HexColor("#" + PLANET_PASTEL_FILLS[row["main_hora"]])))
    table.setStyle(TableStyle(styles))
    doc.build([table])
    return result.getvalue()
