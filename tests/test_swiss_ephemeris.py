"""
Unit tests for swiss_ephemeris.py.
Validates Lahiri ayanamsha, sidereal mode, solar rise/set calculations, and Moon positions.
"""

import unittest
from datetime import date, datetime
import swisseph as swe

from hora_calculator.location_manager import get_location_by_preset_id
from hora_calculator.swiss_ephemeris import (
    init_swiss_ephemeris,
    get_solar_rise_set,
    get_moon_sidereal_longitude,
    get_ayanamsa_at,
    get_ephemeris_engine_name,
)
from hora_calculator.time_utils import IST_TZ


class TestSwissEphemeris(unittest.TestCase):
    def setUp(self):
        self.init_info = init_swiss_ephemeris()
        self.delhi = get_location_by_preset_id("1")
        self.mumbai = get_location_by_preset_id("2")

    def test_ephemeris_init_settings(self):
        self.assertIn("Lahiri", self.init_info["ayanamsha"])
        self.assertEqual(self.init_info["zodiac"], "Sidereal")
        engine = get_ephemeris_engine_name()
        self.assertTrue("Ephemeris" in engine)

    def test_ayanamsa_value(self):
        # On 2026-10-13, Lahiri Ayanamsha is approximately ~24°14' (24.23° to 24.25°)
        dt = datetime(2026, 10, 13, 12, 0, tzinfo=IST_TZ)
        ayanamsa_deg = get_ayanamsa_at(dt)
        self.assertTrue(24.0 <= ayanamsa_deg <= 24.5)

    def test_solar_rise_set(self):
        sr, ss, nsr = get_solar_rise_set(date(2026, 10, 13), self.delhi)
        # Delhi sunrise in mid-October is between 06:10 and 06:30 IST
        self.assertEqual(sr.hour, 6)
        self.assertTrue(10 <= sr.minute <= 30)

        # Delhi sunset in mid-October is between 17:40 and 18:10 IST
        self.assertEqual(ss.hour, 17)
        self.assertTrue(40 <= ss.minute <= 59)

        # Chronological order
        self.assertLess(sr, ss)
        self.assertLess(ss, nsr)

    def test_moon_sidereal_longitude(self):
        dt = datetime(2026, 10, 13, 8, 0, tzinfo=IST_TZ)
        lon_deg, speed, engine = get_moon_sidereal_longitude(dt)
        # Moon longitude in [0, 360)
        self.assertTrue(0.0 <= lon_deg < 360.0)
        # Moon mean speed is ~12-15 degrees per day
        self.assertTrue(11.0 <= speed <= 16.0)


if __name__ == "__main__":
    unittest.main()
