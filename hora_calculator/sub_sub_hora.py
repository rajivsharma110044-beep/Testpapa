"""Sub-Sub Hora rows shared by the web preview and both report formats."""

from datetime import datetime, timedelta
from typing import List

from .hora_calculator import Hora
from .sukshma_hora import calculate_sub_sub_horas


TABLE_COLUMNS = ("Main Hora", "Sub-Hora", "Sub-Sub Hora", "Start Time", "End Time")
TABLE_KEYS = ("main_hora", "sub_hora", "sub_sub_hora", "start_time", "end_time")


def round_to_second(value: datetime) -> datetime:
    """Round half up, including carries across minutes, dates and midnight."""
    return (value + timedelta(microseconds=500_000)).replace(microsecond=0)


def sub_sub_hora_rows(
    horas: List[Hora], query_start: datetime, query_end: datetime
) -> List[dict]:
    """Return overlapping intervals, preserving their actual astronomical bounds.

    Filtering uses half-open intervals at full precision. The first/last row
    can extend outside the query; changing those bounds would misrepresent the
    planetary interval. ISO timestamps include dates and fractional seconds.
    """
    rows = []
    for hora in horas:
        for parent in hora.get_overlapping_sukshma_horas(query_start, query_end):
            children = calculate_sub_sub_horas(
                parent.start_time, parent.end_time, parent.ruler_vedic
            )
            for child in children:
                if not child.overlaps_interval(query_start, query_end):
                    continue
                start = round_to_second(child.start_time)
                end = round_to_second(child.end_time)
                rows.append({
                    "main_hora": hora.ruler_vedic,
                    "sub_hora": parent.ruler_vedic,
                    "sub_sub_hora": child.ruler_vedic,
                    "start_time": start.strftime("%H:%M:%S"),
                    "end_time": end.strftime("%H:%M:%S"),
                    "start_date": start.strftime("%Y-%m-%d"),
                    "end_date": end.strftime("%Y-%m-%d"),
                    "start_iso": child.start_time.isoformat(),
                    "end_iso": child.end_time.isoformat(),
                    "main_start_iso": hora.start_time.isoformat(),
                    "main_end_iso": hora.end_time.isoformat(),
                    "sub_start_iso": parent.start_time.isoformat(),
                    "sub_end_iso": parent.end_time.isoformat(),
                    "sub_index": parent.subdivision_index,
                    "sub_sub_index": child.subdivision_index,
                })
    return rows


def table_values(rows: List[dict]) -> List[list]:
    """Single five-column representation consumed by both exporters."""
    return [[row[key] for key in TABLE_KEYS] for row in rows]
