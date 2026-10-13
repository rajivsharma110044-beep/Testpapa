"""
Unit tests for excel_exporter.py.
Validates generation of styled .xlsx workbook, sheets, minute grids, and Nakshatra reports.
"""

import unittest
import os
from datetime import datetime
import openpyxl

from hora_calculator.location_manager import get_location_by_preset_id
from hora_calculator.hora_calculator import get_horas_for_interval
from hora_calculator.nakshatra import calculate_nakshatra_report
from hora_calculator.excel_exporter import export_to_excel
from hora_calculator.time_utils import IST_TZ


class TestExcelExporter(unittest.TestCase):
    def setUp(self):
        self.delhi = get_location_by_preset_id("1")
        self.start_dt = datetime(2026, 10, 13, 8, 0, 0, tzinfo=IST_TZ)
        self.end_dt = datetime(2026, 10, 13, 12, 0, 0, tzinfo=IST_TZ)
        self.horas = get_horas_for_interval(self.start_dt, self.end_dt, self.delhi)
        self.nak_report = calculate_nakshatra_report(self.start_dt, self.end_dt)
        self.test_dir = os.path.join(os.path.dirname(__file__), "scratch")
        os.makedirs(self.test_dir, exist_ok=True)
        self.generated_file = None

    def tearDown(self):
        if self.generated_file and os.path.exists(self.generated_file):
            try:
                os.remove(self.generated_file)
            except Exception:
                pass
            pdf_path = os.path.splitext(self.generated_file)[0] + ".pdf"
            if os.path.exists(pdf_path):
                try:
                    os.remove(pdf_path)
                except Exception:
                    pass

    def test_export_and_workbook_structure(self):
        self.generated_file = export_to_excel(
            horas=self.horas,
            nakshatra_report=self.nak_report,
            loc=self.delhi,
            query_start=self.start_dt,
            query_end=self.end_dt,
            output_dir=self.test_dir,
        )

        self.assertTrue(os.path.exists(self.generated_file))

        # Re-open workbook using openpyxl
        wb = openpyxl.load_workbook(self.generated_file)
        sheet_names = wb.sheetnames

        self.assertIn("Hora & Sukshma Schedule", sheet_names)
        self.assertIn("Moon Nakshatra Report", sheet_names)

        ws_hora = wb["Hora & Sukshma Schedule"]

        # Row 1 must have simple column headers: Subdivision in A1, Time in B1
        self.assertEqual(ws_hora["A1"].value, "Subdivision")
        self.assertEqual(ws_hora["B1"].value, "Time")

        # Check freeze panes: C2 (pins Row 1 and Columns A-B)
        self.assertEqual(ws_hora.freeze_panes, "C2")

        # Row 2 onwards: consecutive subdivisions starting directly in Row 2
        first_sub_name = ws_hora["A2"].value
        self.assertIsNotNone(first_sub_name)
        self.assertTrue(any(first_sub_name.startswith(f"{i}. ") for i in range(1, 8)))

        # Verify that minute boxes restart from Column C on every subdivision row
        col_c_val = ws_hora["C2"].value
        self.assertIsNotNone(col_c_val)
        # Ensure minute box is formatted as 2-digit string
        self.assertTrue(len(str(col_c_val)) == 2)

        # Check max column used is compact (< 15, not 60 columns!)
        self.assertLessEqual(ws_hora.max_column, 15)

        # Verify A4 Portrait page setup
        self.assertEqual(str(ws_hora.page_setup.paperSize), str(ws_hora.PAPERSIZE_A4))
        self.assertEqual(ws_hora.page_setup.orientation, ws_hora.ORIENTATION_PORTRAIT)
        self.assertIn(ws_hora.print_title_rows, ["$1:$1", "1:1"])

        # Verify subtle tint on 1. [Planet] main Hora ruler vs white on others
        found_main_ruler = False
        found_other = False
        for r in range(2, ws_hora.max_row + 1):
            val = ws_hora.cell(row=r, column=1).value
            if val and str(val).startswith("1. "):
                found_main_ruler = True
                # Should have non-white fill
                fill_color = ws_hora.cell(row=r, column=1).fill.start_color.rgb
                self.assertIsNotNone(fill_color)
            elif val and any(str(val).startswith(f"{i}. ") for i in range(2, 8)):
                found_other = True
                fill_color = ws_hora.cell(row=r, column=1).fill.start_color.rgb
                # Should be white (00FFFFFF or FFFFFFFF)
                self.assertIn(str(fill_color), ["00FFFFFF", "FFFFFFFF", "None", None])

        self.assertTrue(found_main_ruler)
        self.assertTrue(found_other)

        # Verify Moon Nakshatra sheet contents
        ws_nak = wb["Moon Nakshatra Report"]
        self.assertIn("MOON NAKSHATRA", ws_nak["A1"].value)

        wb.close()


if __name__ == "__main__":
    unittest.main()
