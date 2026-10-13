"""
Unit tests for time_utils.py.
Validates UTC conversions, Julian Day formulas, midnight crossing, and input error handling.
"""

import unittest
from datetime import datetime, date, time, timedelta
import zoneinfo

from hora_calculator.time_utils import (
    parse_date_and_time_range,
    datetime_to_utc,
    datetime_to_jd_ut,
    jd_ut_to_datetime,
    get_overlapping_clock_minutes,
    IST_TZ,
    UTC_TZ,
)


class TestTimeUtils(unittest.TestCase):
    def test_utc_conversion_no_double_conversion(self):
        # 12:00 IST is 06:30 UTC
        dt_ist = datetime(2026, 10, 13, 12, 0, 0, tzinfo=IST_TZ)
        dt_utc = datetime_to_utc(dt_ist)
        self.assertEqual(dt_utc.tzinfo, UTC_TZ)
        self.assertEqual(dt_utc.hour, 6)
        self.assertEqual(dt_utc.minute, 30)

        # Applying conversion again should not shift it
        dt_utc_again = datetime_to_utc(dt_utc)
        self.assertEqual(dt_utc_again.hour, 6)
        self.assertEqual(dt_utc_again.minute, 30)

    def test_jd_ut_round_trip(self):
        # Known astronomical epoch: 2000-01-01 12:00 UTC is JD 2451545.0
        j2000 = datetime(2000, 1, 1, 12, 0, 0, tzinfo=UTC_TZ)
        jd_val = datetime_to_jd_ut(j2000)
        self.assertAlmostEqual(jd_val, 2451545.0, places=4)

        # Round trip back to IST datetime
        dt_reconstructed = jd_ut_to_datetime(jd_val, tz=IST_TZ)
        self.assertEqual(dt_reconstructed.astimezone(UTC_TZ).hour, 12)
        self.assertEqual(dt_reconstructed.astimezone(UTC_TZ).minute, 0)

    def test_parse_date_and_time_range_same_day(self):
        start_dt, end_dt = parse_date_and_time_range("2026-10-13", "08:00", "12:00")
        self.assertEqual(start_dt.date(), date(2026, 10, 13))
        self.assertEqual(end_dt.date(), date(2026, 10, 13))
        self.assertEqual(start_dt.hour, 8)
        self.assertEqual(end_dt.hour, 12)

    def test_parse_date_and_time_range_midnight_crossing(self):
        # Crosses midnight: 22:00 to 04:00
        start_dt, end_dt = parse_date_and_time_range("2026-10-13", "22:00", "04:00")
        self.assertEqual(start_dt.date(), date(2026, 10, 13))
        self.assertEqual(end_dt.date(), date(2026, 10, 14))
        self.assertEqual(start_dt.hour, 22)
        self.assertEqual(end_dt.hour, 4)
        self.assertGreater(end_dt, start_dt)

    def test_parse_invalid_inputs(self):
        # Invalid date
        with self.assertRaises(ValueError):
            parse_date_and_time_range("2026-13-45", "08:00", "12:00")

        # Invalid from time
        with self.assertRaises(ValueError):
            parse_date_and_time_range("2026-10-13", "25:00", "12:00")

        # Invalid to time
        with self.assertRaises(ValueError):
            parse_date_and_time_range("2026-10-13", "08:00", "12:65")

    def test_get_overlapping_clock_minutes(self):
        # 08:16:00 to 08:24:34
        t1 = datetime(2026, 10, 13, 8, 16, 0, tzinfo=IST_TZ)
        t2 = datetime(2026, 10, 13, 8, 24, 34, tzinfo=IST_TZ)
        mins = get_overlapping_clock_minutes(t1, t2)
        labels = [m[1] for m in mins]
        # Should include 08:16 up to 08:24
        self.assertEqual(labels[0], "08:16")
        self.assertEqual(labels[-1], "08:24")
        self.assertEqual(len(labels), 9)


if __name__ == "__main__":
    unittest.main()
