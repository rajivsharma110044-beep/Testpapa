# Vedic Hora & Sukshma Hora Calculator (Swiss Ephemeris & Web App)

A high-precision Vedic astrology engine, fast web application, and executive report generator that calculates:
1. **Traditional Vedic Planetary Horas** based on local sunrise and sunset.
2. **Seven-part Sukshma Hora subdivisions** with zero timing drift.
3. **Moon Sidereal Nakshatras & Padas** (27 Nakshatras, 13°20' each; 4 Padas, 3°20' each) under the **Lahiri / Chitrapaksha Ayanamsha** using Swiss Ephemeris (`pyswisseph`).
4. **Interactive Single-Page Web Application**: Live on-screen schedule, freeze panes, light/dark themes, and quick time presets.
5. **Spreadsheet-style Excel Reports (`.xlsx`)** and **A4 Portrait PDF Reports** with exact handwriting space and pastel planetary fills.

---

## 🌐 Fast Web Application (Recommended)

To launch the web application:

```powershell
python web_app.py
```

Then open your browser to:
```text
http://127.0.0.1:8000
```

### Web Features:
- **Date & Location**: Select date and pick from top Indian locations (including Andhra Pradesh - Visakhapatnam coordinates).
- **Quick Preset Buttons**: One-click configuration for *Full Vedic Day*, *Daytime (Dina Horas)*, *Nighttime (Ratri Horas)*, *Morning*, *Afternoon*, or *Evening*.
- **Astronomical Dashboard**: View Sunrise, Sunset, Vedic Day Ruler (Vara Lord), and current Moon Nakshatra & Pada.
- **Interactive Schedule Table**: Pinned freeze panes for Subdivision and Time columns, sticky headers, and minute grids.
- **Ruler Filter & View Toggles**: Filter subdivisions by ruling planet, switch between *Handwriting View* and *Compact View*.
- **One-Click Downloads**: Download the complete table as Excel (`.xlsx`) or Portrait PDF (`.pdf`), or print directly.

---

## Sub-Sub Hora tab (Phase 3)

Run `python web_app.py` and open `http://127.0.0.1:8000/#sub-sub-hora`.
Choose Date, Location, FROM and TO, then **Generate Sub-Sub Hora**. The
existing controls, four location presets, quick presets and theme are reused.
The original Hora and Nakshatra tabs retain their own inputs and results.

Each existing Sub-Hora is divided into seven parts, starting with its own
ruler: 49 Sub-Sub Horas per complete Main Hora. Calculations retain the
original engine's microsecond precision. Display times use nearest-second
rounding consistently across the preview, Excel and PDF. Rows are filtered
by actual overlap with the requested interval; the first and last rows retain
their complete planetary boundaries. Ranges such as 22:00 to 02:00 cross
midnight automatically. Hover over either time in the preview to see its date.

Use **Download Excel** or **Download PDF** after generating. Both export the
last generated query, with identical five-column data, thin borders, blank
writing space below each row's text, and repeated headings on A4 portrait
pages. Additional pages are used instead of shrinking a complete Hora onto
one page. Exact boundaries take precedence over whole-minute writing boxes.

Implementation files: `hora_calculator/sukshma_hora.py` (shared subdivision
wrapper), `hora_calculator/sub_sub_hora.py` (shared rows and display rounding),
`hora_calculator/sub_sub_exporter.py` (Excel/PDF), `web_app.py` (new endpoints),
`index.html`, `app.js`, `style.css` (new tab, synchronized into `static/`,
`public/`, `public/static/`), `tests/test_sub_sub_hora.py`, `requirements.txt`
(Windows timezone data), `requirements-dev.txt`, and this README.

Validation: `python -m pip install -r requirements-dev.txt`, then
`python -m unittest discover -s tests -v`.

The original solar engine independently solves sunrise from the previous
sunset and from local midnight. At the join between two Vedic days, these
parent timestamps can differ by about 40 microseconds. Phase 3 deliberately
preserves those existing parent timestamps; all seven children cover each
individual parent exactly and displayed second-level boundaries agree.

## Quick Start Guide (Beginner Friendly)

### 1. Open the Project in VS Code
Open VS Code, then click **File > Open Folder...** and select this directory (`E:\sub divisions`).

Open the integrated terminal in VS Code using the shortcut:
```text
Ctrl + `  (backtick key, above Tab)
```
or click **Terminal > New Terminal** from the top menu.

---

### 2. Create and Activate Virtual Environment (Windows PowerShell)

In the VS Code terminal, run:

```powershell
# 1. Create a virtual environment named 'venv'
python -m venv venv

