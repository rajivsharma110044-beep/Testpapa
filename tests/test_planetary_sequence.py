"""
Unit tests for planetary sequences and weekday rulers.
Validates Chaldean sequence order, weekday ruler mappings, and 24-step day cycle continuity.
"""

import unittest
from hora_calculator.config import PLANET_CHALDEAN_ORDER, WEEKDAY_RULERS
from hora_calculator.sukshma_hora import get_chaldean_index, calculate_sukshma_horas
from datetime import datetime, timedelta
from hora_calculator.time_utils import IST_TZ


class TestPlanetarySequence(unittest.TestCase):
    def test_chaldean_order(self):
        expected_vedic = ["Shani", "Guru", "Mangal", "Surya", "Shukra", "Budh", "Chandra"]
        actual_vedic = [p["vedic"] for p in PLANET_CHALDEAN_ORDER]
        self.assertEqual(actual_vedic, expected_vedic)

    def test_weekday_rulers(self):
        self.assertEqual(WEEKDAY_RULERS[0], "Chandra")  # Monday
        self.assertEqual(WEEKDAY_RULERS[1], "Mangal")   # Tuesday
        self.assertEqual(WEEKDAY_RULERS[2], "Budh")     # Wednesday
        self.assertEqual(WEEKDAY_RULERS[3], "Guru")     # Thursday
        self.assertEqual(WEEKDAY_RULERS[4], "Shukra")   # Friday
        self.assertEqual(WEEKDAY_RULERS[5], "Shani")    # Saturday
        self.assertEqual(WEEKDAY_RULERS[6], "Surya")    # Sunday

    def test_24_hora_cycle_advances_to_next_day_ruler(self):
        """
        In Vedic astrology, 24 Horas following the Chaldean sequence from day D's sunrise ruler
        must result in day D+1's sunrise ruler on the 25th Hora!
        """
        for weekday in range(7):
            day_ruler = WEEKDAY_RULERS[weekday]
            start_idx = get_chaldean_index(day_ruler)
            # Next day at sunrise is Hora 25 (index + 24 in Chaldean sequence)
            next_day_ruler_idx = (start_idx + 24) % 7
            next_day_ruler = PLANET_CHALDEAN_ORDER[next_day_ruler_idx]["vedic"]

            expected_next_day_ruler = WEEKDAY_RULERS[(weekday + 1) % 7]
            self.assertEqual(
                next_day_ruler,
                expected_next_day_ruler,
                f"Failed for weekday {weekday}: got {next_day_ruler}, expected {expected_next_day_ruler}",
            )

    def test_sukshma_hora_sequence_examples_from_prompt(self):
        """
        Checks the exact examples given in Master Prompt Section 4:
        - Chandra Hora: Chandra -> Shani -> Guru -> Mangal -> Surya -> Shukra -> Budh
        - Shani Hora: Shani -> Guru -> Mangal -> Surya -> Shukra -> Budh -> Chandra
        - Guru Hora: Guru -> Mangal -> Surya -> Shukra -> Budh -> Chandra -> Shani
        """
        t0 = datetime(2026, 10, 13, 8, 0, 0, tzinfo=IST_TZ)
        t1 = t0 + timedelta(hours=1)

        # 1. Chandra Hora
        subs_chandra = calculate_sukshma_horas(t0, t1, "Chandra")
        self.assertEqual(
            [s.ruler_vedic for s in subs_chandra],
            ["Chandra", "Shani", "Guru", "Mangal", "Surya", "Shukra", "Budh"],
        )

        # 2. Shani Hora
        subs_shani = calculate_sukshma_horas(t0, t1, "Shani")
        self.assertEqual(
            [s.ruler_vedic for s in subs_shani],
            ["Shani", "Guru", "Mangal", "Surya", "Shukra", "Budh", "Chandra"],
        )

        # 3. Guru Hora
        subs_guru = calculate_sukshma_horas(t0, t1, "Guru")
        self.assertEqual(
            [s.ruler_vedic for s in subs_guru],
            ["Guru", "Mangal", "Surya", "Shukra", "Budh", "Chandra", "Shani"],
        )


if __name__ == "__main__":
    unittest.main()
