"""D2 astronomy, boundary, scheduling, API and deployment regression tests."""
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
from unittest.mock import patch

import swisseph as swe
from fastapi.testclient import TestClient

from hora_calculator.d2 import (
    FLAGS, PLANETS, _cached_chart, _cached_schedule, build_d2_chart,
    calculate_parashari_d2, calculate_sidereal_ascendant,
    calculate_sidereal_positions, d2_house, generate_hora_wise_d2_charts,
)
from hora_calculator.location_manager import get_location_by_preset_id
from hora_calculator.swiss_ephemeris import get_moon_sidereal_longitude, init_swiss_ephemeris
from hora_calculator.time_utils import IST_TZ, datetime_to_jd_ut
from web_app import app


class TestD2Astronomy(unittest.TestCase):
    def setUp(self):
        self.location = get_location_by_preset_id("1")
        self.instant = datetime(2026, 10, 21, 8, tzinfo=IST_TZ)
        init_swiss_ephemeris()

    def test_lahiri_geocentric_against_tropical_and_true_ayanamsha(self):
        jd = datetime_to_jd_ut(self.instant)
        _, aya = swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH)
        positions = calculate_sidereal_positions(self.instant, self.location)
        for position, (_, _, body) in zip(positions, PLANETS):
            tropical, _ = swe.calc_ut(jd, body, swe.FLG_SWIEPH | swe.FLG_SPEED)
            self.assertAlmostEqual(position["longitude"], (tropical[0] - aya) % 360, places=7)
            self.assertAlmostEqual(position["speed"], swe.calc_ut(jd, body, FLAGS)[0][3], places=10)
        self.assertFalse(FLAGS & swe.FLG_TOPOCTR)
        self.assertTrue(24 < aya < 24.5)

    def test_j2000_reference_and_ist_ut_conversion(self):
        # Swiss Ephemeris apparent geocentric Sun at J2000, also reproducible
        # with swetest -bj2451545 -p0 -fPl. Tolerance allows fallback engines.
        instant = datetime(2000, 1, 1, 17, 30, tzinfo=IST_TZ)
        self.assertEqual(datetime_to_jd_ut(instant), 2451545.0)
        self.assertEqual(instant.astimezone(timezone.utc).hour, 12)
        sun = calculate_sidereal_positions(instant, self.location)[0]
        _, aya = swe.get_ayanamsa_ex_ut(2451545.0, swe.FLG_SWIEPH)
        self.assertAlmostEqual((sun["longitude"] + aya) % 360, 280.36892, places=4)
        self.assertEqual(build_d2_chart(instant, self.location),
                         build_d2_chart(instant.astimezone(timezone.utc), self.location))

    def test_sidereal_ascendant_against_independent_horizon_formula(self):
        jd = datetime_to_jd_ut(self.instant)
        for location_id in ("1", "2", "3", "4"):
            loc = get_location_by_preset_id(location_id)
            ramc = math.radians(swe.sidtime(jd) * 15 + loc.longitude)
            eps = math.radians(swe.calc_ut(jd, swe.ECL_NUT)[0][0])
            tropical = (math.degrees(math.atan2(-math.cos(ramc), math.sin(ramc)*math.cos(eps)
                        + math.tan(math.radians(loc.latitude))*math.sin(eps))) + 180) % 360
            _, aya = swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH)
            self.assertAlmostEqual(calculate_sidereal_ascendant(self.instant, loc), (tropical-aya) % 360, places=7)
        self.assertNotEqual(calculate_sidereal_ascendant(self.instant, self.location),
                            calculate_sidereal_ascendant(self.instant, get_location_by_preset_id("2")))

    def test_odd_even_and_exact_subdivision_boundaries_all_signs(self):
        for index in range(12):
            base = index * 30.0
            first, second = (5, 4) if index % 2 == 0 else (4, 5)
            for offset in (0.0, 10.0, 15.0-1e-10):
                self.assertEqual(calculate_parashari_d2(base + offset), first)
            for offset in (15.0, 20.0, 30.0-1e-10):
                self.assertEqual(calculate_parashari_d2(base + offset), second)
            self.assertEqual(calculate_parashari_d2(base+30), second)
        self.assertEqual(calculate_parashari_d2(360), calculate_parashari_d2(0))
        self.assertEqual(calculate_parashari_d2(-1), calculate_parashari_d2(359))
        for value in (float("nan"),float("inf")):
            with self.assertRaises(ValueError): calculate_parashari_d2(value)

    def test_nodes_and_existing_moon_engine_consistency(self):
        positions = calculate_sidereal_positions(self.instant, self.location)
        self.assertAlmostEqual((positions[-1]["longitude"]-positions[-2]["longitude"]) % 360,180,places=12)
        self.assertEqual(positions[-1]["speed"],positions[-2]["speed"])
        expected = swe.calc_ut(datetime_to_jd_ut(self.instant),swe.MEAN_NODE,FLAGS)[0]
        self.assertEqual(positions[-2]["longitude"],expected[0])
        self.assertEqual(positions[1]["longitude"],get_moon_sidereal_longitude(self.instant)[0])

    def test_d2_lagna_house_mapping_multiple_occupants_and_motion(self):
        chart = build_d2_chart(self.instant,self.location)
        self.assertEqual(chart["ascendant_sign"],calculate_parashari_d2(chart["positions"][0]["longitude"]))
        self.assertEqual(chart["positions"][0]["d2_house"],1)
        for house in chart["houses"]:
            self.assertEqual(house["sign"],(chart["ascendant_sign"]+house["house"]-2)%12+1)
            for abbreviation in house["occupants"]:
                p = next(p for p in chart["positions"] if p["abbreviation"] == abbreviation)
                self.assertEqual(p["d2_house"],house["house"])
                self.assertIn(p["d2_sign"],(4,5))
                self.assertEqual(p["retrograde"],p["speed"] is not None and p["speed"] < 0)
        self.assertEqual(sum(len(h["occupants"]) for h in chart["houses"]),10)
        self.assertGreater(max(len(h["occupants"]) for h in chart["houses"]),3)
        self.assertEqual(d2_house(4,5),12)
        self.assertEqual(d2_house(5,4),2)

    def test_exact_slider_seconds_change_positions_and_cached_reuse(self):
        chart = build_d2_chart(self.instant,self.location)
        second = build_d2_chart(self.instant+timedelta(seconds=1),self.location)
        hour = build_d2_chart(self.instant+timedelta(hours=1),self.location)
        self.assertNotEqual(chart["positions"][0]["longitude"],second["positions"][0]["longitude"])
        self.assertNotEqual(chart["positions"][2]["longitude"],second["positions"][2]["longitude"])
        self.assertNotEqual(chart["positions"][0]["longitude"],hour["positions"][0]["longitude"])
        with patch("hora_calculator.d2.swe.calc_ut",side_effect=AssertionError("Cache missed")):
            self.assertEqual(build_d2_chart(self.instant,self.location),chart)


