"""
Unit tests for location_manager.py.
Validates location presets 1, 2, 3, and 4 (Andhra Pradesh - Visakhapatnam).
"""

import unittest
from unittest.mock import patch
from hora_calculator.location_manager import (
    get_location_by_preset_id,
    lookup_andhra_pradesh_preset,
    prompt_location_interactive,
    Location,
)


class TestLocationManager(unittest.TestCase):
    def test_presets_1_to_4(self):
        # 1. New Delhi
        delhi = get_location_by_preset_id("1")
        self.assertIsNotNone(delhi)
        self.assertEqual(delhi.name, "New Delhi")
        self.assertAlmostEqual(delhi.latitude, 28.6139, places=4)
        self.assertAlmostEqual(delhi.longitude, 77.2090, places=4)

        # 2. South Mumbai (Gateway of India)
        mumbai = get_location_by_preset_id("2")
        self.assertIsNotNone(mumbai)
        self.assertIn("Mumbai", mumbai.name)
        self.assertAlmostEqual(mumbai.latitude, 18.9220, places=4)
        self.assertAlmostEqual(mumbai.longitude, 72.8347, places=4)

        # 3. Jamshedpur
        jamshedpur = get_location_by_preset_id("3")
        self.assertIsNotNone(jamshedpur)
        self.assertEqual(jamshedpur.name, "Jamshedpur")
        self.assertAlmostEqual(jamshedpur.latitude, 22.8046, places=4)
        self.assertAlmostEqual(jamshedpur.longitude, 86.2029, places=4)

        # 4. Andhra Pradesh (Visakhapatnam)
        ap = get_location_by_preset_id("4")
        self.assertIsNotNone(ap)
        self.assertIn("Andhra Pradesh", ap.name)
        self.assertAlmostEqual(ap.latitude, 17.6868, places=4)
        self.assertAlmostEqual(ap.longitude, 83.2185, places=4)

    def test_andhra_pradesh_preset_lookup(self):
        ap_loc = lookup_andhra_pradesh_preset()
        self.assertIsNotNone(ap_loc)
        self.assertAlmostEqual(ap_loc.latitude, 17.6868, places=3)
        self.assertAlmostEqual(ap_loc.longitude, 83.2185, places=3)

    def test_prompt_location_interactive_preset(self):
        with patch("builtins.input", side_effect=["1"]):
            loc = prompt_location_interactive()
            self.assertEqual(loc.name, "New Delhi")

    def test_prompt_location_interactive_ap_preset(self):
        with patch("builtins.input", side_effect=["4"]):
            loc = prompt_location_interactive()
            self.assertIn("Andhra Pradesh", loc.name)
            self.assertAlmostEqual(loc.latitude, 17.6868, places=3)
            self.assertAlmostEqual(loc.longitude, 83.2185, places=3)


if __name__ == "__main__":
    unittest.main()