# 2. Activate the virtual environment
.\venv\Scripts\Activate.ps1
```

> **Note:** If PowerShell displays an execution policy error, run this one-time command:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```
> Then run `.\venv\Scripts\Activate.ps1` again.

---

### 3. Install Dependencies

Install the required packages using pip:

```powershell
pip install -r requirements.txt
```

This installs:
- `pyswisseph`: Python interface to the Swiss Ephemeris astronomical calculation library.
- `openpyxl`: Excel spreadsheet generation and styling library.

---

### 4. Swiss Ephemeris Configuration

The application includes high-precision analytical calculations out of the box using Swiss Ephemeris's built-in **Moshier ephemeris engine**. No external ephemeris files are required for operation.

If you have downloaded Swiss Ephemeris compressed ephemeris files (`.se1` files from Astrodienst), you can optionally place them in a folder and configure `SWISS_EPHE_PATH` in `hora_calculator/config.py`:
```python
SWISS_EPHE_PATH = r"C:\path\to\ephe"
```
The application will automatically detect and use the `.se1` files if available, and gracefully falls back to the built-in Moshier analytical model otherwise.

---

### 5. Running the Application

To run the interactive calculator:

```powershell
python main.py
```

### 6. Application Workflow

When you run `python main.py`:

#### Step A: Select Location
```text
============================================
     HORA & SUKSHMA HORA CALCULATOR
============================================

Select your location:

1. New Delhi
2. South Mumbai
3. Jamshedpur
4. Andhra Pradesh
```

- Options `1`, `2`, `3`, or `4` automatically load preset coordinates:
  - **New Delhi**: Latitude 28.6139° N, Longitude 77.2090° E
  - **South Mumbai (Gateway of India)**: Latitude 18.9220° N, Longitude 72.8347° E
  - **Jamshedpur**: Latitude 22.8046° N, Longitude 86.2029° E
  - **Andhra Pradesh (Visakhapatnam)**: Latitude 17.6868° N, Longitude 83.2185° E

#### Step B: Enter Date and Time Range
```text
Enter date (YYYY-MM-DD): 2026-10-13
Enter FROM time (HH:MM): 08:00
Enter TO time (HH:MM): 12:00
```
- Uses standard 24-hour time.
- **Midnight crossing support**: Ranges such as `22:00` to `04:00` automatically detect crossing into the next calendar day.
- **Pre-sunrise support**: Times before local sunrise (e.g., `04:00` to `06:00`) are mapped to the preceding Vedic day's Ratri Horas.

---

### 7. Generated Excel Report

After calculating, the application automatically saves a formatted `.xlsx` workbook:
```text
================================================================================
SUCCESS! EXCEL WORKBOOK SAVED:
Path: E:\sub divisions\Hora_Report_2026-10-13.xlsx
================================================================================
```

#### Workbook Contents:
1. **Sheet 1: `Hora & Sukshma Schedule`**:
   - Distinct header block for each main Hora (e.g. `CHANDRA HORA`, `08:16:00 – 09:16:00`, `Main Hora duration: 57m 48s`).
   - 7 subdivision rows with exact start and end times in `HH:MM` and `HH:MM:SS`.
   - Horizontal minute columns (`08:16`, `08:17`, `08:18`...) showing minute numbers (`16`, `17`, `18`...).
   - Shared boundary minutes (e.g., minute 24 appearing in both row 1 and row 2 when the boundary falls at 08:24:34).
   - Soft pastel background colors for each planetary ruler.
   - Freeze panes enabled on subdivision and time columns.
