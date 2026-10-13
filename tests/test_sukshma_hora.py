"""
Unit tests for sukshma_hora.py.
Validates 7 equal subdivisions, exact boundary continuity, zero gaps, and minute overlaps.
"""

import unittest
from datetime import datetime, timedelta
from hora_calculator.sukshma_hora import calculate_sukshma_horas
from hora_calculator.time_utils import IST_TZ


class TestSukshmaHora(unittest.TestCase):
    def test_seven_equal_subdivisions_standard_60min(self):
        t0 = datetime(2026, 10, 13, 8, 16, 0, tzinfo=IST_TZ)
        t1 = datetime(2026, 10, 13, 9, 16, 0, tzinfo=IST_TZ)
        subs = calculate_sukshma_horas(t0, t1, "Chandra")

        self.assertEqual(len(subs), 7)
        # Check start and end anchors
        self.assertEqual(subs[0].start_time, t0)
        self.assertEqual(subs[-1].end_time, t1)

        # Check contiguous boundaries with zero gaps
        for i in range(6):
            self.assertEqual(subs[i].end_time, subs[i + 1].start_time)

        # Check equal duration
        expected_dur = 3600.0 / 7.0
        for s in subs:
            self.assertAlmostEqual(s.duration_seconds, expected_dur, places=5)

    def test_variable_duration_hora_no_drift(self):
        # A realistic daytime Hora lasting 57 minutes 48.4236 seconds = 3468.4236 seconds
        t0 = datetime(2026, 10, 13, 6, 20, 25, 153617, tzinfo=IST_TZ)
        t1 = t0 + timedelta(seconds=3468.4236)
        subs = calculate_sukshma_horas(t0, t1, "Mangal")

        self.assertEqual(len(subs), 7)
        self.assertEqual(subs[0].start_time, t0)
        self.assertEqual(subs[-1].end_time, t1)

        # Sum of durations must equal total duration exactly
        total_sub_dur = sum(s.duration_seconds for s in subs)
        self.assertAlmostEqual(total_sub_dur, 3468.4236, places=5)

    def test_boundary_minute_sharing(self):
        """
        Validates rule 7:
        When a subdivision boundary falls in the middle of a clock minute,
        that boundary minute appears in both adjacent subdivisions' minute lists.
        """
        # Hora from 08:16:00 to 09:16:00
        # Sub 1 lasts 3600/7 = 514.2857 seconds = 8m 34.28s -> ends at 08:24:34
        # Sub 2 starts at 08:24:34 -> ends at 08:33:08
        t0 = datetime(2026, 10, 13, 8, 16, 0, tzinfo=IST_TZ)
        t1 = datetime(2026, 10, 13, 9, 16, 0, tzinfo=IST_TZ)
        subs = calculate_sukshma_horas(t0, t1, "Chandra")

        sub1 = subs[0]
        sub2 = subs[1]

        sub1_mins = [m[1] for m in sub1.get_overlapping_clock_minutes()]
        sub2_mins = [m[1] for m in sub2.get_overlapping_clock_minutes()]

        # Minute 08:24 overlaps both Sub 1 (from 08:24:00 to 08:24:34) and Sub 2 (from 08:24:34 to 08:25:00)
        self.assertIn("08:24", sub1_mins)
        self.assertIn("08:24", sub2_mins)
        self.assertEqual(sub1_mins[0], "08:16")
        self.assertEqual(sub1_mins[-1], "08:24")
        self.assertEqual(sub2_mins[0], "08:24")


if __name__ == "__main__":
    unittest.main()
