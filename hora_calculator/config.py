"""
Configuration settings for the Vedic Hora and Sukshma Hora Calculator.
Contains location presets, planetary sequences, Nakshatra names, and ephemeris options.
"""

from typing import Dict, Any

# Default Timezone for all presets (Indian Standard Time)
DEFAULT_TIMEZONE = "Asia/Kolkata"

# Top-level Location Presets
# User can modify or add coordinates here
LOCATION_PRESETS: Dict[str, Dict[str, float]] = {
    "1": {
        "name": "New Delhi",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "elevation": 216.0,
    },
    "2": {
        "name": "South Mumbai (Gateway of India)",
        "latitude": 18.9220,
        "longitude": 72.8347,
        "elevation": 11.0,
    },
    "3": {
        "name": "Jamshedpur",
        "latitude": 22.8046,
        "longitude": 86.2029,
        "elevation": 135.0,
    },
    "4": {
        "name": "Andhra Pradesh (Visakhapatnam)",
        "latitude": 17.6868,
        "longitude": 83.2185,
        "elevation": 45.0,
    },
}

# Chaldean Planetary Sequence (slowest to fastest geocentric apparent motion)
# Saturn -> Jupiter -> Mars -> Sun -> Venus -> Mercury -> Moon
PLANET_CHALDEAN_ORDER = [
    {"id": "SATURN", "english": "Saturn", "vedic": "Shani", "color_hex": "4A5568"},
    {"id": "JUPITER", "english": "Jupiter", "vedic": "Guru", "color_hex": "D69E2E"},
    {"id": "MARS", "english": "Mars", "vedic": "Mangal", "color_hex": "E53E3E"},
    {"id": "SUN", "english": "Sun", "vedic": "Surya", "color_hex": "DD6B20"},
    {"id": "VENUS", "english": "Venus", "vedic": "Shukra", "color_hex": "319795"},
    {"id": "MERCURY", "english": "Mercury", "vedic": "Budh", "color_hex": "38A169"},
    {"id": "MOON", "english": "Moon", "vedic": "Chandra", "color_hex": "3182CE"},
]

# Weekday rulers (Planetary Day starts at local sunrise)
# Python weekday(): 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
WEEKDAY_RULERS = {
    0: "Chandra",  # Monday -> Moon
    1: "Mangal",   # Tuesday -> Mars
    2: "Budh",     # Wednesday -> Mercury
    3: "Guru",     # Thursday -> Jupiter
    4: "Shukra",   # Friday -> Venus
    5: "Shani",    # Saturday -> Saturn
    6: "Surya",    # Sunday -> Sun
}

# 27 Nakshatras in chronological order (each spans 13°20' = 13.333333° sidereal longitude)
NAKSHATRAS = [
    {"index": 1, "name": "Ashwini", "ruler": "Ketu", "span_start_deg": 0.0},
    {"index": 2, "name": "Bharani", "ruler": "Shukra", "span_start_deg": 13.333333333333334},
    {"index": 3, "name": "Krittika", "ruler": "Surya", "span_start_deg": 26.666666666666668},
    {"index": 4, "name": "Rohini", "ruler": "Chandra", "span_start_deg": 40.0},
    {"index": 5, "name": "Mrigashira", "ruler": "Mangal", "span_start_deg": 53.333333333333336},
    {"index": 6, "name": "Ardra", "ruler": "Rahu", "span_start_deg": 66.66666666666667},
    {"index": 7, "name": "Punarvasu", "ruler": "Guru", "span_start_deg": 80.0},
    {"index": 8, "name": "Pushya", "ruler": "Shani", "span_start_deg": 93.33333333333333},
    {"index": 9, "name": "Ashlesha", "ruler": "Budh", "span_start_deg": 106.66666666666667},
    {"index": 10, "name": "Magha", "ruler": "Ketu", "span_start_deg": 120.0},
    {"index": 11, "name": "Purva Phalguni", "ruler": "Shukra", "span_start_deg": 133.33333333333334},
    {"index": 12, "name": "Uttara Phalguni", "ruler": "Surya", "span_start_deg": 146.66666666666666},
    {"index": 13, "name": "Hasta", "ruler": "Chandra", "span_start_deg": 160.0},
    {"index": 14, "name": "Chitra", "ruler": "Mangal", "span_start_deg": 173.33333333333334},
    {"index": 15, "name": "Swati", "ruler": "Rahu", "span_start_deg": 186.66666666666666},
    {"index": 16, "name": "Vishakha", "ruler": "Guru", "span_start_deg": 200.0},
    {"index": 17, "name": "Anuradha", "ruler": "Shani", "span_start_deg": 213.33333333333334},
    {"index": 18, "name": "Jyeshtha", "ruler": "Budh", "span_start_deg": 226.66666666666666},
    {"index": 19, "name": "Mula", "ruler": "Ketu", "span_start_deg": 240.0},
    {"index": 20, "name": "Purva Ashadha", "ruler": "Shukra", "span_start_deg": 253.33333333333334},
    {"index": 21, "name": "Uttara Ashadha", "ruler": "Surya", "span_start_deg": 266.6666666666667},
    {"index": 22, "name": "Shravana", "ruler": "Chandra", "span_start_deg": 280.0},
    {"index": 23, "name": "Dhanishta", "ruler": "Mangal", "span_start_deg": 293.3333333333333},
    {"index": 24, "name": "Shatabhisha", "ruler": "Rahu", "span_start_deg": 306.6666666666667},
    {"index": 25, "name": "Purva Bhadrapada", "ruler": "Guru", "span_start_deg": 320.0},
    {"index": 26, "name": "Uttara Bhadrapada", "ruler": "Shani", "span_start_deg": 333.3333333333333},
    {"index": 27, "name": "Revati", "ruler": "Budh", "span_start_deg": 346.6666666666667},
]

# Swiss Ephemeris Settings
# Ayanamsha: Lahiri (Chitrapaksha)
AYANAMSHA_MODE = "LAHIRI"

# Ephemeris path (None uses pyswisseph built-in or Moshier fallback)
SWISS_EPHE_PATH = None

# Solar Rise/Set Method:
# 'STANDARD' uses astronomical rise (upper limb with refraction, standard for ephemeris)
# 'DISC_CENTER' uses solar disc center
SOLAR_CALC_METHOD = "STANDARD"

# Excel Worksheet & Printing Settings
# Printing Mode:
# 'HANDWRITING' (Default) - Generates spacious A4 landscape layout (~3 Horas per page)
# with large individual minute boxes (28pt row height) for handwriting observations.
# 'COMPACT' - Compresses the entire schedule onto 1 A4 page with smaller row heights (20pt).
PRINT_MODE = "HANDWRITING"

HANDWRITING_ROW_HEIGHT = 28.0
COMPACT_ROW_HEIGHT = 20.0
MINUTE_COL_WIDTH = 7.5
HORAS_PER_PAGE = 3  # Number of Hora sections per A4 landscape page in Handwriting mode
