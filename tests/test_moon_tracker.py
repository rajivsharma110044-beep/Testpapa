"""Phase 6 astronomy, time conversion, validation and deployment regressions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import swisseph as swe

from hora_calculator.moon_tracker import moon_position, format_longitude
from hora_calculator.config import NAKSHATRAS
from hora_calculator.swiss_ephemeris import get_moon_sidereal_longitude
from web_app import app


class TestMoonTracker(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.instant = datetime.fromisoformat("2026-10-21T09:30:17+05:30")

    def test_historical_present_future_and_exact_engine_agreement(self):
        for stamp in ("1950-01-01T00:00:01+05:30", self.instant.isoformat(),
                      "2100-12-31T23:59:59+05:30"):
            with self.subTest(stamp=stamp):
                response = self.client.post("/api/moon/position", json={"timestamp": stamp})
                self.assertEqual(response.status_code, 200)
                result = response.json()
                dt = datetime.fromisoformat(stamp)
                self.assertEqual(result["longitude"], get_moon_sidereal_longitude(dt)[0])
                self.assertTrue(0 <= result["longitude"] < 360)
                self.assertTrue(0 <= result["longitude_within_sign"] < 30)
                self.assertIn(result["pada"], (1, 2, 3, 4))
                self.assertTrue(result["ephemeris_status"]["success"])
                self.assertIn("no-store", response.headers["cache-control"])

    def test_live_selected_same_instant(self):
        live = self.client.get("/api/moon/position")
        selected = self.client.post("/api/moon/position", json={"timestamp": live.json()["timestamp_utc"]})
        self.assertEqual(live.json(), selected.json())
        self.assertEqual(live.headers["cache-control"], "no-store")
        utc = datetime.fromisoformat(live.json()["timestamp_utc"])
        self.assertLess(abs((datetime.now(timezone.utc) - utc).total_seconds()), 5)

    def test_ist_utc_seconds_and_midnight_year_leap_boundaries(self):
        for stamp, expected in (
            ("1800-01-01T00:00:17+05:30", "1799-12-31T18:30:17+00:00"),
            ("2026-10-21T00:00:17+05:30", "2026-10-20T18:30:17+00:00"),
            ("2027-01-01T00:00:00+05:30", "2026-12-31T18:30:00+00:00"),
            ("2024-03-01T00:00:01+05:30", "2024-02-29T18:30:01+00:00"),
        ):
            result = moon_position(datetime.fromisoformat(stamp))
            self.assertEqual(result["timestamp_utc"], expected)
            self.assertEqual(result["timestamp_ist"], stamp)
            self.assertEqual(result["longitude"], moon_position(datetime.fromisoformat(expected))["longitude"])
        other = moon_position(self.instant + timedelta(seconds=1))
        self.assertNotEqual(other["longitude"], moon_position(self.instant)["longitude"])

    def test_lahiri_flags_geocentric_and_no_double_subtraction(self):
        result = moon_position(self.instant)
        utc = self.instant.astimezone(timezone.utc)
        jd = swe.julday(utc.year, utc.month, utc.day, utc.hour + utc.minute/60 + utc.second/3600)
        tropical, _ = swe.calc_ut(jd, swe.MOON, swe.FLG_SWIEPH)
        _, aya = swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH)
        self.assertAlmostEqual(result["longitude"], (tropical[0] - aya) % 360, places=8)
        with patch("hora_calculator.swiss_ephemeris.swe.calc_ut", wraps=swe.calc_ut) as calc:
            moon_position(self.instant)
            flags = calc.call_args.args[2]
            self.assertTrue(flags & swe.FLG_SIDEREAL)
            self.assertFalse(flags & (swe.FLG_TOPOCTR | swe.FLG_HELCTR | swe.FLG_EQUATORIAL))

    def test_thread_configuration_is_lahiri(self):
        expected = moon_position(self.instant)["longitude"]
        def worker():
            swe.set_sid_mode(swe.SIDM_FAGAN_BRADLEY)
            return moon_position(self.instant)["longitude"]
        with ThreadPoolExecutor(max_workers=3) as pool:
            self.assertEqual(list(pool.map(lambda _: worker(), range(6))), [expected]*6)

    def test_zodiac_nakshatra_and_every_pada_boundary(self):
        for index in range(108):
            boundary = index * 10 / 3
            for delta in (-1e-8, 0, 1e-8):
                lon = (boundary + delta) % 360
                with patch("hora_calculator.moon_tracker.get_moon_sidereal_longitude", return_value=(lon, 13, "Swiss Ephemeris")):
                    result = moon_position(self.instant)
                expected = ((index-1) if delta < 0 else index) % 108
                self.assertEqual(result["pada"], expected % 4 + 1, (index, delta))
                self.assertEqual(result["nakshatra"], NAKSHATRAS[expected//4]["name"])
        for index in range(12):
            for delta in (-1e-8, 0, 1e-8):
                lon = (index*30 + delta) % 360
                with patch("hora_calculator.moon_tracker.get_moon_sidereal_longitude", return_value=(lon, 13, "Swiss Ephemeris")):
                    result = moon_position(self.instant)
                from hora_calculator.moon_tracker import SIGNS
                self.assertEqual(result["zodiac_sign"], SIGNS[((index-1) if delta < 0 else index) % 12])

    def test_dms_carries_and_wrapping(self):
        cases = ((12 + 59.8/3600, "12° 01′ 00″"),
                 (12 + 59/60 + 59.8/3600, "13° 00′ 00″"),
                 (359 + 59/60 + 59.8/3600, "00° 00′ 00″"),
                 (360, "00° 00′ 00″"), (-1, "359° 00′ 00″"))
        for value, expected in cases:
            self.assertEqual(format_longitude(value), expected)
        self.assertEqual(format_longitude(29.99999, within_sign=True), "29° 59′ 59″")

    def test_invalid_missing_naive_and_unsupported_dates(self):
        for value in ("2026-02-30T12:00:00+05:30", "2026-10-21T25:00:00+05:30",
                      "2026-10-21T09:30:00", "2026-10-21", 1792531800, None, "garbage"):
            self.assertEqual(self.client.post("/api/moon/position", json={"timestamp": value}).status_code, 422)
        self.assertEqual(self.client.post("/api/moon/position", json={}).status_code, 422)
        with patch("web_app.moon_position", side_effect=swe.Error("outside available ephemeris")):
            response = self.client.post("/api/moon/position", json={"timestamp": self.instant.isoformat()})
            self.assertEqual(response.status_code, 422)
            self.assertIn("outside available ephemeris", response.json()["detail"])
        self.assertEqual(self.client.post("/api/moon/position", json={"timestamp":"9999-12-31T12:00:00+05:30"}).status_code, 422)

    def test_engine_disclosure_and_assets(self):
        with patch("hora_calculator.moon_tracker.get_moon_sidereal_longitude", return_value=(40,13,"Moshier Ephemeris")):
            result = moon_position(self.instant)
            self.assertTrue(result["ephemeris_status"]["fallback"])
            self.assertIn("Moshier", result["ephemeris_status"]["note"])
        root = Path(__file__).resolve().parents[1]
        for asset in ("moon-tracker.js", "index.html", "app.js", "style.css"):
            for folder in ("static", "public", "public/static"):
                self.assertEqual((root/asset).read_bytes(), (root/folder/asset).read_bytes())
        self.assertIn("moonTracker", self.client.get("/static/moon-tracker.js").text)


if __name__ == "__main__":
    unittest.main()
