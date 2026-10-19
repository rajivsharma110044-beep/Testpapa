"""
Sukshma Hora calculation module.
Divides each main planetary Hora into exactly seven equal-duration subdivisions.
Assigns rulers starting from the main Hora ruler and advancing cyclically through the Chaldean sequence.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple

from .config import PLANET_CHALDEAN_ORDER


@dataclass
class SukshmaHora:
    subdivision_index: int  # 1 to 7
    ruler_vedic: str
    ruler_english: str
    ruler_color_hex: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float

    @property
    def display_name(self) -> str:
        return f"{self.subdivision_index}. {self.ruler_vedic}"

    def overlaps_interval(self, query_start: datetime, query_end: datetime) -> bool:
        """Checks whether this Sukshma Hora overlaps the given query interval [query_start, query_end]."""
        return self.start_time < query_end and self.end_time > query_start

    def get_overlapping_clock_minutes(
        self, query_start: datetime = None, query_end: datetime = None
    ) -> List[Tuple[datetime, str, int]]:
        """
        Returns all clock minutes (whole minute intervals [HH:MM:00, HH:MM+1:00)) that overlap
        this Sukshma Hora.
        If query_start and query_end are provided, filters only those minutes that also
        overlap the query interval.
        """
        # Determine the effective interval for minute generation
        eff_start = self.start_time
        eff_end = self.end_time

        if query_start is not None and query_end is not None:
            eff_start = max(eff_start, query_start)
            eff_end = min(eff_end, query_end)
            if eff_end <= eff_start:
                return []

        # Floor to start of clock minute
        curr_min = eff_start.replace(second=0, microsecond=0)
        minutes_list = []

        while True:
            next_min = curr_min + timedelta(minutes=1)
            # Clock minute interval is [curr_min, next_min)
            # Overlaps if max(curr_min, eff_start) < min(next_min, eff_end)
            if curr_min < eff_end and next_min > eff_start:
                label = curr_min.strftime("%H:%M")
                minute_num = curr_min.minute
                minutes_list.append((curr_min, label, minute_num))

            if curr_min >= eff_end:
                break
            curr_min = next_min

        return minutes_list


def get_chaldean_index(ruler_vedic_or_english: str) -> int:
    """Finds index in the Chaldean sequence for a planet by Vedic or English name."""
    clean = ruler_vedic_or_english.strip().lower()
    for idx, planet in enumerate(PLANET_CHALDEAN_ORDER):
        if (
            planet["vedic"].lower() == clean
            or planet["english"].lower() == clean
            or planet["id"].lower() == clean
        ):
            return idx
    raise ValueError(f"Unknown planetary ruler: '{ruler_vedic_or_english}'")


def calculate_sukshma_horas(
    hora_start: datetime, hora_end: datetime, main_ruler_vedic: str
) -> List[SukshmaHora]:
    """
    Subdivides an individual main Hora into exactly seven equal-duration Sukshma Horas.
    Starts with the main Hora ruler and advances cyclically through the Chaldean sequence.
    Guarantees no gaps and no elapsed timing double counts.
    """
    if hora_end <= hora_start:
        raise ValueError(f"Hora end time ({hora_end}) must be after start time ({hora_start}).")

    total_duration_sec = (hora_end - hora_start).total_seconds()
    sukshma_duration_sec = total_duration_sec / 7.0

    start_idx = get_chaldean_index(main_ruler_vedic)
    subdivisions: List[SukshmaHora] = []

    for i in range(7):
        sub_start = hora_start + timedelta(seconds=i * sukshma_duration_sec)
        # End of the 7th subdivision is anchored exactly to hora_end to eliminate any microsecond drift
        if i == 6:
            sub_end = hora_end
        else:
            sub_end = hora_start + timedelta(seconds=(i + 1) * sukshma_duration_sec)

        planet_info = PLANET_CHALDEAN_ORDER[(start_idx + i) % 7]
        subdivisions.append(
            SukshmaHora(
                subdivision_index=i + 1,
                ruler_vedic=planet_info["vedic"],
                ruler_english=planet_info["english"],
                ruler_color_hex=planet_info["color_hex"],
                start_time=sub_start,
                end_time=sub_end,
                duration_seconds=(sub_end - sub_start).total_seconds(),
            )
        )

    return subdivisions


def calculate_sub_sub_horas(
    sub_hora_start: datetime, sub_hora_end: datetime, sub_hora_planet: str
) -> List[SukshmaHora]:
    """Split an exact parent Sub-Hora using the existing seven-part engine.

    Datetimes retain the application's microsecond precision. No whole-second
    formatting occurs here; the final child is anchored to its parent's end.
    """
    return calculate_sukshma_horas(sub_hora_start, sub_hora_end, sub_hora_planet)
