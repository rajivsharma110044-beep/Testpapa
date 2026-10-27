# Vedic Hora & Sukshma Hora Calculator (Swiss Ephemeris & Web App)

A high-precision Vedic astrology engine, fast web application, and executive report generator that calculates:
1. **Traditional Vedic Planetary Horas** based on local sunrise and sunset.
2. **Seven-part Sukshma Hora subdivisions** with zero timing drift.
3. **Moon Sidereal Nakshatras & Padas** (27 Nakshatras, 13°20' each; 4 Padas, 3°20' each) under the **Lahiri / Chitrapaksha Ayanamsha** using Swiss Ephemeris (`pyswisseph`).
4. **Interactive Single-Page Web Application**: Live on-screen schedule, freeze panes, light/dark themes, and quick time presets.
5. **Spreadsheet-style Excel Reports (`.xlsx`)** and **A4 Portrait PDF Reports** with exact handwriting space and pastel planetary fills.

---

## Phase 7: D1 Lagna and D9 Navamsa

Open **D1 & D9 Charts** or `/#d1-d9`. Choose a date, exact time including
seconds, and one of the existing city presets, then generate both North Indian
charts. Andhra Pradesh retains the existing **Visakhapatnam** coordinates.
Desktop shows equal-width charts side by side; mobile stacks them. Click either
chart to enlarge it, and expand **Planetary Positions** for the ten objects,
unrounded numeric longitudes, signs, whole-sign houses and planetary motion.
Displayed decimals are formatted only after placements have been calculated.

`POST /api/charts/d1-d9` (also `/charts/d1-d9`) accepts:

```json
{"timestamp":"2026-10-27T08:15:17+05:30","location_id":"1"}
```

The timestamp must have an explicit offset. The UI uses standard **IST
(UTC+05:30)** even for historical dates, matching the Phase 6 Moon lookup.
The server converts to Julian Day UT; D1 and D9 share the identical timestamp
and one planetary calculation. Lahiri geocentric positions and sidereal
`houses_ex(..., b"W", FLG_SIDEREAL)` reuse the D2 calculation services. No second
ayanamsha subtraction occurs. Mean Rahu is retained and Ketu is derived exactly
180 degrees opposite, without another node calculation. Ascendant has no
retrograde status. The existing Nakshatra classifier now accepts an already
calculated longitude, avoiding a second lunar calculation for the chart summary.

D1 sign is `floor(longitude / 30) + 1`; displayed house is
`(object_sign - ascendant_sign) % 12 + 1`. D9 divides each sign into nine
half-open 3°20′ parts. Movable signs start in the same sign, fixed signs in the
ninth inclusive, and dual signs in the fifth inclusive; subsequent parts advance
one sign. Absolute full-precision longitude is compared directly against the
107 internal boundaries, avoiding cancellation from subtracting sign starts.
The D9 Ascendant uses that same transformation; D9 houses are relative to it.

The shared SVG renderer supports D1, D2 and D9. Houses remain fixed anticlockwise
from the top-centre Lagna. Text uses the available polygon width and accommodates
all ten objects even in a triangular house, without clipping or overlapping.
D2 calculations, simulation controls and transition detection retain their
existing behavior. This phase adds no chart PDF export; existing export endpoints
are preserved.

Validation commands:

```powershell
python -m unittest discover -s tests -p 'test_*.py' -v
node --test --test-isolation=none tests/test_d1_d9_frontend.cjs tests/test_d2_frontend.cjs tests/test_d2_transitions_frontend.cjs
python tests/browser_d1_d9.py
python tests/browser_d2.py
python tests/browser_moon_tracker.py
```

