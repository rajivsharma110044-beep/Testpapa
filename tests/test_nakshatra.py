"""
Unit tests for nakshatra.py.
Validates 27 Nakshatra divisions, 4 Padas per Nakshatra, boundary cases, and bisection transition detection.
"""

import unittest
from datetime import datetime
from unittest.mock import patch
from hora_calculator.nakshatra import (
    get_nakshatra_at,
    calculate_nakshatra_report,
    NAKSHATRA_SPAN_DEG,
    PADA_SPAN_DEG,
)
from hora_calculator.time_utils import IST_TZ


class TestNakshatra(unittest.TestCase):
    def test_spans_and_padas(self):
        # 13°20' = 13.333333333333334°
        self.assertAlmostEqual(NAKSHATRA_SPAN_DEG, 40.0 / 3.0, places=6)
        # 3°20' = 3.3333333333333335°
        self.assertAlmostEqual(PADA_SPAN_DEG, 10.0 / 3.0, places=6)

    def test_boundary_longitudes(self):
        # Test synthetic longitudes to verify indexing at exact boundaries
        test_cases = [
            (0.01, "Ashwini", 1),
            (3.33, "Ashwini", 1),
            (3.34, "Ashwini", 2),
            (13.32, "Ashwini", 4),
            (13.34, "Bharani", 1),
            (26.65, "Bharani", 4),
            (26.68, "Krittika", 1),
            (200.01, "Vishakha", 1),
            (203.34, "Vishakha", 2),
            (206.68, "Vishakha", 3),
            (210.01, "Vishakha", 4),
            (213.34, "Anuradha", 1),
            (359.95, "Revati", 4),
        ]

        dummy_dt = datetime(2026, 10, 13, 10, 0, tzinfo=IST_TZ)
        for lon, expected_nak, expected_pada in test_cases:
            with patch("hora_calculator.nakshatra.get_moon_sidereal_longitude", return_value=(lon, 13.0, "Test")):
                pos = get_nakshatra_at(dummy_dt)
                self.assertEqual(
                    pos.nakshatra_name,
                    expected_nak,
                    f"At lon {lon}, expected {expected_nak}, got {pos.nakshatra_name}",
                )
                self.assertEqual(
                    pos.pada,
                    expected_pada,
                    f"At lon {lon}, expected Pada {expected_pada}, got Pada {pos.pada}",
                )

    def test_transition_detection_and_bisection(self):
        # On 2026-10-13 between 12:00 and 14:00, Moon transitions from Vishakha Pada 2 to Vishakha Pada 3
        t_start = datetime(2026, 10, 13, 12, 0, 0, tzinfo=IST_TZ)
        t_end = datetime(2026, 10, 13, 14, 0, 0, tzinfo=IST_TZ)

        report = calculate_nakshatra_report(t_start, t_end)
        self.assertEqual(report.start_position.nakshatra_name, "Vishakha")
        self.assertEqual(report.start_position.pada, 2)

        self.assertEqual(report.end_position.nakshatra_name, "Vishakha")
        self.assertEqual(report.end_position.pada, 3)

        # There should be exactly 1 detected transition (Pada 2 -> Pada 3)
        self.assertEqual(len(report.transitions), 1)
        tr = report.transitions[0]
        self.assertEqual(tr.from_nakshatra, "Vishakha")
        self.assertEqual(tr.from_pada, 2)
        self.assertEqual(tr.to_nakshatra, "Vishakha")
        self.assertEqual(tr.to_pada, 3)
        self.assertFalse(tr.is_nakshatra_change)

        # Transition occurs between 12:40 and 12:46 IST
        self.assertEqual(tr.transition_time.hour, 12)
        self.assertTrue(40 <= tr.transition_time.minute <= 46)


if __name__ == "__main__":
    unittest.main()
