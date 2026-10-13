"""
Integration tests for the Vedic Hora & Sukshma Hora web application.
Validates the FastAPI server endpoints, calculations, JSON serialization,
Excel downloads, and ReportLab PDF downloads.
"""

import unittest
import json
from datetime import datetime
from fastapi.testclient import TestClient

from web_app import app


class TestWebApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_serve_index(self):
        """Root GET / serves the HTML single-page frontend."""
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers.get("content-type", ""))
        self.assertIn("Vedic Hora & Sukshma Hora Calculator", response.text)

    def test_static_files(self):
        """Static assets /static/style.css and /static/app.js are served properly."""
        res_css = self.client.get("/static/style.css")
        self.assertEqual(res_css.status_code, 200)
        self.assertIn("text/css", res_css.headers.get("content-type", ""))

        res_js = self.client.get("/static/app.js")
        self.assertEqual(res_js.status_code, 200)
        self.assertIn("javascript", res_js.headers.get("content-type", ""))

    def test_get_locations(self):
        """GET /api/locations returns all 4 configured presets including Visakhapatnam."""
        response = self.client.get("/api/locations")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("locations", data)
        self.assertEqual(len(data["locations"]), 4)

        # Confirm Visakhapatnam coordinates
        ap = next((loc for loc in data["locations"] if loc["id"] == "4"), None)
        self.assertIsNotNone(ap)
        self.assertIn("Visakhapatnam", ap["name"])
        self.assertAlmostEqual(ap["latitude"], 17.6868, places=3)
        self.assertAlmostEqual(ap["longitude"], 83.2185, places=3)

    def test_solar_times_endpoint(self):
        """GET /api/solar-times returns sunrise, sunset, and day ruler."""
        response = self.client.get("/api/solar-times?date=2026-10-13&location_id=4")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("sunrise", data)
        self.assertIn("sunset", data)
        self.assertIn("day_ruler", data)

    def test_calculate_endpoint(self):
        """POST /api/calculate returns structured Hora & Sukshma subdivision rows."""
        payload = {
            "date_str": "2026-10-13",
            "from_time": "08:00",
            "to_time": "12:00",
            "location_id": "4",
        }
        response = self.client.post("/api/calculate", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["location"]["name"], "Andhra Pradesh (Visakhapatnam)")
        self.assertIn("rows", data)
        self.assertGreater(len(data["rows"]), 0)

        # Check row structure
        first_row = data["rows"][0]
        self.assertIn("subdivision_name", first_row)
        self.assertIn("time_range", first_row)
        self.assertIn("minutes", first_row)
        self.assertIn("ruler_vedic", first_row)
        self.assertIn("is_main_ruler", first_row)

    def test_excel_download_endpoint(self):
        """POST /api/download/excel returns an openxml Excel spreadsheet."""
        payload = {
            "date_str": "2026-10-13",
            "from_time": "08:00",
            "to_time": "10:00",
            "location_id": "1",
        }
        response = self.client.post("/api/download/excel", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml", response.headers.get("content-type", ""))
        self.assertTrue(response.content.startswith(b"PK"))
        self.assertGreater(len(response.content), 2000)

    def test_pdf_download_endpoint(self):
        """POST /api/download/pdf returns an A4 portrait PDF document."""
        payload = {
            "date_str": "2026-10-13",
            "from_time": "08:00",
            "to_time": "10:00",
            "location_id": "1",
        }
        response = self.client.post("/api/download/pdf", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("content-type"), "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertGreater(len(response.content), 2000)

    def test_invalid_date_or_location(self):
        """Validation errors return HTTP 422 or 400 with helpful messages."""
        # Invalid date format
        res1 = self.client.post("/api/calculate", json={
            "date_str": "invalid-date",
            "from_time": "08:00",
            "to_time": "10:00",
            "location_id": "1",
        })
        self.assertIn(res1.status_code, [400, 422])

        # Invalid location id
        res2 = self.client.post("/api/calculate", json={
            "date_str": "2026-10-13",
            "from_time": "08:00",
            "to_time": "10:00",
            "location_id": "999",
        })
        self.assertIn(res2.status_code, [400, 422])


if __name__ == "__main__":
    unittest.main()
