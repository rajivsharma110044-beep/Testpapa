"""
Vedic Hora calculation module.
Calculates traditional planetary Horas from local sunrise and sunset using Swiss Ephemeris.
Daytime: 12 equal Horas (sunrise to sunset).
Nighttime: 12 equal Horas (sunset to next sunrise).
Planetary rulers follow the Chaldean order starting with the weekday ruler at local sunrise.
"""

from dataclasses import dataclass
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional

from .config import WEEKDAY_RULERS, PLANET_CHALDEAN_ORDER
from .location_manager import Location
from .swiss_ephemeris import get_solar_rise_set
from .sukshma_hora import SukshmaHora, calculate_sukshma_horas, get_chaldean_index


@dataclass
class Hora:
    index: int  # 1 to 24 within the Vedic Day
    is_daytime: bool  # True for Dina Hora (1-12), False for Ratri Hora (13-24)
    vedic_date: date
    weekday_name: str
    ruler_vedic: str
    ruler_english: str
    ruler_color_hex: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float
    sukshma_horas: List[SukshmaHora]

    @property
    def title(self) -> str:
        period_type = "Daytime" if self.is_daytime else "Nighttime"
        return f"{self.ruler_vedic.upper()} HORA ({period_type} Hora #{self.index if self.is_daytime else self.index - 12})"

    def overlaps_interval(self, query_start: datetime, query_end: datetime) -> bool:
        """Checks if this Hora overlaps the requested time interval [query_start, query_end]."""
        return self.start_time < query_end and self.end_time > query_start

    def get_overlapping_sukshma_horas(
        self, query_start: datetime, query_end: datetime
    ) -> List[SukshmaHora]:
        """Returns only the Sukshma Horas that overlap the requested query interval."""
        return [sub for sub in self.sukshma_horas if sub.overlaps_interval(query_start, query_end)]


def get_vedic_day_horas(vedic_date: date, loc: Location) -> List[Hora]:
    """
    Calculates all 24 planetary Horas for a Vedic Day starting at local sunrise of `vedic_date`.
    1 to 12: Daytime Horas (sunrise to sunset).
    13 to 24: Nighttime Horas (sunset to next sunrise).
    First Hora ruler is determined by the weekday of the sunrise.
    Subsequent rulers advance sequentially through the Chaldean order.
    """
    sr_today, ss_today, sr_tomorrow = get_solar_rise_set(vedic_date, loc)

    # Weekday ruler based on the local sunrise
    weekday_num = sr_today.weekday()  # 0=Monday ... 6=Sunday
    weekday_ruler_vedic = WEEKDAY_RULERS[weekday_num]
    weekday_names = [
        "Monday (Somavara)",
        "Tuesday (Mangalavara)",
        "Wednesday (Budhavara)",
        "Thursday (Guruvara)",
        "Friday (Shukravara)",
        "Saturday (Shanivara)",
        "Sunday (Ravivara)",
    ]
    weekday_str = weekday_names[weekday_num]

    # Daytime calculations
    day_duration_sec = (ss_today - sr_today).total_seconds()
    day_hora_duration_sec = day_duration_sec / 12.0

    # Nighttime calculations
    night_duration_sec = (sr_tomorrow - ss_today).total_seconds()
    night_hora_duration_sec = night_duration_sec / 12.0

    chaldean_start_idx = get_chaldean_index(weekday_ruler_vedic)
    horas: List[Hora] = []

    # 1. 12 Daytime Horas (Dina Hora)
    for i in range(12):
        h_start = sr_today + timedelta(seconds=i * day_hora_duration_sec)
        h_end = ss_today if i == 11 else sr_today + timedelta(seconds=(i + 1) * day_hora_duration_sec)

        planet_info = PLANET_CHALDEAN_ORDER[(chaldean_start_idx + i) % 7]
        ruler_vedic = planet_info["vedic"]
        ruler_eng = planet_info["english"]
        color_hex = planet_info["color_hex"]

        sukshmas = calculate_sukshma_horas(h_start, h_end, ruler_vedic)

        horas.append(
            Hora(
                index=i + 1,
                is_daytime=True,
                vedic_date=vedic_date,
                weekday_name=weekday_str,
                ruler_vedic=ruler_vedic,
                ruler_english=ruler_eng,
                ruler_color_hex=color_hex,
                start_time=h_start,
                end_time=h_end,
                duration_seconds=(h_end - h_start).total_seconds(),
                sukshma_horas=sukshmas,
            )
        )

    # 2. 12 Nighttime Horas (Ratri Hora)
    for j in range(12):
        h_start = ss_today + timedelta(seconds=j * night_hora_duration_sec)
        h_end = sr_tomorrow if j == 11 else ss_today + timedelta(seconds=(j + 1) * night_hora_duration_sec)

        planet_info = PLANET_CHALDEAN_ORDER[(chaldean_start_idx + 12 + j) % 7]
        ruler_vedic = planet_info["vedic"]
        ruler_eng = planet_info["english"]
        color_hex = planet_info["color_hex"]

        sukshmas = calculate_sukshma_horas(h_start, h_end, ruler_vedic)

        horas.append(
            Hora(
                index=13 + j,
                is_daytime=False,
                vedic_date=vedic_date,
                weekday_name=weekday_str,
                ruler_vedic=ruler_vedic,
                ruler_english=ruler_eng,
                ruler_color_hex=color_hex,
                start_time=h_start,
                end_time=h_end,
                duration_seconds=(h_end - h_start).total_seconds(),
                sukshma_horas=sukshmas,
            )
        )

    return horas


def get_horas_for_interval(
    query_start: datetime, query_end: datetime, loc: Location
) -> List[Hora]:
    """
    Calculates and returns all planetary Horas overlapping [query_start, query_end].
    Handles intervals crossing midnight, sunset, or sunrise by inspecting all intersecting
    Vedic days.
    """
    if query_end <= query_start:
        raise ValueError("Query end time must be after query start time.")

    # Determine earliest and latest calendar dates to inspect
    # An interval may start before sunrise of query_start.date(), which belongs to previous date
    start_date = query_start.date() - timedelta(days=1)
    end_date = query_end.date() + timedelta(days=1)

    all_candidate_horas: List[Hora] = []
    curr_date = start_date
    while curr_date <= end_date:
        day_horas = get_vedic_day_horas(curr_date, loc)
        all_candidate_horas.extend(day_horas)
        curr_date += timedelta(days=1)

    # Filter Horas that overlap [query_start, query_end]
    overlapping = [h for h in all_candidate_horas if h.overlaps_interval(query_start, query_end)]
    return overlapping
