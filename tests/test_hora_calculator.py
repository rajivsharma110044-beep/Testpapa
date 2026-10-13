"""
Unit tests for hora_calculator.py.
Validates sunrise-based Horas, Dina/Ratri divisions, Chaldean continuity, and interval queries.
"""

import unittest
from datetime import datetime, date, timedelta
from hora_calculator.location_manager import get_location_by_preset_id
from hora_calculator.hora_calculator import get_vedic_day_horas, get_horas_for_interval
from hora_calculator.time_utils import IST_TZ


class TestHoraCalculator(unittest.TestCase):
    def setUp(self):
        self.delhi = get_location_by_preset_id("1")
        self.mumbai = get_location_by_preset_id("2")

    def test_vedic_day_structure(self):
        # 2026-10-13 is a Tuesday
        horas = get_vedic_day_horas(date(2026, 10, 13), self.delhi)
        self.assertEqual(len(horas), 24)

        # First 12 are Daytime Horas
        daytime_horas = [h for h in horas if h.is_daytime]
        self.assertEqual(len(daytime_horas), 12)

        # Next 12 are Nighttime Horas
        nighttime_horas = [h for h in horas if not h.is_daytime]
        self.assertEqual(len(nighttime_horas), 12)

        # Tuesday sunrise ruler must be Mangal (Mars)
        self.assertEqual(horas[0].ruler_vedic, "Mangal")

        # Check daytime Horas have equal duration
        day_hora_dur = daytime_horas[0].duration_seconds
        for h in daytime_horas:
            self.assertAlmostEqual(h.duration_seconds, day_hora_dur, places=2)

        # Check nighttime Horas have equal duration
        night_hora_dur = nighttime_horas[0].duration_seconds
        for h in nighttime_horas:
            self.assertAlmostEqual(h.duration_seconds, night_hora_dur, places=2)

        # Daytime and nighttime durations are calculated independently and will differ
        self.assertNotEqual(day_hora_dur, night_hora_dur)

    def test_interval_query_crossing_midnight(self):
        # Interval from 22:00 Oct 13 to 04:00 Oct 14
        t_start = datetime(2026, 10, 13, 22, 0, 0, tzinfo=IST_TZ)
        t_end = datetime(2026, 10, 14, 4, 0, 0, tzinfo=IST_TZ)

        horas = get_horas_for_interval(t_start, t_end, self.delhi)
        self.assertGreater(len(horas), 0)

        # All returned Horas must overlap [t_start, t_end]
        for h in horas:
            self.assertTrue(h.start_time < t_end and h.end_time > t_start)

    def test_interval_before_sunrise(self):
        # On 2026-10-13, sunrise in Delhi is ~06:20.
        # An interval 04:00 to 06:00 falls BEFORE Oct 13 sunrise,
        # so it belongs to the Ratri Horas of Vedic day Oct 12 (Monday)!
        t_start = datetime(2026, 10, 13, 4, 0, 0, tzinfo=IST_TZ)
        t_end = datetime(2026, 10, 13, 6, 0, 0, tzinfo=IST_TZ)

        horas = get_horas_for_interval(t_start, t_end, self.delhi)
        self.assertGreater(len(horas), 0)
        # All returned Horas belong to Vedic date 2026-10-12
        for h in horas:
            self.assertEqual(h.vedic_date, date(2026, 10, 12))
            self.assertFalse(h.is_daytime)  # Ratri Hora


if __name__ == "__main__":
    unittest.main()