The new tests check every exact Navamsa boundary and both adjacent floats,
all modalities, standard IST historical conversion, location-dependent
Ascendants against an independent horizon formula, identical timestamps,
node conventions, request validation and asset parity. D1/D9 signs for all ten
objects also match the published **7 December 1996, 10:34 IST, Chennai
(13.0878 N, 80.2785 E)** fixture in
[PyJHora's divisional chart tests](https://github.com/naturalstupid/PyJHora/blob/main/src/jhora/tests/pvr_tests.py).
Its D1 degrees are published to .01 degree and are compared with .02-degree
tolerance (the reference's apparent/true-position settings can differ slightly);
all expected D1/D9 signs must match exactly. Browser tests check every house with
ten occupants, mobile stacking, expansion, error recovery, duplicate submission,
navigation, and the live tracker. Screenshots and logs stay in ignored
`tests/scratch/`. To check an accessible Vercel Preview or Production deployment,
set `CHART_TEST_BASE_URL` before running `tests/browser_d1_d9.py`.

Deployment remains the existing FastAPI/Python backend in `api/index.py`, with
same-origin API requests and synchronized root, `static/`, `public/`, and
`public/static/` assets. No external Python host or frontend API secret is needed.
The backend does not write chart files at runtime. The actual ephemeris engines
and fallback note are returned and displayed. No `.se1` data is added: the
application's existing Swiss-to-Moshier fallback remains explicit; unsupported
dates return HTTP 422 instead of fabricated positions. Swiss Ephemeris licensing
continues to apply to the existing application (AGPL or a professional license);
this phase neither bundles extra ephemeris data nor changes the project's license.
See [Swiss Ephemeris licensing](https://www.astro.com/swisseph/swisseph.htm) and
[Vercel Python runtime requirements](https://vercel.com/docs/functions/runtimes/python).
The existing project is `abhishek007/testpapa`, connected to the existing private
GitHub repository `rajivsharma110044-beep/Testpapa`, production branch `main`.
Vercel's FastAPI preset and existing `pip install -r requirements.txt` command
are retained. The verified Preview build used **Python 3.12 on Linux**, including
the native `pyswisseph` extension, and produced a **25.36 MB** function. All 36
live API/asset/export checks passed, including all four locations, historical and
future charts, independent Moon agreement and locally verified longitudes. No
runtime or dependency changes were required. `.vercelignore` excludes local
environments, secret files, caches, tests and generated reports from CLI uploads.
The local suite passed **103 Python tests with no skips**, **12 JavaScript
tests**, and the existing **6 D2 + 4 Moon Chromium tests**. New/deployed browser
checks cover the new chart and original feature flows, desktop/mobile geometry,
and actual download buttons. Test output and screenshots are kept out of Git.

Live regression command (use an authenticated Vercel cookie jar via
`CHART_TEST_COOKIE_FILE` only when the Preview is protected):

```powershell
python tests/verify_phase7_deployment.py https://testpapa.vercel.app
```

## Phase 6: Live Moon Tracker and timestamp lookup

Open **Live Moon Tracker** (or `/#moon`) for two large live cards and an
independent **Find Moon Degree at Any Date & Time** panel. The IST clock
uses the current absolute browser time each second. While the tab is visible,
the Moon requests a fresh Swiss Ephemeris calculation every second; requests
never overlap, and no speed-based interpolation or artificial movement is used.
Returning from suspension, switching back to the tracker, or reconnecting
immediately requests a fresh position. Errors label the last calculated position
and its timestamp instead of presenting stale data as current.

`GET /api/moon/position` calculates server current time.
`POST /api/moon/position` accepts an explicit ISO timestamp, for example:

```json
{"timestamp":"2026-10-21T09:30:17+05:30"}
```

Both call `hora_calculator/moon_tracker.py`, which reuses the existing
`get_moon_sidereal_longitude` engine and ephemeris configuration. Lahiri mode is
initialized in the calling worker, UTC is converted to Julian Day UT, and
`FLG_SIDEREAL | FLG_SWIEPH | FLG_SPEED` returns geocentric ecliptic longitude.
No ayanamsha is subtracted again. See the
[Swiss Ephemeris programming reference](https://www.astro.com/swisseph/swephprg.htm).

Responses include the exact UTC and IST timestamps, absolute and within-sign
longitude (numeric and DMS), sign, Nakshatra, Pada, and the actual ephemeris
engine/status. Existing Moshier fallback is explicitly disclosed in both cards.
Unavailable ephemeris dates return HTTP 422 with a meaningful error; naive,
invalid and missing timestamps are rejected. The UI always interprets inputs
as standard IST (UTC+05:30), including dates before Indian standardization;
it does not silently apply historical Kolkata local-mean-time offsets.

The selected-time request, error and result have separate state from the live
tracker. Clearing a result affects only the lookup. Whole-arcsecond DMS carries
across seconds/minutes and wraps at 360°. Within-sign rounding is capped at
29°59′59″ until the unrounded longitude crosses the sign boundary, keeping the
display in [0°,30°). Sign, Nakshatra and Pada use unrounded positions.

Changed sources: `web_app.py`, `hora_calculator/moon_tracker.py`,
`moon-tracker.js`, `app.js`, `index.html`, `style.css`, this README,
`tests/test_moon_tracker.py`, and `tests/browser_moon_tracker.py`.
Frontend assets are synchronized into `static/`, `public/`, `public/static/`.

Validation commands:

```bash
python run_tests.py
node --test --test-isolation=none tests/test_d2_frontend.cjs tests/test_d2_transitions_frontend.cjs
python tests/browser_moon_tracker.py
python tests/browser_d2.py
```

The Phase 6 tests cover historical and future lookups, one-second changes,
UTC midnight/year/leap-day conversions, Lahiri vs tropical-minus-ayanamsha,
configuration across worker threads, every Nakshatra/Pada boundary, all zodiac
boundaries, DMS carry/wrap, invalid and unavailable dates, actual engine
disclosure, shared live/lookup instant agreement and deployment asset parity.
Chromium checks run in a non-IST browser timezone and cover live updates during
a delayed lookup, clear, errors/reconnection, all navigation tabs, seconds,
the current-time shortcut, and desktop/mobile light/dark layouts.

Phase 6 validation on 23 October 2026: full Python suite **94 passed,
1 skipped** (the existing PDF export inspection needs optional `pypdf`);
all **9 Moon-specific Python tests passed**, including a separate rerun after
adding pre-standardization IST coverage; **10 JavaScript tests passed**;
**4 Moon Chromium tests and 6 existing D2 Chromium tests passed**.
Desktop, mobile and dark-theme screenshots were visually inspected.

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

## Exact D2 Planetary Transitions (Phase 5)

Open `http://127.0.0.1:8000/#d2`, select date, location, FROM and TO, then click
**Find Exact D2 Changes**. This also generates the Hora charts if needed.
The detector scans the complete selected range, including midnight crossings.

- **Exact D2 Transition Timeline** appears below the Hora cards, with dates,
  IST times, object, previous/new D2 sign, change type and active Hora.
  Filter All, Ascendant only, or planetary D2 sign changes only. The summary
  always describes the complete result, including first/last event times.
- **Changes During This Hora** expands beneath each existing chart. Events
  are grouped from the same backend event list and limited to the selected
  overlap. Chart-start timestamps remain unchanged. An Ascendant event is
  reported once as the cause of recalculated houses, rather than as nine
  independent planetary D2 sign events.
- Click any table row or card event to compare actual Swiss Ephemeris charts
  **one second before and one second after** the detected instant. The view
  shows the cause, longitude, signs, houses, active Hora and numerical bracket.
  Changed labels and affected houses are highlighted. Desktop charts sit
  side by side; mobile charts stack. Close events are identified because the
  requested ±1 second comparison may include more than one actual change.
- The simulator uses purple diamond markers for Ascendant events and orange
  circles for planetary D2 sign events. Hover for details, click to calculate
  at that exact event timestamp, or use **Previous/Next D2 Change**. Event
  details remain visible at that instant. Existing Hora navigation, slider
  precision, typed input and playback continue working. Editing the query
  clears old events and aborts superseded transition requests.
- Empty results explicitly say **No D2 placement changes detected during
  this interval.**

### Search method and precision

`hora_calculator/d2_transitions.py` searches only D1 sidereal midpoints
`15° + 30° × k`. Under classical Parashari D2, these can change Cancer/Leo
placement. A D1 sign boundary or 359°/0° wrap preserves the D2 sign and does
not become a false event.

The search begins with windows no larger than five minutes and exact Swiss
longitude/speed evaluations. Conservative acceleration envelopes certify
that a window cannot reach a midpoint or that its motion is monotonic.
Ambiguous windows are subdivided even when both endpoint placements agree.
This handles stationary points and retrograde recrossings without comparing
only Hora snapshots or interpolating placements. Candidate crossings are
bracketed and bisected to at most **0.002 seconds**. Placements are confirmed
on both sides, with smaller confirmation offsets for close crossings.
An exact stationary touch without a lasting sign change is discarded.

The reported instant normally uses the forward-time edge of the refined
bracket, so simulation shows the newly entered state. Exactly confirmed
query endpoints retain their endpoint timestamp. Numerical precision is
relative to the installed ephemeris; it is **not a guarantee of absolute
one-second astronomical accuracy**. Separate tighter root calculations
validated real Ascendant results within 0.002 seconds at all four presets.

Both FROM and TO are included in transition search results. Hora cards use
`[Hora start, Hora end)` ownership; only an event at the final selected TO
is included in the last overlapping card. Active Hora is always determined
at the actual event timestamp. These fields are separate in the API, so
shared-boundary events do not appear twice in adjacent cards.

All astronomical settings remain in the existing D2 service. Its new scalar
state helper shares the existing geocentric sidereal flags and mean-node
convention. The Ascendant search uses `houses_ex2` to obtain the same local
sidereal horizon plus speed; original chart Ascendants still use `houses_ex`.
Both functions use Lahiri and the original location coordinates. See the
[Swiss Ephemeris house API](https://www.astro.com/swisseph/swephprg.pdf).

Repeated searches are cached by exact query bounds and location; Hora
schedules are reused. Search runs in a backend worker so the UI APIs remain
available. The reusable Python service supports at most 31 days, a bounded
number of refinements, and the configured Indian locations (latitude within
±35°); the existing single-date FROM/TO controls naturally select up to one
day. Unsupported motion bounds or numerical failures return an error instead
of a partial successful timeline. No new runtime packages or databases added.

### Transition API, files and validation

`POST /api/d2/transitions` (also `/d2/transitions`) accepts the existing
`date_str`, `location_id`, `from_time`, `to_time` payload. It returns one
chronologically sorted event collection for all three frontend views.
Each event includes ID, UTC and IST timestamps, type, object, old/new D2
sign/house, longitude, Hora metadata, card ownership, numerical bracket,
affected placements, nearby event IDs and the two comparison charts.
The response also includes summary counts, endpoint rule and precision note.

New files: `hora_calculator/d2_transitions.py`, `d2-transitions.js`,
`tests/test_d2_transitions.py`, `tests/test_d2_transitions_frontend.cjs`.
Updated: `hora_calculator/d2.py`, `web_app.py`, `d2.js`, `index.html`,
`style.css`, `tests/browser_d2.py`, this README, and the corresponding
frontend copies in `static/`, `public/`, and `public/static/`.

```powershell
Set-Location 'E:\sub divisions'
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
node --test --test-isolation=none tests/test_d2_frontend.cjs tests/test_d2_transitions_frontend.cjs
python tests/browser_d2.py
python web_app.py
```

The browser suite needs the optional Playwright/Chromium setup documented
below. Executed Phase 5 checks: **86 Python tests, 10 JavaScript tests and
6 Chromium browser tests passed, with no skipped tests**. The Python run used
the existing development-only `pypdf` dependency from ignored
`tests/scratch/deps` via `PYTHONPATH`. JavaScript syntax checks and
`git diff --check` also passed.

Phase 5 validation covers numerical midpoint and wrap boundaries,
forward/retrograde motion, two recrossings within a sampling window (including
0.2 seconds apart), stationary touches, exact endpoints, deduplication,
midnight/UTC conversion, active Hora and card ownership, a real Moon event,
multiple events in one Hora, a real Mercury retrograde/direct recrossing,
independent Ascendant root refinement at all four locations, a dense full-day
Ascendant comparison, marker positions, event navigation, stale-query
cancellation, responsive comparisons and existing-feature regressions.

## D2 Chart & Simulation (Phase 4)

Start the existing application from PowerShell:

```powershell
Set-Location 'E:\sub divisions'
python -m pip install -r requirements.txt
python web_app.py
```

Open `http://127.0.0.1:8000/#d2`. Select date, location, FROM and TO, then
**Generate D2 Charts**. The existing controls, quick presets and four location
presets are reused. Andhra Pradesh retains its existing Visakhapatnam preset
(17.6868° N, 83.2185° E). A TO time on or before FROM means the next day.

**Hora-Wise D2 Charts** batches every main planetary Hora overlapping the
selected half-open interval. The original sunrise/sunset and Chaldean engine
supplies unrounded boundaries; each chart is independently calculated at its
actual Hora start, including the first Hora when it starts before FROM.
Cards show the full dates, interval and chart time. Click a card to expand it
and inspect all ten placements, including Lagna, longitudes and motion.
The timestamp tooltip and expanded view preserve the exact microsecond value.

**Live Time Simulation** starts at FROM and stays within the generated range.
The slider supports 1 minute, 10 seconds and 1 second. Direct date/time entry
is interpreted in Asia/Kolkata, independently of the browser's timezone.
Markers and Previous/Next Hora jump to exact Hora starts inside the range;
the first overlapping start before FROM is available in the batch cards.
Previous/Next minute change the selected instant by 60 seconds. Reset returns
to FROM. At 1×, playback advances one simulated minute after each real second;
5×, 10× and 30× multiply that advance. Each calculation finishes before the
next playback tick is scheduled. Playback pauses at TO, on navigation away,
when the page is hidden, or after an error. Editing the query requires
regeneration, so results cannot silently use a previous location or range.

### Calculation and rendering conventions

- `hora_calculator/d2.py` is the shared service for batch and instant charts.
  It reuses the existing ephemeris initialization, path, timezone and UT
  conversion. Planets use `FLG_SWIEPH | FLG_SIDEREAL | FLG_SPEED` without a
  topocentric flag. The local geographic horizon Ascendant uses sidereal
  `houses_ex` with Lahiri and the selected latitude/longitude. Ayanamsha is
  applied by Swiss Ephemeris, with no second subtraction.
- Nodes default to **mean Rahu**, with Ketu exactly 180° opposite and the same
  longitude speed. Retrograde status comes from negative longitude speed.
- The sole divisional method is **classical Parashari D2**: in odd D1 signs,
  degrees `[0,15)` map to Leo and `[15,30)` to Cancer; in even signs the order
  is reversed. Exactly 15° belongs to the second portion. Lagna uses the same
  transformation. Classical D2 placements consequently occupy Cancer or Leo.
- The responsive North Indian SVG retains twelve fixed house regions, with
  house 1 at the top and houses increasing anticlockwise. D2 whole-sign house
  number is `(D2 sign - D2 Lagna sign) mod 12 + 1`. Sign labels follow zodiacal
  order from D2 Lagna. Occupants are clustered inside their calculated regions;
  the original D1 houses are never used. SVG tooltips identify full names.
- Many simulated instants correctly retain identical D2 placements. Only
  actual changes of D2 sign or house receive the optional highlight.

The existing configuration has no bundled `.se1` files and supports the
Swiss library's Moshier fallback. D2 uses the same behavior and reports the
returned engine per planetary position in JSON. Dates unavailable in the
installed ephemeris return a clear error. A custom ephemeris path remains
configurable through the existing `SWISS_EPHE_PATH` or `EPHE_PATH` mechanism.

Swiss API reference used for the sidereal flags and horizon calculation:
[Swiss Ephemeris programming documentation](https://www.astro.com/ftp/swisseph/doc/swephprg.2.10.htm).

### API and request handling

`POST /api/d2/hora-charts` accepts the existing calculation request:

```json
{"date_str":"2026-10-21","location_id":"1","from_time":"08:00","to_time":"15:00"}
```

It returns the query bounds, coordinates, Hora schedule, independent charts
and initial FROM chart. `POST /api/d2/chart-at-time` accepts the same fields
plus an offset-aware ISO `timestamp`, and returns that exact chart and active
Hora. The instant endpoint validates inclusive FROM/TO bounds. Both routes
also work without `/api`. `/docs` describes their schemas.

Schedules are cached by range and exact location, so slider requests do not
repeat sunrise/sunset calculations. A bounded backend cache stores exact
chart instants; the browser also caches results and batch Hora starts.
Slider dragging debounces requests for 120 ms and aborts superseded work.
A monotonically increasing request version prevents delayed responses from
overwriting the latest selection, even before its debounced request starts.
The large chart's time always identifies its calculated result; a separate
requested-time message appears while awaiting another instant. No positions
or divisional placements are interpolated. No frontend dependencies added.

### Phase 4 files and verification

Created: `hora_calculator/d2.py`, `d2.js`, `tests/test_d2.py`,
`tests/test_d2_frontend.cjs`, `tests/browser_d2.py`.
Modified: `web_app.py`, `app.js`, `index.html`, `style.css`, and this README.
The four frontend assets are synchronized into `static/`, `public/` and
`public/static/` for the project's existing deployment arrangements.

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
node --test --test-isolation=none tests/test_d2_frontend.cjs
```

Optional browser integration suite (requires Playwright and Chromium):

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser_d2.py
```

Executed during Phase 4 implementation: **71 Python tests passed, 6 JavaScript
tests passed, 4 Chromium browser tests passed**. The Python run included the
existing PDF/Excel, Hora, Sub-Hora, Sub-Sub Hora and Nakshatra regressions,
with no skipped tests. The development-only `pypdf` dependency was installed
in ignored `tests/scratch/deps` for this run and added to `PYTHONPATH`.
The optional browser suite starts its own isolated local server, checks the
mobile layout and original tabs, exercises exact seconds, typed times,
midnight crossing, delayed requests, playback, reset and Hora jumps, and saves
screenshots under ignored `tests/scratch/` for inspection. Astronomy tests
compare geocentric sidereal results against tropical longitude minus the
true Lahiri ayanamsha, verify the Ascendant with an independent horizon
formula at all four locations, and check the J2000 solar reference, node
opposition, D2 boundaries, house assignment, cache reuse and batch/instant
identity. `git diff --check` and JavaScript syntax checks also passed.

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
