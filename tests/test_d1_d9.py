"""D1/D9 accuracy, independent reference fixture, boundaries and API regressions."""
import math
from datetime import datetime, timezone
from pathlib import Path
import unittest
from unittest.mock import patch

import swisseph as swe
from fastapi.testclient import TestClient
from hora_calculator.d1_d9 import (NAVAMSA_BOUNDARIES, calculate_navamsa_sign,
                                    generate_d1_d9_charts, whole_sign_house)
from hora_calculator.d2 import FLAGS, PLANETS
from hora_calculator.location_manager import Location, get_location_by_preset_id
from hora_calculator.time_utils import datetime_to_jd_ut
from web_app import app


class D1D9Tests(unittest.TestCase):
    client = TestClient(app)
    instant = datetime.fromisoformat("2026-10-27T08:15:17+05:30")
    location = get_location_by_preset_id("1")

    def test_all_nine_segments_and_modalities(self):
        # Independently enumerated starts for Aries through Pisces.
        starts = (1, 10, 7, 4, 1, 10, 7, 4, 1, 10, 7, 4)
        for sign, start in enumerate(starts):
            for segment in range(9):
                longitude = sign * 30 + (segment + .5) * 10 / 3
                self.assertEqual(calculate_navamsa_sign(longitude), (start + segment - 1) % 12 + 1)

    def test_every_exact_boundary_and_adjacent_floats(self):
        for part, boundary in enumerate(NAVAMSA_BOUNDARIES, start=1):
            self.assertEqual(calculate_navamsa_sign(boundary), part % 12 + 1)
            self.assertEqual(calculate_navamsa_sign(math.nextafter(boundary, -math.inf)), (part - 1) % 12 + 1)
            self.assertEqual(calculate_navamsa_sign(math.nextafter(boundary, math.inf)), part % 12 + 1)
        self.assertEqual(calculate_navamsa_sign(3 + 19/60 + 59/3600), 1)
        self.assertEqual(calculate_navamsa_sign(3 + 20/60), 2)
        for value in (0, 360, 720):
            self.assertEqual(calculate_navamsa_sign(value), 1)
        self.assertEqual(calculate_navamsa_sign(math.nextafter(360, 0)), 12)
        self.assertEqual(calculate_navamsa_sign(-1), 12)
        for value in (math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError): calculate_navamsa_sign(value)

    def test_one_astronomical_state_lahiri_and_nodes(self):
        with patch("hora_calculator.d2.swe.calc_ut", wraps=swe.calc_ut) as calc:
            result = generate_d1_d9_charts(self.instant, self.location)
        # One existing initialization probe, then each of eight bodies once.
        self.assertEqual(calc.call_count, 9)
        self.assertEqual([call.args[1] for call in calc.call_args_list[1:]], [p[2] for p in PLANETS])
        self.assertEqual(result["timestamp"], result["d1"]["timestamp"])
        self.assertEqual(result["timestamp"], result["d9"]["timestamp"])
        self.assertIs(result["d1"]["positions"], result["d9"]["positions"])
        self.assertIsNone(result["positions"][0]["retrograde"])
        rahu, ketu = result["positions"][-2:]
        self.assertAlmostEqual((ketu["longitude"] - rahu["longitude"]) % 360, 180)
        self.assertEqual(ketu["speed"], rahu["speed"])
        self.assertIn("Mean Rahu", result["node_convention"])
        jd = datetime_to_jd_ut(self.instant)
        _, aya = swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH)
        self.assertFalse(FLAGS & swe.FLG_TOPOCTR)
        for position, (_, _, body) in zip(result["positions"][1:], PLANETS):
            tropical, _ = swe.calc_ut(jd, body, swe.FLG_SWIEPH | swe.FLG_SPEED)
            self.assertAlmostEqual(position["longitude"], (tropical[0] - aya) % 360, places=7)

    def test_independent_pyjhora_lahiri_mean_node_reference(self):
        # Published PyJHora divisional_chart_tests fixture, Chennai 7 Dec 1996
        # 10:34 IST, 13.0878 N 80.2785 E; source uses zero-based sign numbers:
        # https://github.com/naturalstupid/PyJHora/blob/main/src/jhora/tests/pvr_tests.py
        # D1 and D9 expected signs below are converted to 1..12. Longitudes are
        # published to .01 degree; .02 tolerance permits apparent/true variants.
        reference = [(10,22.45,4),(8,21.57,10),(7,6.96,9),(5,25.54,8),(9,9.94,3),
                     (9,25.83,8),(7,23.72,2),(12,6.81,6),(6,10.55,1),(12,10.55,7)]
        result = generate_d1_d9_charts(datetime.fromisoformat("1996-12-07T10:34:00+05:30"),
                                      Location("Chennai reference",13.0878,80.2785,0))
        for position, (d1, degree, d9) in zip(result["positions"], reference):
            self.assertEqual(position["d1_sign"], d1, position["name"])
            self.assertAlmostEqual(position["degrees_in_sign"], degree, delta=.02)
            self.assertEqual(position["d9_sign"], d9, position["name"])

    def test_ascendant_independent_horizon_formula_all_locations(self):
        ascendants = []
        for location_id in ("1", "2", "3", "4"):
            location = get_location_by_preset_id(location_id)
            result = generate_d1_d9_charts(self.instant, location)
            jd = result["julian_day_ut"]
            ramc = math.radians(swe.sidtime(jd)*15 + location.longitude)
            eps = math.radians(swe.calc_ut(jd, swe.ECL_NUT)[0][0])
            tropical = (math.degrees(math.atan2(-math.cos(ramc), math.sin(ramc)*math.cos(eps)
                         + math.tan(math.radians(location.latitude))*math.sin(eps))) + 180) % 360
            _, aya = swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH)
            self.assertAlmostEqual(result["sidereal_ascendant"], (tropical-aya)%360, places=7)
            self.assertEqual(result["d9"]["ascendant_sign"], calculate_navamsa_sign(result["sidereal_ascendant"]))
            ascendants.append(result["sidereal_ascendant"])
        self.assertEqual(len(set(ascendants)), 4)

    def test_whole_sign_houses_and_all_objects(self):
        result = generate_d1_d9_charts(self.instant, self.location)
        for division in ("d1", "d9"):
            chart = result[division]
            self.assertEqual(len(chart["houses"]), 12)
            self.assertEqual(sorted(h["sign"] for h in chart["houses"]), list(range(1,13)))
            objects = [p for h in chart["houses"] for p in h["occupants"]]
            self.assertEqual(sorted(objects), sorted(p["abbreviation"] for p in result["positions"]))
            self.assertEqual(len(set(objects)), 10)
            self.assertIn("Asc", chart["houses"][0]["occupants"])
            for p in result["positions"]:
                self.assertEqual(p[f"{division}_house"], whole_sign_house(p[f"{division}_sign"],chart["ascendant_sign"]))
                self.assertEqual(p["d1_sign"], int(p["longitude"]//30)+1)

    def test_ist_ut_and_historical_future_api(self):
        for timestamp in ("2000-01-01T17:30:00+05:30", "1850-01-01T00:00:01+05:30",
                          "2100-12-31T23:59:59+05:30", "2026-10-27T08:15:17.123456+05:30"):
            response = self.client.post("/api/charts/d1-d9", json={"timestamp":timestamp,"location_id":"4"})
            self.assertEqual(response.status_code,200,response.text)
            data = response.json()
            self.assertEqual(data["timestamp"],timestamp)
            self.assertEqual(len(data["positions"]),10)
            self.assertIn("Visakhapatnam",data["location"]["name"])
            if timestamp.startswith("2000"):
                self.assertEqual(data["julian_day_ut"],2451545)
            utc = datetime.fromisoformat(timestamp).astimezone(timezone.utc)
            self.assertEqual(datetime.fromisoformat(data["timestamp_utc"]),utc)
        utc_data = self.client.post("/charts/d1-d9",json={"timestamp":self.instant.astimezone(timezone.utc).isoformat(),"location_id":"1"}).json()
        self.assertEqual(utc_data,generate_d1_d9_charts(self.instant,self.location))

    def test_validation_errors_and_no_static_copy_drift(self):
        for timestamp in ("bad", "2026-10-27", "2026-10-27T08:15:17", 123):
            self.assertEqual(self.client.post("/api/charts/d1-d9", json={"timestamp":timestamp,"location_id":"1"}).status_code,422)
        self.assertEqual(self.client.post("/api/charts/d1-d9",json={"timestamp":self.instant.isoformat(),"location_id":"99"}).status_code,422)
        with patch("web_app.generate_d1_d9_charts",side_effect=swe.Error("outside available ephemeris range")):
            response = self.client.post("/api/charts/d1-d9",json={"timestamp":self.instant.isoformat(),"location_id":"1"})
            self.assertEqual(response.status_code,422)
            self.assertIn("outside available",response.json()["detail"])
        root = Path(__file__).resolve().parents[1]
        for name in ("index.html","app.js","style.css","d2.js","d1-d9.js"):
            for folder in ("static","public","public/static"):
                self.assertEqual((root/name).read_bytes(),(root/folder/name).read_bytes())


if __name__ == "__main__": unittest.main()
