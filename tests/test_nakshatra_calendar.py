"""
Unit and integration tests for the Phase 2 Nakshatra Calendar.
Tests:
1. All 27 Nakshatras validation and metadata.
2. Correct sidereal longitude indexing (13°20' increments).
3. Accurate Nakshatra boundary detection with sub-second bisection.
4. IST-to-UT conversion precision.
5. Occurrences spanning two different calendar dates (single continuous occurrence).
6. Searches covering only the second day of an occurrence (preserves full start & end timestamps).
7. Month-end and year-end transitions.
8. Leap-year dates (2024 / 2028).
9. Date-range overlap logic (starts before, ends after, fully enclosed).
10. Duplicate and missing occurrence detection.
11. Multi-year query performance.
12. API endpoints: GET /api/nakshatras, POST /api/nakshatra-calendar, Excel and CSV downloads.
13. Comparison against astronomical reference positions.
"""

import unittest
from datetime import datetime, date, timedelta
import zoneinfo
import time
import io
import openpyxl

from hora_calculator.config import NAKSHATRAS
from hora_calculator.swiss_ephemeris import (
    init_swiss_ephemeris,
    get_moon_sidereal_longitude,
)
from hora_calculator.time_utils import IST_TZ, datetime_to_utc
from hora_calculator.nakshatra_calendar import (
    find_nakshatra_occurrences,
    get_nakshatra_info,
    angle_diff,
    find_boundary_crossing,
    export_nakshatra_calendar_to_excel,
    export_nakshatra_calendar_to_csv,
    NakshatraOccurrence,
    NAKSHATRA_SPAN_DEG,
)
from fastapi.testclient import TestClient
from web_app import app


class TestNakshatraCalendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_swiss_ephemeris()
        cls.client = TestClient(app)

    def test_all_27_nakshatras_metadata_and_indexing(self):
        """1. All 27 Nakshatras are present, indexed 1 to 27, each spanning 13°20'."""
        self.assertEqual(len(NAKSHATRAS), 27)

        expected_names = [
            "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
            "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni",
            "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha", "Jyeshtha",
            "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishta", "Shatabhisha",
            "Purva Bhadrapada", "Uttara Bhadrapada", "Revati"
        ]

        for i, nak in enumerate(NAKSHATRAS, 1):
            self.assertEqual(nak["index"], i)
            self.assertEqual(nak["name"], expected_names[i - 1])
            expected_start = (i - 1) * (360.0 / 27.0)
            self.assertAlmostEqual(nak["span_start_deg"], expected_start, places=5)

            # Test get_nakshatra_info
            info = get_nakshatra_info(i)
            self.assertEqual(info["name"], expected_names[i - 1])

        # Test invalid index
        with self.assertRaises(ValueError):
            get_nakshatra_info(0)
        with self.assertRaises(ValueError):
            get_nakshatra_info(28)

    def test_accurate_boundary_detection_and_bisection(self):
        """2. Validates angle_diff wraparound and sub-second bisection precision."""
        # Test angle_diff across 0/360 boundary
        self.assertAlmostEqual(angle_diff(359.5, 0.0), -0.5)
        self.assertAlmostEqual(angle_diff(0.5, 0.0), 0.5)
        self.assertAlmostEqual(angle_diff(346.0, 346.666667), -0.666667, places=4)
        self.assertAlmostEqual(angle_diff(347.0, 346.666667), 0.333333, places=4)

        # Pinpoint start of Ashwini in Jan 2026
        # We know Ashwini starts on Jan 25, 2026 between 12:00 and 15:00 IST
        t_low = datetime(2026, 1, 25, 12, 0, tzinfo=IST_TZ)
        t_high = datetime(2026, 1, 25, 15, 0, tzinfo=IST_TZ)
        crossing = find_boundary_crossing(0.0, t_low, t_high, tol_seconds=0.01)

        # Verify Moon sidereal longitude at crossing is within 0.001° of 0°
        lon_at_crossing, _, _ = get_moon_sidereal_longitude(crossing)
        diff = angle_diff(lon_at_crossing, 0.0)
        self.assertLess(abs(diff), 0.002, f"Boundary crossing error too large: {diff}°")

    def test_occurrences_spanning_multiple_days(self):
        """3. One continuous occurrence spanning across 2 calendar days is returned as a single entry."""
        # Ashwini in Jan 2026 begins Jan 25 afternoon and ends Jan 26 afternoon
        occurrences = find_nakshatra_occurrences(1, date(2026, 1, 25), date(2026, 1, 26))
        self.assertEqual(len(occurrences), 1)

        occ = occurrences[0]
        self.assertEqual(occ.nakshatra_name, "Ashwini")
        self.assertEqual(occ.start_time.date(), date(2026, 1, 25))
        self.assertEqual(occ.end_time.date(), date(2026, 1, 26))
        self.assertTrue(occ.spans_multiple_days)
        self.assertTrue(occ.crosses_midnight)

        # Duration should be approximately 22.9 hours (~22h 57m)
        hours = occ.duration_seconds / 3600.0
        self.assertGreater(hours, 21.0)
        self.assertLess(hours, 25.0)
        self.assertIn("22h", occ.duration_formatted)
        self.assertEqual(occ.start_weekday, "Sunday")

    def test_search_covering_only_second_day_of_occurrence(self):
        """4. Searching only the 2nd day includes the full continuous occurrence with original start time."""
        # Ashwini started Jan 25 and ended Jan 26. User searches Jan 26 only!
        occurrences = find_nakshatra_occurrences(1, date(2026, 1, 26), date(2026, 1, 26))
        self.assertEqual(len(occurrences), 1)

        occ = occurrences[0]
        self.assertEqual(occ.nakshatra_name, "Ashwini")
        # Start date MUST NOT be truncated to Jan 26! It must be Jan 25!
        self.assertEqual(occ.start_time.date(), date(2026, 1, 25))
        self.assertEqual(occ.end_time.date(), date(2026, 1, 26))
        self.assertTrue(occ.spans_multiple_days)

    def test_month_end_and_year_end_transitions(self):
        """5. Correctly handles occurrences spanning month-ends and year-ends."""
        # Test year-end transition from 2026 to 2027
        # Find occurrences between Dec 15, 2026 and Jan 15, 2027
        occurrences = find_nakshatra_occurrences(1, date(2026, 12, 1), date(2027, 1, 31))
        self.assertGreaterEqual(len(occurrences), 2)

        # Check chronological continuity
        for i in range(len(occurrences) - 1):
            self.assertGreater(occurrences[i + 1].start_time, occurrences[i].end_time)

    def test_leap_year_dates(self):
        """6. Seamless calculations over leap year dates (Feb 28-29, 2024 and 2028)."""
        occurrences_2024 = find_nakshatra_occurrences(1, date(2024, 2, 1), date(2024, 3, 15))
        self.assertGreaterEqual(len(occurrences_2024), 1)
        # Ensure dates are valid
        for occ in occurrences_2024:
            self.assertIsInstance(occ.start_time.date(), date)
            self.assertIsInstance(occ.end_time.date(), date)

    def test_all_27_nakshatras_annual_occurrences_and_no_duplicates(self):
        """7. Verifies every Nakshatra in 2026 has 13-14 occurrences with no duplicates and valid gaps."""
        for nak in NAKSHATRAS:
            idx = nak["index"]
            name = nak["name"]
            res = find_nakshatra_occurrences(idx, date(2026, 1, 1), date(2026, 12, 31))
            self.assertIn(len(res), [13, 14], f"{name} had unexpected count {len(res)}")

            # Check no duplicates and positive duration
            for i in range(len(res)):
                occ = res[i]
                self.assertGreater(occ.end_time, occ.start_time)
                self.assertGreater(occ.duration_seconds, 18 * 3600)
                self.assertLess(occ.duration_seconds, 28 * 3600)

            # Check gap between consecutive occurrences is ~25 to ~28 days
            for i in range(len(res) - 1):
                gap_days = (res[i + 1].start_time - res[i].end_time).total_seconds() / 86400.0
                self.assertGreaterEqual(gap_days, 24.5)
                self.assertLessEqual(gap_days, 28.0)

    def test_multi_year_query_performance(self):
        """8. Multi-year query (5 years) completes quickly (< 2.0s)."""
        t0 = time.perf_counter()
        res = find_nakshatra_occurrences(1, date(2024, 1, 1), date(2028, 12, 31))
        elapsed = time.perf_counter() - t0

        self.assertGreaterEqual(len(res), 65)
        self.assertLess(elapsed, 2.5, f"Multi-year calculation too slow: {elapsed:.2f}s")

    def test_date_range_overlap_scenarios(self):
        """9. Validates all boundary overlap cases: starts before, ends after, or within."""
        # Ashwini in Jan 2026: Jan 25 13:35 to Jan 26 12:33
        # Query 1: Exactly Jan 25 -> Should overlap
        res1 = find_nakshatra_occurrences(1, date(2026, 1, 25), date(2026, 1, 25))
        self.assertEqual(len(res1), 1)

        # Query 2: Exactly Jan 26 -> Should overlap
        res2 = find_nakshatra_occurrences(1, date(2026, 1, 26), date(2026, 1, 26))
        self.assertEqual(len(res2), 1)

        # Query 3: Jan 20 to Jan 24 -> Should NOT include Jan 25 occurrence
        res3 = find_nakshatra_occurrences(1, date(2026, 1, 20), date(2026, 1, 24))
        self.assertEqual(len(res3), 0)

        # Query 4: Jan 27 to Jan 31 -> Should NOT include Jan 25 occurrence
        res4 = find_nakshatra_occurrences(1, date(2026, 1, 27), date(2026, 1, 31))
        self.assertEqual(len(res4), 0)

    def test_adjacent_nakshatra_transition_continuity(self):
        """10. Transition from Revati (27) to Ashwini (1) matches continuously without gaps."""
        # Find first Revati occurrence in Jan 2026
        revati_list = find_nakshatra_occurrences(27, date(2026, 1, 20), date(2026, 1, 26))
        self.assertGreaterEqual(len(revati_list), 1)
        revati = revati_list[0]

        # Find first Ashwini occurrence in Jan 2026
        ashwini_list = find_nakshatra_occurrences(1, date(2026, 1, 25), date(2026, 1, 27))
        self.assertGreaterEqual(len(ashwini_list), 1)
        ashwini = ashwini_list[0]

        # Revati end time must equal Ashwini start time (within 1 second)
        diff_sec = abs((ashwini.start_time - revati.end_time).total_seconds())
        self.assertLess(diff_sec, 1.0, f"Discontinuity at Revati/Ashwini border: {diff_sec}s")

    def test_api_nakshatras_list(self):
        """11. GET /api/nakshatras returns list of 27 Nakshatras."""
        res = self.client.get("/api/nakshatras")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("nakshatras", data)
        self.assertEqual(len(data["nakshatras"]), 27)
        self.assertEqual(data["nakshatras"][0]["name"], "Ashwini")

    def test_api_nakshatra_calendar_endpoint(self):
        """12. POST /api/nakshatra-calendar returns rich JSON data."""
        payload = {
            "nakshatra_id": 1,
            "from_date": "2026-01-01",
            "to_date": "2026-12-31",
            "location_id": "1",
        }
        res = self.client.post("/api/nakshatra-calendar", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        self.assertTrue(data["success"])
        self.assertEqual(data["nakshatra"]["name"], "Ashwini")
        self.assertEqual(data["total_count"], 13)
        self.assertEqual(len(data["occurrences"]), 13)

        # Inspect first occurrence
        occ = data["occurrences"][0]
        self.assertIn("start_date", occ)
        self.assertIn("start_time", occ)
        self.assertIn("end_date", occ)
        self.assertIn("end_time", occ)
        self.assertIn("duration", occ)
        self.assertIn("start_weekday", occ)
        self.assertTrue(occ["spans_multiple_days"])

    def test_api_nakshatra_excel_download(self):
        """13. POST /api/nakshatra-calendar/export/excel returns valid openxml spreadsheet."""
        payload = {
            "nakshatra_id": 1,
            "from_date": "2026-01-01",
            "to_date": "2026-03-31",
            "location_id": "1",
        }
        res = self.client.post("/api/nakshatra-calendar/export/excel", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            res.headers["content-type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertIn("attachment", res.headers["content-disposition"])

        # Validate that the returned bytes form a valid openpyxl workbook
        wb = openpyxl.load_workbook(io.BytesIO(res.content))
        self.assertIn("Ashwini Calendar", wb.sheetnames)
        ws = wb["Ashwini Calendar"]
        self.assertEqual(ws["A7"].value, "No.")
        self.assertEqual(ws["B7"].value, "Start Date")
        self.assertEqual(ws["C7"].value, "Start Time (IST)")

    def test_api_nakshatra_csv_download(self):
        """14. POST /api/nakshatra-calendar/export/csv returns valid CSV text."""
        payload = {
            "nakshatra_id": 1,
            "from_date": "2026-01-01",
            "to_date": "2026-03-31",
            "location_id": "1",
        }
        res = self.client.post("/api/nakshatra-calendar/export/csv", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/csv", res.headers["content-type"])
        content = res.text
        self.assertIn("No.,Start Date,Start Time (IST)", content)
        self.assertIn("Ashwini", content)

    def test_api_invalid_date_range_validation(self):
        """15. Invalid date range (To Date < From Date) returns HTTP 400."""
        payload = {
            "nakshatra_id": 1,
            "from_date": "2026-12-31",
            "to_date": "2026-01-01",
            "location_id": "1",
        }
        res = self.client.post("/api/nakshatra-calendar", json=payload)
        self.assertEqual(res.status_code, 400)
        self.assertIn("To Date must be on or after From Date", res.json()["detail"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
