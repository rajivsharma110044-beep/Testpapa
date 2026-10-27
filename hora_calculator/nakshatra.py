"""
Nakshatra and Pada calculation module.
Calculates the Moon's sidereal Nakshatra (27 Nakshatras, 13°20' each) and Pada (4 Padas per Nakshatra, 3°20' each)
using Swiss Ephemeris under the Lahiri / Chitrapaksha ayanamsha.
Accurately detects Nakshatra and Pada transitions using bisection.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Tuple, Dict, Any, Optional

from .config import NAKSHATRAS
from .swiss_ephemeris import get_moon_sidereal_longitude, get_ephemeris_engine_name
from .time_utils import format_time_hhmmss, format_time_hhmm

NAKSHATRA_SPAN_DEG = 360.0 / 27.0  # 13° 20' = 13.333333333333334°
PADA_SPAN_DEG = NAKSHATRA_SPAN_DEG / 4.0  # 3° 20' = 3.3333333333333335°


@dataclass
class NakshatraPosition:
    datetime_val: datetime
    longitude_deg: float
    nakshatra_index: int  # 1 to 27
    nakshatra_name: str
    nakshatra_ruler: str
    pada: int  # 1 to 4
    degrees_in_nakshatra: float
    degrees_in_pada: float

    @property
    def formatted_longitude(self) -> str:
        deg = int(self.longitude_deg)
        m_float = (self.longitude_deg - deg) * 60.0
        mn = int(m_float)
        sec = round((m_float - mn) * 60.0)
        if sec >= 60:
            sec -= 60
            mn += 1
        if mn >= 60:
            mn -= 60
            deg += 1
        return f"{deg}° {mn:02d}' {sec:02d}\""

    @property
    def display_title(self) -> str:
        return f"{self.nakshatra_name} (Pada {self.pada})"


@dataclass
class NakshatraTransition:
    transition_time: datetime
    from_nakshatra: str
    from_pada: int
    to_nakshatra: str
    to_pada: int
    boundary_longitude_deg: float
    is_nakshatra_change: bool

    @property
    def description(self) -> str:
        if self.is_nakshatra_change:
            return (
                f"Nakshatra & Pada Change: {self.from_nakshatra} (Pada {self.from_pada}) "
                f"-> {self.to_nakshatra} (Pada {self.to_pada}) at {format_time_hhmmss(self.transition_time)}"
            )
        return (
            f"Pada Change: {self.from_nakshatra} Pada {self.from_pada} "
            f"-> Pada {self.to_pada} at {format_time_hhmmss(self.transition_time)}"
        )


@dataclass
class NakshatraSpan:
    nakshatra_name: str
    pada: int
    start_time: datetime
    end_time: datetime
    duration_seconds: float

    @property
    def display_name(self) -> str:
        return f"{self.nakshatra_name} (Pada {self.pada})"


@dataclass
class NakshatraReport:
    start_time: datetime
    end_time: datetime
    start_position: NakshatraPosition
    end_position: NakshatraPosition
    transitions: List[NakshatraTransition]
    spans: List[NakshatraSpan]
    ephemeris_engine: str


def get_nakshatra_at(dt: datetime) -> NakshatraPosition:
    """
    Calculates the Moon's sidereal Nakshatra, Pada, and precise position for a given datetime.
    """
    lon, speed, _ = get_moon_sidereal_longitude(dt)
    return nakshatra_from_longitude(lon, dt)


def nakshatra_from_longitude(lon: float, dt: datetime) -> NakshatraPosition:
    """Classify an already calculated sidereal Moon without another ephemeris call."""
    lon_mod = lon % 360.0

    nak_idx = int(lon_mod / NAKSHATRA_SPAN_DEG)  # 0 to 26
    nak_info = NAKSHATRAS[nak_idx]

    lon_in_nak = lon_mod - (nak_idx * NAKSHATRA_SPAN_DEG)
    pada = int(lon_in_nak / PADA_SPAN_DEG) + 1
    if pada > 4:
        pada = 4

    lon_in_pada = lon_in_nak - ((pada - 1) * PADA_SPAN_DEG)

    return NakshatraPosition(
        datetime_val=dt,
        longitude_deg=lon_mod,
        nakshatra_index=nak_info["index"],
        nakshatra_name=nak_info["name"],
        nakshatra_ruler=nak_info["ruler"],
        pada=pada,
        degrees_in_nakshatra=lon_in_nak,
        degrees_in_pada=lon_in_pada,
    )


def _cumulative_pada_index(lon_deg: float) -> int:
    """Returns the cumulative pada index (0 to 107) for a given longitude in [0, 360)."""
    return int((lon_deg % 360.0) / PADA_SPAN_DEG)


def _bisect_transition_time(t_start: datetime, t_end: datetime, max_iterations: int = 40) -> datetime:
    """
    Uses bisection to pinpoint the exact moment of a pada transition between t_start and t_end
    to sub-second precision.
    """
    initial_pos = get_nakshatra_at(t_start)
    target_cum_idx = _cumulative_pada_index(initial_pos.longitude_deg)

    low = t_start
    high = t_end

    for _ in range(max_iterations):
        mid = low + (high - low) / 2
        mid_pos = get_nakshatra_at(mid)
        mid_cum_idx = _cumulative_pada_index(mid_pos.longitude_deg)

        # Handling 360 wrap edge case
        if target_cum_idx == 107 and mid_cum_idx == 0:
            high = mid
        elif mid_cum_idx == target_cum_idx:
            low = mid
        else:
            high = mid

        if (high - low).total_seconds() < 0.2:
            break

    return high


def calculate_nakshatra_report(query_start: datetime, query_end: datetime) -> NakshatraReport:
    """
    Calculates the full Nakshatra report for the interval [query_start, query_end].
    Detects any Nakshatra and Pada changes using bisection, and constructs chronological spans.
    """
    if query_end <= query_start:
        raise ValueError("query_end must be after query_start.")

    start_pos = get_nakshatra_at(query_start)
    end_pos = get_nakshatra_at(query_end)

    # Step through interval in 10-minute increments to detect all transitions
    step_delta = timedelta(minutes=10)
    current_time = query_start
    last_pos = start_pos
    transitions: List[NakshatraTransition] = []

    while current_time < query_end:
        next_time = min(current_time + step_delta, query_end)
        next_pos = get_nakshatra_at(next_time)

        if (
            last_pos.nakshatra_index != next_pos.nakshatra_index
            or last_pos.pada != next_pos.pada
        ):
            # Transition detected in [current_time, next_time]
            trans_dt = _bisect_transition_time(current_time, next_time)
            trans_after = get_nakshatra_at(trans_dt + timedelta(microseconds=1000))

            is_nak_change = last_pos.nakshatra_index != trans_after.nakshatra_index

            transitions.append(
                NakshatraTransition(
                    transition_time=trans_dt,
                    from_nakshatra=last_pos.nakshatra_name,
                    from_pada=last_pos.pada,
                    to_nakshatra=trans_after.nakshatra_name,
                    to_pada=trans_after.pada,
                    boundary_longitude_deg=trans_after.longitude_deg,
                    is_nakshatra_change=is_nak_change,
                )
            )
            last_pos = trans_after

        current_time = next_time

    # Build chronological spans
    spans: List[NakshatraSpan] = []
    span_start = query_start
    current_nak = start_pos.nakshatra_name
    current_pada = start_pos.pada

    for tr in transitions:
        spans.append(
            NakshatraSpan(
                nakshatra_name=current_nak,
                pada=current_pada,
                start_time=span_start,
                end_time=tr.transition_time,
                duration_seconds=(tr.transition_time - span_start).total_seconds(),
            )
        )
        span_start = tr.transition_time
        current_nak = tr.to_nakshatra
        current_pada = tr.to_pada

    # Final span up to query_end
    spans.append(
        NakshatraSpan(
            nakshatra_name=current_nak,
            pada=current_pada,
            start_time=span_start,
            end_time=query_end,
            duration_seconds=(query_end - span_start).total_seconds(),
        )
    )

    return NakshatraReport(
        start_time=query_start,
        end_time=query_end,
        start_position=start_pos,
        end_position=end_pos,
        transitions=transitions,
        spans=spans,
        ephemeris_engine=get_ephemeris_engine_name(),
    )