2. **Sheet 2: `Moon Nakshatra Report`**:
   - Starting and ending Moon longitude (° ' ") and Nakshatra/Pada.
   - Chronological table of Nakshatra and Pada spans with durations.
   - Exact transition timestamps calculated using sub-second bisection.

---

## Astrological & Astronomical Calculation Principles

### 1. Traditional Sunrise-Based Planetary Horas
- In Vedic astrology, a day begins at **local sunrise** and ends at the **next local sunrise**.
- **Daytime (Dina)**: Local sunrise to local sunset, divided into **12 equal Horas**.
  - Duration = `(sunset - sunrise) / 12`.
- **Nighttime (Ratri)**: Local sunset to next sunrise, divided into **12 equal Horas**.
  - Duration = `(next_sunrise - sunset) / 12`.
- Main Horas do **not** have a fixed 60-minute duration; they vary dynamically with latitude and season.

### 2. Weekday Ruler & Chaldean Planetary Sequence
- The weekday ruler is determined by the day of the **local sunrise**:
  - Sunday: Sun (**Surya**)
  - Monday: Moon (**Chandra**)
  - Tuesday: Mars (**Mangal**)
  - Wednesday: Mercury (**Budh**)
  - Thursday: Jupiter (**Guru**)
  - Friday: Venus (**Shukra**)
  - Saturday: Saturn (**Shani**)
- The first Hora after sunrise is ruled by that weekday's ruler.
- Subsequent Horas follow the cyclic **Chaldean sequence**:
  $$\text{Saturn (Shani)} \to \text{Jupiter (Guru)} \to \text{Mars (Mangal)} \to \text{Sun (Surya)} \to \text{Venus (Shukra)} \to \text{Mercury (Budh)} \to \text{Moon (Chandra)} \to \text{repeat}$$
- Exactly 24 Horas later, at the next sunrise, the sequence lands on the ruling planet of the following weekday.

### 3. Sukshma Hora (7 Equal Subdivisions)
- Every individual main Hora is divided into **7 equal-duration parts**:
  $$\text{Sukshma Duration} = \frac{\text{Main Hora Duration}}{7}$$
- The 7 subdivisions begin with the **main Hora ruler** and cycle through the Chaldean sequence:
  - *Chandra Hora*: Chandra $\to$ Shani $\to$ Guru $\to$ Mangal $\to$ Surya $\to$ Shukra $\to$ Budh
  - *Shani Hora*: Shani $\to$ Guru $\to$ Mangal $\to$ Surya $\to$ Shukra $\to$ Budh $\to$ Chandra
  - *Guru Hora*: Guru $\to$ Mangal $\to$ Surya $\to$ Shukra $\to$ Budh $\to$ Chandra $\to$ Shani
- Fractional seconds are preserved with microsecond precision, ensuring zero time drift.

### 4. Lahiri Sidereal Nakshatras & Transitions
- Zodiac: **Sidereal** using **Lahiri (Chitrapaksha)** ayanamsha (`swe.SIDM_LAHIRI`).
- 27 equal divisions of 360° ($13^\circ 20'$ each).
- 4 equal Padas per Nakshatra ($3^\circ 20'$ each).
- When a transition occurs within the requested interval, a high-precision **bisection search** identifies the exact second the Moon crosses the boundary.

---

## Running the Automated Test Suite

To run all automated unit tests:

```powershell
python run_tests.py
```

All 29 tests validate:
- Preset coordinates (New Delhi, South Mumbai, Jamshedpur, and Andhra Pradesh - Visakhapatnam).
- Lahiri ayanamsha and Swiss Ephemeris solar rise/set routines.
- UTC and Julian Day conversions (no double-conversions).
- Midnight crossing and pre-sunrise interval queries.
- Chaldean planetary sequences and 24-step day progression.
- Exact 7 equal subdivisions and zero timing gaps.
- Boundary minute sharing in the minute grid.
- 27 Nakshatras, 4 Padas, boundary longitude edge cases, and bisection transitions.
- Openpyxl Excel workbook creation, styles, and sheet structures.

---

## Project Structure

```text
e:/sub divisions/
├── main.py                     # Root executable script (python main.py)
├── run_tests.py                # Automated test runner (python run_tests.py)
├── requirements.txt            # Project dependencies
├── README.md                   # Beginner-friendly documentation
├── hora_calculator/
│   ├── __init__.py             # Package initialization
│   ├── config.py               # Location presets, AP coordinates, planetary sequences
│   ├── location_manager.py     # Interactive location prompts & presets lookup
│   ├── time_utils.py           # Timezone conversion (IST/UTC), JD UT, minute intervals
│   ├── swiss_ephemeris.py      # Swiss Ephemeris Lahiri calculations & sunrise/sunset
│   ├── hora_calculator.py      # Traditional Dina/Ratri Horas & interval querying
│   ├── sukshma_hora.py         # 7-part subdivision engine & Chaldean cycle
│   ├── nakshatra.py            # 27 Nakshatras, 4 Padas & bisection transitions
│   └── excel_exporter.py       # Openpyxl spreadsheet exporter with minute grid
└── tests/
    ├── __init__.py
    ├── test_location_manager.py
    ├── test_time_utils.py
    ├── test_swiss_ephemeris.py
    ├── test_planetary_sequence.py
    ├── test_hora_calculator.py
    ├── test_sukshma_hora.py
    ├── test_nakshatra.py
    └── test_excel_exporter.py
```