class TestD2API(unittest.TestCase):
    client = TestClient(app)
    payload = {"date_str":"2026-10-21","from_time":"08:00","to_time":"15:00","location_id":"1"}

    def test_actual_hora_starts_and_batch_simulator_exact_agreement(self):
        response = self.client.post("/api/d2/hora-charts",json=self.payload)
        self.assertEqual(response.status_code,200,response.text)
        data = response.json()
        self.assertLess(data["charts"][0]["chart"]["timestamp"],data["start"])
        self.assertEqual(len(data["charts"]),9)
        starts = [item["hora"]["start"] for item in data["charts"]]
        self.assertEqual(starts,sorted(starts))
        for item in data["charts"]:
            self.assertEqual(item["chart"]["timestamp"],item["hora"]["start"])
            if item["hora"]["start"] < data["start"]: continue
            instant = self.client.post("/api/d2/chart-at-time",json={**self.payload,"timestamp":item["hora"]["start"]})
            self.assertEqual(instant.status_code,200,instant.text)
            self.assertEqual(instant.json()["chart"],item["chart"])
            self.assertEqual(instant.json()["active_hora"],item["hora"])
        self.assertEqual(self.client.post("/api/d2/chart-at-time",json={**self.payload,"timestamp":data["start"]}).json()["chart"], data["initial_chart"])

    def test_midnight_range_and_schedule_cache_during_slider_requests(self):
        payload = {**self.payload,"from_time":"23:00","to_time":"02:00"}
        data = self.client.post("/d2/hora-charts",json=payload).json()
        self.assertTrue(data["end"].startswith("2026-10-22T02:00"))
        self.assertTrue(any(item["chart"]["timestamp"].startswith("2026-10-22") for item in data["charts"]))
        misses = _cached_schedule.cache_info().misses
        for timestamp in ("2026-10-21T23:30:00+05:30","2026-10-22T00:30:00+05:30",data["end"]):
            response = self.client.post("/d2/chart-at-time",json={**payload,"timestamp":timestamp})
            self.assertEqual(response.status_code,200,response.text)
            self.assertIsNotNone(response.json()["active_hora"])
        self.assertEqual(_cached_schedule.cache_info().misses,misses)

    def test_validation_and_unsupported_ephemeris_error(self):
        for changes in ({"location_id":"999"},{"date_str":"bad"},{"from_time":"25:00"}):
            self.assertIn(self.client.post("/api/d2/hora-charts",json={**self.payload,**changes}).status_code,(400,422))
        for timestamp in ("2026-10-21T08:00:00","bad","2026-10-22T08:00:00+05:30"):
            self.assertIn(self.client.post("/api/d2/chart-at-time",json={**self.payload,"timestamp":timestamp}).status_code,(400,422))
        with patch("web_app.generate_hora_wise_d2_charts",side_effect=swe.Error("outside available ephemeris")):
            response = self.client.post("/api/d2/hora-charts",json=self.payload)
            self.assertEqual(response.status_code,400)
            self.assertIn("outside available ephemeris",response.json()["detail"])

    def test_assets_match_deployment_copies(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("index.html","app.js","style.css","d2.js"):
            for folder in ("static","public","public/static"):
                self.assertEqual((root/name).read_bytes(),(root/folder/name).read_bytes())
        self.assertIn("D2 Chart &amp; Simulation",self.client.get("/").text)
        self.assertIn("createFeature",self.client.get("/static/d2.js").text)


if __name__ == "__main__":
    unittest.main()
