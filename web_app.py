"""
FastAPI web application for the Vedic Hora & Sukshma Hora Calculator.
Serves the frontend and provides API endpoints for calculations, solar times,
Excel workbook downloads, and high-precision A4 portrait PDF downloads.
Fully compatible with both local development and Vercel serverless deployment.

Usage:
    python web_app.py
    Then open http://127.0.0.1:8000 in your browser.
"""

import os
import sys
import io
import tempfile
import swisseph as swe
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional

# Reconfigure stdout for UTF-8 on Windows terminals
if sys.platform == "win32":
    try:
        if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
            sys.stdout.reconfigure(encoding="utf-8")
        if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
            sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator

# Import existing calculation modules
from hora_calculator.swiss_ephemeris import init_swiss_ephemeris, get_solar_rise_set
from hora_calculator.location_manager import Location, get_location_by_preset_id
from hora_calculator.time_utils import (
    parse_date_and_time_range,
    format_time_hhmm,
    format_time_hhmmss,
    format_duration,
    IST_TZ,
    get_overlapping_clock_minutes,
)
from hora_calculator.hora_calculator import get_horas_for_interval, Hora
from hora_calculator.sukshma_hora import SukshmaHora
from hora_calculator.nakshatra import calculate_nakshatra_report
from hora_calculator.nakshatra_calendar import (
    NakshatraOccurrence,
    find_nakshatra_occurrences,
    get_nakshatra_info,
    export_nakshatra_calendar_to_excel,
    export_nakshatra_calendar_to_csv,
    NAKSHATRA_SPAN_DEG,
)
from hora_calculator.excel_exporter import export_to_excel
from hora_calculator.sub_sub_hora import sub_sub_hora_rows
from hora_calculator.d2 import (build_d2_chart, generate_hora_wise_d2_charts,
                                hora_schedule, active_hora)
from hora_calculator.d2_transitions import find_d2_transitions
from hora_calculator.moon_tracker import moon_position
from hora_calculator.d1_d9 import generate_d1_d9_charts
from hora_calculator.sub_sub_exporter import export_sub_sub_excel, export_sub_sub_pdf
from hora_calculator.config import LOCATION_PRESETS, WEEKDAY_RULERS, PLANET_CHALDEAN_ORDER, NAKSHATRAS

# Initialize Swiss Ephemeris once at startup
init_swiss_ephemeris()

app = FastAPI(
    title="Vedic Hora & Sukshma Hora Calculator",
    redirect_slashes=False,
    docs_url="/docs",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)





# ─── Helper: File Content Finder ─────────────────────────────────────────────

