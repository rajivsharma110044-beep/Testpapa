"""Hierarchy, precision, overlap, transitions and identical export coverage."""

import io
import unittest
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from hora_calculator.config import PLANET_CHALDEAN_ORDER
from hora_calculator.hora_calculator import get_vedic_day_horas, get_horas_for_interval
from hora_calculator.location_manager import get_location_by_preset_id
from hora_calculator.sub_sub_hora import sub_sub_hora_rows, table_values, round_to_second
from hora_calculator.sukshma_hora import calculate_sukshma_horas, calculate_sub_sub_horas, get_chaldean_index
from hora_calculator.time_utils import IST_TZ, parse_date_and_time_range
from web_app import app


class TestSubSubHora(unittest.TestCase):
    def test_all_rulers_precision_and_exact_parent_coverage(self):
        start = datetime(2026, 10, 19, 8, 0, 0, 153617, tzinfo=IST_TZ)
        for planet in PLANET_CHALDEAN_ORDER:
            for duration in (3600, 3468.4236, 3891.123457):
                with self.subTest(planet=planet["vedic"], duration=duration):
                    end = start + timedelta(seconds=duration)
                    parents = calculate_sukshma_horas(start, end, planet["vedic"])
                    self.assertEqual(len(parents), 7)
                    all_children = []
                    for parent in parents:
                        children = calculate_sub_sub_horas(parent.start_time, parent.end_time, parent.ruler_vedic)
                        self.assertEqual(len(children), 7)
                        self.assertEqual(children[0].ruler_vedic, parent.ruler_vedic)
                        self.assertEqual(children[0].start_time, parent.start_time)
                        self.assertEqual(children[-1].end_time, parent.end_time)
                        offset = get_chaldean_index(parent.ruler_vedic)
                        for index, child in enumerate(children):
                            self.assertEqual(child.ruler_vedic, PLANET_CHALDEAN_ORDER[(offset + index) % 7]["vedic"])
                            expected = parent.start_time + (parent.end_time - parent.start_time) * (index / 7)
                            self.assertLessEqual(abs((child.start_time - expected).total_seconds()), 0.000001)
                            self.assertAlmostEqual(child.duration_seconds, duration / 49, places=5)
                        all_children.extend(children)
                    self.assertEqual(len(all_children), 49)
                    self.assertEqual(all_children[0].start_time, start)
                    self.assertEqual(all_children[-1].end_time, end)
                    for left, right in zip(all_children, all_children[1:]):
                        self.assertEqual(left.end_time, right.start_time)
                    self.assertTrue(any(child.start_time.microsecond for child in all_children))

    def test_invalid_parents(self):
        start = datetime(2026, 10, 19, tzinfo=IST_TZ)
        for end, ruler in [(start, "Chandra"), (start - timedelta(seconds=1), "Chandra"), (start + timedelta(minutes=5), "invalid")]:
            with self.assertRaises(ValueError):
                calculate_sub_sub_horas(start, end, ruler)

    def test_rounding_only_at_display_and_midnight_carry(self):
        start = datetime(2026, 10, 19, 23, 59, 59, 500000, tzinfo=IST_TZ)
        self.assertEqual(round_to_second(start), datetime(2026, 10, 20, tzinfo=IST_TZ))
        self.assertEqual(round_to_second(start - timedelta(microseconds=1)).second, 59)

    def test_real_solar_hierarchy_all_locations_and_transitions(self):
        for location in ("1", "2", "3", "4"):
            loc = get_location_by_preset_id(location)
            horas = get_vedic_day_horas(date(2026, 10, 19), loc)
            rows = sub_sub_hora_rows(horas, horas[0].start_time, horas[-1].end_time)
            self.assertEqual(len(rows), 24 * 49)
            for left, right in zip(rows, rows[1:]):
                self.assertEqual(left["end_iso"], right["start_iso"])
            for transition in (horas[0].start_time, horas[12].start_time, horas[-1].end_time):
                start, end = transition - timedelta(minutes=2), transition + timedelta(minutes=2)
                subset = sub_sub_hora_rows(get_horas_for_interval(start, end, loc), start, end)
                for left, right in zip(subset, subset[1:]):
                    if left["main_start_iso"] == right["main_start_iso"]:
                        self.assertEqual(left["end_iso"], right["start_iso"])
                    else:
                        # Adjacent Vedic days inherit the existing engine's
                        # independently solved sunrise (within 0.1 ms).
                        delta = datetime.fromisoformat(right["start_iso"]) - datetime.fromisoformat(left["end_iso"])
                        self.assertLessEqual(abs(delta.total_seconds()), 0.0001)
                        self.assertEqual(left["end_time"], right["start_time"])
                self.assertLessEqual(datetime.fromisoformat(subset[0]["start_iso"]), start)
                self.assertGreaterEqual(datetime.fromisoformat(subset[-1]["end_iso"]), end)

    def test_partial_overlap_and_half_open_filter(self):
        loc = get_location_by_preset_id("1")
        hora = get_vedic_day_horas(date(2026, 10, 19), loc)[0]
        rows = sub_sub_hora_rows([hora], hora.start_time, hora.end_time)
        start = datetime.fromisoformat(rows[2]["start_iso"])
        end = datetime.fromisoformat(rows[4]["end_iso"])
        exact = sub_sub_hora_rows([hora], start, end)
        self.assertEqual(exact, rows[2:5])
        partial = sub_sub_hora_rows([hora], start + timedelta(seconds=13), end - timedelta(seconds=17))
        self.assertEqual(partial, exact)

    def test_midnight_query(self):
        start, end = parse_date_and_time_range("2026-10-19", "23:58", "00:02")
        loc = get_location_by_preset_id("1")
        rows = sub_sub_hora_rows(get_horas_for_interval(start, end, loc), start, end)
        self.assertEqual(end.date(), date(2026, 10, 20))
        self.assertTrue(any(row["start_date"] == "2026-10-20" for row in rows))
        for left, right in zip(rows, rows[1:]):
            self.assertEqual(left["end_iso"], right["start_iso"])


class TestSubSubWeb(unittest.TestCase):
    client = TestClient(app)
    payload = {"date_str": "2026-10-19", "from_time": "22:00", "to_time": "02:00", "location_id": "1"}

    def test_preview_excel_pdf_identical_and_portrait(self):
        # pypdf is a development-only inspection dependency, not required by the app.
        try:
            from pypdf import PdfReader
        except ImportError:
            self.skipTest("Install requirements-dev.txt to inspect PDF exports")

        response = self.client.post("/api/sub-sub-hora", json=self.payload)
        self.assertEqual(response.status_code, 200)
        rows = response.json()["rows"]
        expected = table_values(rows)
        self.assertGreater(len(expected), 100)
        excel = self.client.post("/api/download/sub-sub-excel", json=self.payload)
        self.assertEqual(excel.status_code, 200)
        ws = load_workbook(io.BytesIO(excel.content)).active
        self.assertEqual(list(ws.values)[1:], [tuple(values) for values in expected])
        self.assertEqual(ws.page_setup.orientation, "portrait")
        self.assertEqual(str(ws.page_setup.paperSize), str(ws.PAPERSIZE_A4))
        self.assertEqual(ws.page_setup.fitToHeight, 0)
        self.assertEqual(ws.print_title_rows, "$1:$1")
        self.assertEqual(ws["B2"].fill.patternType, None)
        self.assertEqual(ws["A2"].border.left.style, "thin")
        pdf = self.client.post("/api/download/sub-sub-pdf", json=self.payload)
        self.assertEqual(pdf.status_code, 200)
        reader = PdfReader(io.BytesIO(pdf.content))
        self.assertGreater(len(reader.pages), 1)
        pdf_values = []
        for page in reader.pages:
            self.assertAlmostEqual(float(page.mediabox.width), 595.2756, places=2)
            self.assertAlmostEqual(float(page.mediabox.height), 841.8898, places=2)
            lines = page.extract_text().splitlines()
            self.assertEqual(lines[:5], ["Main Hora", "Sub-Hora", "Sub-Sub Hora", "Start Time", "End Time"])
            values = lines[5:]
            self.assertEqual(len(values) % 5, 0)
            pdf_values.extend([values[index:index + 5] for index in range(0, len(values), 5)])
        self.assertEqual(pdf_values, expected)

    def test_invalid_inputs_and_alias(self):
        for endpoint in ("/api/sub-sub-hora", "/api/download/sub-sub-excel", "/api/download/sub-sub-pdf"):
            for key, value in (("date_str", "invalid"), ("location_id", "999"), ("from_time", "25:00")):
                payload = dict(self.payload, **{key: value})
                self.assertIn(self.client.post(endpoint, json=payload).status_code, (400, 422))
        self.assertEqual(self.client.post("/sub-sub-hora", json=self.payload).status_code, 200)

    def test_frontend_copies_and_new_tab(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        for name in ("index.html", "app.js", "style.css"):
            original = (root / name).read_bytes()
            for folder in ("static", "public", "public/static"):
                self.assertEqual(original, (root / folder / name).read_bytes())
        self.assertIn("Sub-Sub Hora", self.client.get("/").text)


if __name__ == "__main__":
    unittest.main()