def _get_file_content(filename: str) -> str:
    """Finds and reads static file content from multiple candidate locations."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base_dir, filename),
        os.path.join(base_dir, "static", filename),
        os.path.join(base_dir, "public", filename),
        os.path.join(base_dir, "public", "static", filename),
        os.path.join(os.getcwd(), filename),
        os.path.join(os.getcwd(), "static", filename),
        os.path.join(os.getcwd(), "public", filename),
    ]
    for c in candidates:
        if os.path.exists(c) and os.path.isfile(c):
            try:
                with open(c, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                pass
    return ""


# Mount static directory if it exists locally
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ─── Pydantic Request Model ─────────────────────────────────────────────────

class CalculationRequest(BaseModel):
    date_str: str
    from_time: str
    to_time: str
    location_id: str

    @field_validator("date_str")
    @classmethod
    def validate_date(cls, v):
        v = v.strip()
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"Invalid date format: '{v}'. Use YYYY-MM-DD.")
        return v

    @field_validator("from_time", "to_time")
    @classmethod
    def validate_time(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Time cannot be empty.")
        return v

    @field_validator("location_id")
    @classmethod
    def validate_location(cls, v):
        v = v.strip()
        if v not in LOCATION_PRESETS:
            raise ValueError(f"Invalid location ID: '{v}'.")
        return v


class D2InstantRequest(CalculationRequest):
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must include an explicit timezone offset.")
        return value.astimezone(IST_TZ)


class MoonPositionRequest(BaseModel):
    timestamp: datetime

    @field_validator("timestamp", mode="before")
    @classmethod
    def explicit_datetime(cls, value):
        if not isinstance(value, (str, datetime)) or (isinstance(value, str) and "T" not in value):
            raise ValueError("Use an ISO date/time with an explicit timezone offset.")
        return value

    @field_validator("timestamp")
    @classmethod
    def aware_timestamp(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must include an explicit timezone offset.")
        return value


class D1D9Request(MoonPositionRequest):
    location_id: str

    @field_validator("location_id")
    @classmethod
    def configured_location(cls, value):
        value = value.strip()
        if value not in LOCATION_PRESETS:
            raise ValueError("Select a configured city.")
        return value


class NakshatraCalendarRequest(BaseModel):
    nakshatra_id: int
    from_date: str
    to_date: str
    location_id: str = "1"
    time_format: Optional[str] = "12h"

    @field_validator("nakshatra_id")
    @classmethod
    def validate_nakshatra(cls, v):
        if not (1 <= v <= 27):
            raise ValueError(f"Invalid Nakshatra ID: {v}. Must be an integer between 1 and 27.")
        return v

    @field_validator("from_date", "to_date")
    @classmethod
    def validate_date(cls, v):
        v = v.strip()
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"Invalid date format: '{v}'. Use YYYY-MM-DD.")
        return v

    @field_validator("location_id")
    @classmethod
    def validate_location(cls, v):
        v = v.strip()
        if v not in LOCATION_PRESETS:
            raise ValueError(f"Invalid location ID: '{v}'.")
        return v


# ─── Helper: Run Calculation ─────────────────────────────────────────────────

def _run_calculation(req: CalculationRequest):
    """Runs the full Hora calculation and returns structured data."""
    loc = get_location_by_preset_id(req.location_id)
    if not loc:
        raise HTTPException(status_code=400, detail=f"Invalid location ID: {req.location_id}")

    try:
        start_dt, end_dt = parse_date_and_time_range(req.date_str, req.from_time, req.to_time)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Calculate Horas
    horas = get_horas_for_interval(start_dt, end_dt, loc)

    # Calculate Nakshatra report
    nak_report = calculate_nakshatra_report(start_dt, end_dt)

    return loc, start_dt, end_dt, horas, nak_report


def _horas_to_json(horas: List[Hora], query_start: datetime, query_end: datetime) -> List[Dict]:
    """Converts Hora objects to JSON-serializable dicts for the frontend."""
    rows = []
    for hora in horas:
        for sub in hora.sukshma_horas:
            if sub.end_time <= query_start or sub.start_time >= query_end:
                continue

            eff_start = max(sub.start_time, query_start)
            eff_end = min(sub.end_time, query_end)
            minutes_data = get_overlapping_clock_minutes(eff_start, eff_end)

            rows.append({
                "subdivision_name": sub.display_name,
                "subdivision_index": sub.subdivision_index,
                "ruler_vedic": sub.ruler_vedic,
                "ruler_color_hex": sub.ruler_color_hex,
                "time_range": f"{format_time_hhmm(sub.start_time)}–{format_time_hhmm(sub.end_time)}",
                "is_main_ruler": sub.subdivision_index == 1,
                "hora_ruler_vedic": hora.ruler_vedic,
                "hora_ruler_color_hex": hora.ruler_color_hex,
                "minutes": [
                    {"label": f"{m_int:02d}", "full_label": m_label}
                    for _, m_label, m_int in minutes_data
                ],
            })
    return rows


# ─── Static Frontend Endpoints ───────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
@app.get("/index.html", response_class=HTMLResponse)
@app.get("/api", response_class=HTMLResponse)
@app.get("/api/", response_class=HTMLResponse)
@app.get("/api/index.py", response_class=HTMLResponse)
async def serve_index():
    """Serves the main single-page application."""
    content = _get_file_content("index.html")
    if content:
        return HTMLResponse(content=content)
    return HTMLResponse(content="<!DOCTYPE html><html><body><h1>Vedic Hora & Sukshma Hora Calculator</h1><p>Application is loading...</p></body></html>")


@app.get("/style.css")
@app.get("/static/style.css")
async def serve_css():
    """Serves the CSS stylesheet directly."""
    content = _get_file_content("style.css")
    return Response(content=content, media_type="text/css")


@app.get("/app.js")
@app.get("/static/app.js")
async def serve_js():
    """Serves the frontend JavaScript directly."""
    content = _get_file_content("app.js")
    return Response(content=content, media_type="application/javascript")


@app.get("/d2.js")
@app.get("/static/d2.js")
async def serve_d2_js():
    return Response(content=_get_file_content("d2.js"), media_type="application/javascript")


@app.get("/d2-transitions.js")
@app.get("/static/d2-transitions.js")
async def serve_d2_transitions_js():
    return Response(content=_get_file_content("d2-transitions.js"), media_type="application/javascript")


@app.get("/d1-d9.js")
@app.get("/static/d1-d9.js")
async def serve_d1_d9_js():
    return Response(content=_get_file_content("d1-d9.js"), media_type="application/javascript")


@app.post("/charts/d1-d9")
@app.post("/api/charts/d1-d9")
def d1_d9_charts(req: D1D9Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return generate_d1_d9_charts(req.timestamp, get_location_by_preset_id(req.location_id))
    except (swe.Error, ValueError, OverflowError) as exc:
        raise HTTPException(status_code=422, detail=f"Charts unavailable for this timestamp: {exc}") from exc


# ─── API Endpoints (Registered with and without /api prefix) ─────────────────

@app.get("/moon-tracker.js")
@app.get("/static/moon-tracker.js")
async def serve_moon_tracker_js():
    return Response(content=_get_file_content("moon-tracker.js"), media_type="application/javascript")


def _moon_response(timestamp, response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return moon_position(timestamp)
    except (swe.Error, ValueError, OverflowError) as exc:
        raise HTTPException(status_code=422, detail=f"Moon calculation unavailable for this timestamp: {exc}") from exc


@app.get("/moon/position")
@app.get("/api/moon/position")
def live_moon_position(response: Response):
    return _moon_response(datetime.now(IST_TZ).replace(microsecond=0), response)


@app.post("/moon/position")
@app.post("/api/moon/position")
def selected_moon_position(req: MoonPositionRequest, response: Response):
    return _moon_response(req.timestamp, response)


@app.get("/locations")
@app.get("/api/locations")
async def get_locations():
    """Returns available location presets."""
    locations = []
    for key, val in LOCATION_PRESETS.items():
        locations.append({
            "id": key,
            "name": val["name"],
            "latitude": val["latitude"],
            "longitude": val["longitude"],
        })
    return JSONResponse(content={"locations": locations})


@app.get("/solar-times")
@app.get("/api/solar-times")
async def get_solar_times(
    date_str: str = Query(..., alias="date"),
    location_id: str = Query("1"),
):
    """Calculates sunrise, sunset, and next sunrise for a given date and location."""
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

    loc = get_location_by_preset_id(location_id)
    if not loc:
        raise HTTPException(status_code=400, detail=f"Invalid location ID: {location_id}")

    sr_today, ss_today, sr_tomorrow = get_solar_rise_set(d, loc)
    day_ruler = WEEKDAY_RULERS.get(sr_today.weekday(), "Surya")

    return JSONResponse(content={
        "sunrise": format_time_hhmm(sr_today),
        "sunrise_full": format_time_hhmmss(sr_today),
        "sunset": format_time_hhmm(ss_today),
        "sunset_full": format_time_hhmmss(ss_today),
        "next_sunrise": format_time_hhmm(sr_tomorrow),
        "next_sunrise_full": format_time_hhmmss(sr_tomorrow),
        "day_ruler": day_ruler,
    })


@app.post("/calculate")
@app.post("/api/calculate")
async def calculate(req: CalculationRequest):
    """Runs calculation and returns the table data along with astronomical info as JSON."""
    try:
        loc, start_dt, end_dt, horas, nak_report = _run_calculation(req)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation error: {str(e)}")

    # Solar data
    sr_today, ss_today, sr_tomorrow = get_solar_rise_set(start_dt.date(), loc)
    day_length_sec = (ss_today - sr_today).total_seconds()
    night_length_sec = (sr_tomorrow - ss_today).total_seconds()
    day_hora_duration_mins = round(day_length_sec / 12 / 60, 1)
    night_hora_duration_mins = round(night_length_sec / 12 / 60, 1)
    day_ruler = WEEKDAY_RULERS.get(sr_today.weekday(), "Surya")

    # Moon Nakshatra info
    nak_info = {
        "nakshatra_name": nak_report.start_position.nakshatra_name,
        "pada": nak_report.start_position.pada,
        "ruler": nak_report.start_position.nakshatra_ruler,
        "longitude": nak_report.start_position.formatted_longitude,
    }

    rows = _horas_to_json(horas, start_dt, end_dt)

    return JSONResponse(content={
        "success": True,
        "location": {
            "name": loc.name,
            "latitude": loc.latitude,
            "longitude": loc.longitude,
            "elevation": loc.elevation,
        },
        "date": req.date_str,
        "from_time": req.from_time,
        "to_time": req.to_time,
        "sunrise": format_time_hhmmss(sr_today),
        "sunset": format_time_hhmmss(ss_today),
        "next_sunrise": format_time_hhmmss(sr_tomorrow),
        "day_ruler": day_ruler,
        "day_hora_duration_mins": day_hora_duration_mins,
        "night_hora_duration_mins": night_hora_duration_mins,
        "nakshatra": nak_info,
        "rows": rows,
    })


@app.post("/download/excel")
@app.post("/api/download/excel")
async def download_excel(req: CalculationRequest):
    """Generates and downloads the Excel workbook."""
    try:
        loc, start_dt, end_dt, horas, nak_report = _run_calculation(req)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Excel generation error: {str(e)}")

    # Generate Excel to a temp directory
    with tempfile.TemporaryDirectory() as tmp_dir:
        xlsx_path = export_to_excel(
            horas=horas,
            nakshatra_report=nak_report,
            loc=loc,
            query_start=start_dt,
            query_end=end_dt,
            output_dir=tmp_dir,
        )

        filename = f"Hora_Table_{req.date_str}.xlsx"
        with open(xlsx_path, "rb") as f:
            content = f.read()

    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/download/pdf")
@app.post("/api/download/pdf")
async def download_pdf(req: CalculationRequest):
    """Generates and downloads the PDF report using ReportLab strictly in portrait orientation."""
    try:
        loc, start_dt, end_dt, horas, nak_report = _run_calculation(req)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation error: {str(e)}")

    try:
        pdf_bytes = generate_pdf_report(horas, loc, start_dt, end_dt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF rendering error: {str(e)}")

    filename = f"Hora_Table_{req.date_str}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _run_sub_sub_calculation(req: CalculationRequest):
    # Reuse the original engine and its unrounded parent intervals.
    loc, start_dt, end_dt, horas, _ = _run_calculation(req)
    return sub_sub_hora_rows(horas, start_dt, end_dt)


@app.post("/sub-sub-hora")
@app.post("/api/sub-sub-hora")
async def calculate_sub_sub_hora(req: CalculationRequest):
    return {"success": True, "timezone": "Asia/Kolkata",
            "rows": _run_sub_sub_calculation(req)}


@app.post("/download/sub-sub-excel")
@app.post("/api/download/sub-sub-excel")
async def download_sub_sub_excel(req: CalculationRequest):
    content = export_sub_sub_excel(_run_sub_sub_calculation(req))
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Sub_Sub_Hora_{req.date_str}.xlsx"'},
    )


@app.post("/download/sub-sub-pdf")
@app.post("/api/download/sub-sub-pdf")
async def download_sub_sub_pdf(req: CalculationRequest):
    content = export_sub_sub_pdf(_run_sub_sub_calculation(req))
    return StreamingResponse(
        io.BytesIO(content), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Sub_Sub_Hora_{req.date_str}.pdf"'},
    )


# ─── D2 Chart and Simulation Endpoints ──────────────────────────────────────

@app.post("/d2/hora-charts")
@app.post("/api/d2/hora-charts")
async def d2_hora_charts(req: CalculationRequest):
    try:
        return generate_hora_wise_d2_charts(
            req.date_str, get_location_by_preset_id(req.location_id), req.from_time, req.to_time)
    except (ValueError, OverflowError, RuntimeError, swe.Error) as exc:
        raise HTTPException(status_code=400, detail=f"D2 calculation unavailable: {exc}")


@app.post("/d2/chart-at-time")
@app.post("/api/d2/chart-at-time")
async def d2_chart_at_time(req: D2InstantRequest):
    try:
        start, end = parse_date_and_time_range(req.date_str, req.from_time, req.to_time)
        if not start <= req.timestamp <= end:
            raise ValueError("Simulation timestamp must be within the selected FROM/TO range.")
        location = get_location_by_preset_id(req.location_id)
        return {"success": True, "chart": build_d2_chart(req.timestamp, location),
                "active_hora": active_hora(req.timestamp, hora_schedule(start, end, location))}
    except (ValueError, OverflowError, RuntimeError, swe.Error) as exc:
        raise HTTPException(status_code=400, detail=f"D2 calculation unavailable: {exc}")


@app.post("/d2/transitions")
@app.post("/api/d2/transitions")
def d2_transitions(req: CalculationRequest):
    # A worker thread keeps the async app responsive during the adaptive scan.
    try:
        start, end = parse_date_and_time_range(req.date_str, req.from_time, req.to_time)
        return find_d2_transitions(start, end, get_location_by_preset_id(req.location_id))
    except (ValueError, OverflowError, RuntimeError, swe.Error) as exc:
        raise HTTPException(status_code=400, detail=f"D2 transition search unavailable: {exc}")


# ─── Nakshatra Calendar Endpoints ───────────────────────────────────────────

@app.get("/nakshatras")
@app.get("/api/nakshatras")
async def get_nakshatras():
    """Returns all 27 Nakshatras with indices, names, rulers, and longitude spans."""
    return JSONResponse(content={"nakshatras": NAKSHATRAS})


@app.post("/nakshatra-calendar")
@app.post("/api/nakshatra-calendar")
async def calculate_nakshatra_calendar(req: NakshatraCalendarRequest):
    """
    Finds all occurrences of the selected Nakshatra overlapping [from_date, to_date].
    Returns exact start/end timestamps, durations, and multi-day status in IST.
    """
    loc = get_location_by_preset_id(req.location_id)
    if not loc:
        raise HTTPException(status_code=400, detail=f"Invalid location ID: {req.location_id}")

    d_from = datetime.strptime(req.from_date, "%Y-%m-%d").date()
    d_to = datetime.strptime(req.to_date, "%Y-%m-%d").date()

    if d_to < d_from:
        raise HTTPException(status_code=400, detail="To Date must be on or after From Date.")

    if (d_to.year - d_from.year) > 50:
        raise HTTPException(status_code=400, detail="Maximum supported query range is 50 years.")

    try:
        nak_info = get_nakshatra_info(req.nakshatra_id)
        occurrences = find_nakshatra_occurrences(req.nakshatra_id, d_from, d_to)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Nakshatra calculation error: {str(e)}")

    end_deg = (req.nakshatra_id * NAKSHATRA_SPAN_DEG) % 360.0
    start_deg = (req.nakshatra_id - 1) * NAKSHATRA_SPAN_DEG

    return JSONResponse(content={
        "success": True,
        "nakshatra": {
            "index": req.nakshatra_id,
            "name": nak_info["name"],
            "ruler": nak_info["ruler"],
            "span_start_deg": start_deg,
            "span_end_deg": end_deg,
        },
        "query": {
            "from_date": req.from_date,
            "to_date": req.to_date,
            "location_name": loc.name,
            "timezone": "Asia/Kolkata",
        },
        "total_count": len(occurrences),
        "occurrences": [occ.to_dict() for occ in occurrences],
    })


@app.post("/download/nakshatra-excel")
@app.post("/api/nakshatra-calendar/export/excel")
async def download_nakshatra_excel(req: NakshatraCalendarRequest):
    """Exports Nakshatra Calendar results to an Excel workbook (.xlsx)."""
    loc = get_location_by_preset_id(req.location_id)
    if not loc:
        raise HTTPException(status_code=400, detail=f"Invalid location ID: {req.location_id}")

    d_from = datetime.strptime(req.from_date, "%Y-%m-%d").date()
    d_to = datetime.strptime(req.to_date, "%Y-%m-%d").date()

    if d_to < d_from:
        raise HTTPException(status_code=400, detail="To Date must be on or after From Date.")

    try:
        nak_info = get_nakshatra_info(req.nakshatra_id)
        occurrences = find_nakshatra_occurrences(req.nakshatra_id, d_from, d_to)
        xlsx_bytes = export_nakshatra_calendar_to_excel(
            occurrences=occurrences,
            nakshatra_name=nak_info["name"],
            from_date_str=req.from_date,
            to_date_str=req.to_date,
            location_name=loc.name,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Excel generation error: {str(e)}")

    filename = f"Nakshatra_Calendar_{nak_info['name']}_{req.from_date}_to_{req.to_date}.xlsx"
    return StreamingResponse(
        io.BytesIO(xlsx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/download/nakshatra-csv")
@app.post("/api/nakshatra-calendar/export/csv")
async def download_nakshatra_csv(req: NakshatraCalendarRequest):
    """Exports Nakshatra Calendar results to a CSV file."""
    d_from = datetime.strptime(req.from_date, "%Y-%m-%d").date()
    d_to = datetime.strptime(req.to_date, "%Y-%m-%d").date()

    if d_to < d_from:
        raise HTTPException(status_code=400, detail="To Date must be on or after From Date.")

    try:
        nak_info = get_nakshatra_info(req.nakshatra_id)
        occurrences = find_nakshatra_occurrences(req.nakshatra_id, d_from, d_to)
        csv_content = export_nakshatra_calendar_to_csv(occurrences)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"CSV generation error: {str(e)}")

    filename = f"Nakshatra_Calendar_{nak_info['name']}_{req.from_date}_to_{req.to_date}.csv"
    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ─── PDF Generation with ReportLab ──────────────────────────────────────────

def generate_pdf_report(
    horas: List[Hora],
    loc: Location,
    query_start: datetime,
    query_end: datetime,
) -> bytes:
    """
    Generates a PDF report with the continuous Hora/Sukshma table using ReportLab.
    Strictly A4 Portrait orientation with executive title header and pastel tints.
    Returns the PDF content as bytes.
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.enums import TA_CENTER, TA_LEFT

    PAGE_WIDTH, PAGE_HEIGHT = A4  # 595.28 x 841.89 points (Portrait)
    LEFT_MARGIN = 15 * mm
    RIGHT_MARGIN = 15 * mm
    TOP_MARGIN = 14 * mm
    BOTTOM_MARGIN = 14 * mm
    USABLE_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN

    # Soft pastel fills for main ruler rows
    PLANET_PDF_FILLS = {
        "Chandra": HexColor("#EBF8FF"),
        "Shani": HexColor("#EDF2F7"),
        "Guru": HexColor("#FEFCBF"),
        "Mangal": HexColor("#FFF5F5"),
        "Surya": HexColor("#FFFAF0"),
        "Shukra": HexColor("#E6FFFA"),
        "Budh": HexColor("#F0FFF4"),
    }

    # Solar data for metadata banner
    sr_today, ss_today, sr_tomorrow = get_solar_rise_set(query_start.date(), loc)
    day_ruler = WEEKDAY_RULERS.get(sr_today.weekday(), "Surya")

    # Build row data
    all_rows = []
    for hora in horas:
        for sub in hora.sukshma_horas:
            if sub.end_time <= query_start or sub.start_time >= query_end:
                continue
            eff_start = max(sub.start_time, query_start)
            eff_end = min(sub.end_time, query_end)
            minutes_data = get_overlapping_clock_minutes(eff_start, eff_end)

            all_rows.append({
                "name": sub.display_name,
                "time": f"{format_time_hhmm(sub.start_time)}–{format_time_hhmm(sub.end_time)}",
                "minutes": [f"{m_int:02d}" for _, _, m_int in minutes_data],
                "is_main": sub.subdivision_index == 1,
                "ruler": sub.ruler_vedic,
            })

    if not all_rows:
        raise ValueError("No subdivision rows to render.")

    # Determine maximum minute columns needed
    max_mins = max(len(r["minutes"]) for r in all_rows)
    max_mins = max(max_mins, 1)

    # Column widths: Subdivision (col A), Time (col B), then minute boxes
    col_a_width = 28 * mm
    col_b_width = 28 * mm
    remaining = USABLE_WIDTH - col_a_width - col_b_width
    min_col_width = remaining / max_mins if max_mins > 0 else 10 * mm
    min_col_width = min(min_col_width, 11 * mm)

    col_widths = [col_a_width, col_b_width] + [min_col_width] * max_mins
    actual_table_width = col_a_width + col_b_width + min_col_width * max_mins

    # Header block styles
    styles = getSampleStyleSheet()
    title_p = Paragraph(
        "<b>VEDIC HORA &amp; SUKSHMA HORA SCHEDULE</b><br/>"
        "<font size='7' color='#718096'>Swiss Ephemeris &middot; Lahiri Sidereal &middot; Chaldean Planetary Sequence</font>",
        ParagraphStyle('DocTitle', parent=styles['Normal'], fontSize=11, leading=14, alignment=TA_CENTER, textColor=HexColor("#1A202C"))
    )
    meta_p = Paragraph(
        f"<b>Date:</b> {query_start.strftime('%Y-%m-%d')} &nbsp;|&nbsp; "
        f"<b>Location:</b> {loc.name} &nbsp;|&nbsp; "
        f"<b>Interval:</b> {format_time_hhmm(query_start)}–{format_time_hhmm(query_end)}<br/>"
        f"<b>Sunrise:</b> {format_time_hhmmss(sr_today)} &nbsp;|&nbsp; "
        f"<b>Sunset:</b> {format_time_hhmmss(ss_today)} &nbsp;|&nbsp; "
        f"<b>Day Ruler (Vara):</b> {day_ruler}",
        ParagraphStyle('DocMeta', parent=styles['Normal'], fontSize=7.5, leading=10.5, alignment=TA_CENTER, textColor=HexColor("#2D3748"))
    )

    header_table = Table([[title_p], [meta_p]], colWidths=[actual_table_width])
    header_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ('TOPPADDING', (0, 0), (-1, -1), 1),
    ]))

    # Build data table
    header = ["Subdivision", "Time"] + [""] * max_mins
    table_data = [header]
    row_meta = [{"is_main": False, "ruler": ""}]

    for r in all_rows:
        row = [r["name"], r["time"]]
        mins = r["minutes"]
        row.extend(mins + [""] * (max_mins - len(mins)))
        table_data.append(row)
        row_meta.append({"is_main": r["is_main"], "ruler": r["ruler"]})

    # Table styles
    style_commands = [
        # Table Header
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1A202C")),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 3),
        ("TOPPADDING", (0, 0), (-1, 0), 3),

        # All data cells
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 7.5),
        ("VALIGN", (0, 1), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 1), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 12),  # Handwriting room

        # Subdivision column bold
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 1), (0, -1), 7.5),
        ("ALIGN", (0, 1), (0, -1), "LEFT"),
        ("LEFTPADDING", (0, 1), (0, -1), 4),

        # Time column centered
        ("ALIGN", (1, 1), (1, -1), "CENTER"),
        ("FONTSIZE", (1, 1), (1, -1), 7),

        # Minute cells centered
        ("ALIGN", (2, 1), (-1, -1), "CENTER"),
        ("FONTSIZE", (2, 1), (-1, -1), 7.5),
        ("FONTNAME", (2, 1), (-1, -1), "Helvetica-Bold"),

        # Grid lines
        ("GRID", (0, 0), (-1, -1), 0.4, HexColor("#A0AEC0")),

        # White background default
        ("BACKGROUND", (0, 1), (-1, -1), white),
    ]

    # Apply main ruler tint to Column A only
    for row_idx in range(1, len(table_data)):
        meta = row_meta[row_idx]
        if meta["is_main"]:
            fill = PLANET_PDF_FILLS.get(meta["ruler"], HexColor("#FEFCBF"))
            style_commands.append(("BACKGROUND", (0, row_idx), (0, row_idx), fill))

    ROW_HEIGHT = 22  # points (plenty of room for writing)
    row_heights = [16] + [ROW_HEIGHT] * (len(table_data) - 1)

    table = Table(table_data, colWidths=col_widths, rowHeights=row_heights, repeatRows=1)
    table.setStyle(TableStyle(style_commands))

    # Build the document
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title=f"Hora Table {query_start.strftime('%Y-%m-%d')}",
    )

    elements = [header_table, Spacer(1, 3 * mm), table]
    doc.build(elements)

    return buf.getvalue()


# ─── Main Entry Point ────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("  VEDIC HORA & SUKSHMA HORA CALCULATOR – WEB APPLICATION")
    print("=" * 60)
    print()
    print("  Open your browser to: http://127.0.0.1:8000")
    print()
    print("  Press Ctrl+C to stop the server.")
    print("=" * 60)
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
