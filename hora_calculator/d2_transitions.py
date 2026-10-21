"""Exact-state D2 boundary search, shared by the timeline, cards and simulator.

Only 15 + 30*k degree midpoints can change classical Parashari D2. D1 sign
boundaries (including longitude wrap) are therefore never candidate events.
Numerical time brackets are <= 0.002s; this is not an absolute astronomical
accuracy claim. Search envelopes use conservative motion/curvature bounds for
the configured Indian locations and classical geocentric grahas.
"""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import math

from .d2 import (SIGNS, PLANETS, active_hora, build_d2_chart, calculate_parashari_d2,
                 calculate_sidereal_position, hora_schedule)
from .location_manager import Location
from .swiss_ephemeris import init_swiss_ephemeris
from .time_utils import IST_TZ

TIME_TOLERANCE = .002
MAX_DAYS = 31


class TransitionSearchError(ValueError):
    pass


def angular_distance(longitude, boundary):
    return (longitude - boundary + 180) % 360 - 180


def refine_d2_boundary_crossing(position_function, boundary, bracket_start,
                                bracket_end, tolerance=TIME_TOLERANCE):
    """Bisection of a locally unwrapped longitude; return root and its bracket.

    position_function returns (longitude_deg, speed_deg_per_second). The
    bracketer ensures motion is local; a 360-degree wrap is not a sign change.
    """
    left, right = bracket_start, bracket_end
    fl = angular_distance(position_function(left)[0], boundary)
    fr = angular_distance(position_function(right)[0], boundary)
    if fl == 0:
        return left, left, left
    if fr == 0:
        return right, right, right
    if fl * fr > 0 or abs(fl - fr) > 180:
        raise TransitionSearchError("Boundary root is not bracketed.")
    while (right-left).total_seconds() > tolerance:
        mid = left + (right-left)/2
        fm = angular_distance(position_function(mid)[0], boundary)
        if fm == 0:
            return mid, mid, mid
        if fl * fm <= 0:
            right, fr = mid, fm
        else:
            left, fl = mid, fm
    return left + (right-left)/2, left, right


def _station(position, left, right):
    vl = position(left)[1]
    for _ in range(50):
        if (right-left).total_seconds() <= .00005:
            break
        mid = left + (right-left)/2
        vm = position(mid)[1]
        if vm == 0:
            return mid
        if vl * vm <= 0:
            right = mid
        else:
            left, vl = mid, vm
    return left + (right-left)/2


def search_boundary_crossings(position_function, start, end, *, max_step=300,
                              acceleration=20 / 86400**2, max_speed=30 / 86400):
    """Adaptive bracketing with a curvature envelope, including recrossings.

    At each window, bound displacement and speed using |d(speed)/dt| <= A.
    Windows too far from every midpoint are discarded. Monotonicity must be
    certified by endpoint speeds and A; ambiguous windows are subdivided,
    even if their endpoint D2 signs agree. Stations are isolated before roots
    are refined. Fail instead of returning partial results if motion exceeds
    the configured bounds or numerical ambiguity cannot be resolved.
    """
    @lru_cache(maxsize=20000)
    def position(instant):
        value = position_function(instant)
        if not all(math.isfinite(v) for v in value) or abs(value[1]) > max_speed:
            raise TransitionSearchError("Motion exceeds transition search bounds.")
        return value

    candidates = []
    evaluations = 0

    def scan(left, right):
        nonlocal evaluations
        evaluations += 1
        if evaluations > 200000:
            raise TransitionSearchError("Transition search limit reached; use a shorter range.")
        lon0, speed0 = position(left)
        lon1, speed1 = position(right)
        duration = (right-left).total_seconds()
        delta = angular_distance(lon1, lon0)
        if abs(speed1-speed0) > acceleration*duration + 1e-10:
            raise TransitionSearchError("Unexpected acceleration; search cannot certify this interval.")
        reach = abs(speed0)*duration + acceleration*duration**2/2 + 1e-11
        nearest = abs(lon0 % 30 - 15)
        if nearest > reach:
            return
        monotonic = (min(speed0,speed1) > acceleration*duration/2 or
                     max(speed0,speed1) < -acceleration*duration/2)
        if monotonic:
            low, high = sorted((lon0,lon0+delta))
            for index in range(math.ceil((low-15)/30), math.floor((high-15)/30)+1):
                boundary = (15+30*index) % 360
                root, lo, hi = refine_d2_boundary_crossing(position,boundary,left,right)
                candidates.append((root,lo,hi,boundary))
            return
        if duration <= TIME_TOLERANCE:
            boundary = (15+30*round((lon0-15)/30)) % 360
            a, b = angular_distance(lon0,boundary), angular_distance(lon1,boundary)
            # At an exactly tangent extremum, floating-point longitudes can
            # round to the boundary on several adjacent samples. Isolate the
            # speed zero independently and confirm that both sides retain the
            # same placement. A nonzero extremum is still searched for two roots.
            if a*b >= 0 and min(abs(a),abs(b)) < 1e-10:
                around_left, around_right = left-timedelta(seconds=1), right+timedelta(seconds=1)
                if position(around_left)[1]*position(around_right)[1] < 0:
                    extremum = _station(position,around_left,around_right)
                    if (angular_distance(position(extremum)[0],boundary) == 0 and
                        calculate_parashari_d2(position(around_left)[0]) ==
                        calculate_parashari_d2(position(around_right)[0])):
                        return
            if a*b < 0:
                candidates.append((*refine_d2_boundary_crossing(position,boundary,left,right),boundary))
            elif speed0*speed1 <= 0:
                stationary = _station(position,left,right)
                peak = angular_distance(position(stationary)[0],boundary)
                if a*peak < 0:
                    candidates.append((*refine_d2_boundary_crossing(position,boundary,left,stationary),boundary))
                if peak*b < 0:
                    candidates.append((*refine_d2_boundary_crossing(position,boundary,stationary,right),boundary))
                # Exactly touching a midpoint is not a lasting placement change.
                if abs(peak) > 1e-10 and a*peak >= 0 and peak*b >= 0:
                    return
            elif min(abs(a),abs(b)) > 1e-10:
                raise TransitionSearchError("Unresolved boundary near a stationary point; narrow the range.")
            elif a == 0 or b == 0:
                root = left if a == 0 else right
                candidates.append((root,root,root,boundary))
            else:
                raise TransitionSearchError("Boundary is below numerical resolution.")
            return
        middle = left + (right-left)/2
        scan(left,middle)
        scan(middle,right)

    # A small guard window brackets genuine events exactly at either endpoint.
    cursor = start - timedelta(seconds=.1)
    finish = end + timedelta(seconds=.1)
    while cursor < finish:
        next_time = min(finish,cursor+timedelta(seconds=max_step))
        scan(cursor,next_time)
        cursor = next_time
    candidates.sort()
    unique = []
    for root, lo, hi, boundary in candidates:
        if unique and root == unique[-1][0]:
            continue
        # Same boundary found at a shared sampling endpoint: intersect brackets.
        if unique and boundary == unique[-1][3] and lo <= unique[-1][2] and hi >= unique[-1][1]:
            continue
        unique.append((root,lo,hi,boundary))
    events = []
    for index, (root,lo,hi,boundary) in enumerate(unique):
        # Endpoint snapping only if the ephemeris itself confirms the boundary.
        at_endpoint = False
        for endpoint in (start,end):
            if lo <= endpoint <= hi and abs(angular_distance(position(endpoint)[0],boundary)) < 1e-11:
                root = endpoint
                at_endpoint = True
        if root < start or root > end:
            continue
        gaps = [abs((root-other[0]).total_seconds()) for other in unique[max(0,index-1):index+2] if other[0] != root]
        probe = min(.05, min(gaps)/4) if gaps else .05
        probe = max(.00005,probe)
        old = calculate_parashari_d2(position(root-timedelta(seconds=probe))[0])
        new = calculate_parashari_d2(position(root+timedelta(seconds=probe))[0])
        if old != new:
            # Use the right side of the certified bracket for forward-time
            # simulation so its chart consistently represents the new state.
            instant = max(root,hi) if hi <= end and not at_endpoint else root
            events.append({"instant":instant,"bracket_start":lo,"bracket_end":hi,
                           "boundary":boundary,"old_d2_sign":old,"new_d2_sign":new})
    return events


def _object_transitions(abbreviation, start, end, location):
    init_swiss_ephemeris()
    def position(instant):
        state = calculate_sidereal_position(abbreviation,instant,location,initialize=False)
        return state["longitude"], state["speed"]/86400
    if abbreviation == "Asc":
        if abs(location.latitude) > 35:
            raise TransitionSearchError("Ascendant transition search supports the configured Indian locations (latitude within ±35°).")
        return search_boundary_crossings(position,start,end,acceleration=100000/86400**2,max_speed=2000/86400)
    return search_boundary_crossings(position,start,end)


def find_d2_ascendant_transitions(start, end, location):
    return _object_transitions("Asc",start,end,location)


def find_planet_d2_transitions(planet, start, end, location):
    if planet not in [p[1] for p in PLANETS] + ["Ke"]:
        raise ValueError("Unknown classical planet abbreviation.")
    return _object_transitions(planet,start,end,location)


def find_d2_transitions(start, end, location):
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Transition range requires timezone-aware timestamps.")
    if end <= start or end-start > timedelta(days=MAX_DAYS):
        raise ValueError(f"Transition range must be positive and at most {MAX_DAYS} days.")
    return _cached_transitions(start.astimezone(IST_TZ),end.astimezone(IST_TZ),
                               location.name,location.latitude,location.longitude,location.elevation)


def card_hora_owner(instant, schedule, start, end):
    """Half-open Hora ownership, with TO included in the last overlapping card."""
    if instant == end:
        overlapping = [h for h in schedule if h.start_time < end and h.end_time > start]
        return max(overlapping,key=lambda h:h.start_time).start_time.isoformat()
    hora = active_hora(instant,schedule)
    return hora["start"] if hora else None


@lru_cache(maxsize=32)
def _cached_transitions(start,end,name,latitude,longitude,elevation):
    location = Location(name,latitude,longitude,elevation)
    schedule = hora_schedule(start,end,location)
    events = []
    for abbreviation in ["Asc"] + [p[1] for p in PLANETS] + ["Ke"]:
        roots = _object_transitions(abbreviation,start,end,location)
        for root in roots:
            instant = root["instant"]
            before = build_d2_chart(instant-timedelta(seconds=1),location)
            after = build_d2_chart(instant+timedelta(seconds=1),location)
            current = build_d2_chart(instant,location)
            old_position = next(p for p in before["positions"] if p["abbreviation"] == abbreviation)
            new_position = next(p for p in after["positions"] if p["abbreviation"] == abbreviation)
            current_position = next(p for p in current["positions"] if p["abbreviation"] == abbreviation)
            changed = [p["abbreviation"] for p in after["positions"] if any(
                old["abbreviation"] == p["abbreviation"] and
                (old["d2_sign"] != p["d2_sign"] or old["d2_house"] != p["d2_house"])
                for old in before["positions"])]
            hora = active_hora(instant,schedule)
            if hora is None:
                raise TransitionSearchError("Active Hora could not be determined; no partial timeline returned.")
            event_id = hashlib.sha256(f"{latitude}|{longitude}|{abbreviation}|{instant.isoformat()}".encode()).hexdigest()[:20]
            events.append({"id":event_id,"timestamp_utc":instant.astimezone(timezone.utc).isoformat(),
                "timestamp_ist":instant.isoformat(),"formatted_ist":instant.strftime("%Y-%m-%d %H:%M:%S IST"),
                "object":current_position["name"],"abbreviation":abbreviation,
                "event_type":"ascendant_change" if abbreviation == "Asc" else "planet_sign_change",
                "old_d2_sign":root["old_d2_sign"],"new_d2_sign":root["new_d2_sign"],
                "old_d2_sign_name":SIGNS[root["old_d2_sign"]-1],"new_d2_sign_name":SIGNS[root["new_d2_sign"]-1],
                "old_d2_house":old_position["d2_house"],"new_d2_house":new_position["d2_house"],
                "longitude":current_position["longitude"],"boundary_longitude":root["boundary"],
                "root_bracket_start":root["bracket_start"].isoformat(),"root_bracket_end":root["bracket_end"].isoformat(),
                "bracket_width_seconds":(root["bracket_end"]-root["bracket_start"]).total_seconds(),
                "active_hora":hora,"hora_ruler":hora["ruler"],"hora_start":hora["start"],
                "card_hora_start":card_hora_owner(instant,schedule,start,end),
                "changed_placements":changed,"before_chart":before,"after_chart":after,
                "impact":"Planetary house placements recalculated from D2 Lagna." if abbreviation == "Asc" else "Planet crossed a D2 sign midpoint."})
    events.sort(key=lambda event:(event["timestamp_utc"],event["abbreviation"]))
    for event in events:
        event["nearby_event_ids"] = [other["id"] for other in events if other is not event and
            abs((datetime.fromisoformat(other["timestamp_utc"])-datetime.fromisoformat(event["timestamp_utc"])).total_seconds()) <= 2]
    asc_count = sum(e["event_type"] == "ascendant_change" for e in events)
    return {"success":True,"start":start.isoformat(),"end":end.isoformat(),"timezone":"Asia/Kolkata",
            "events":events,"summary":{"total":len(events),"ascendant":asc_count,"planetary":len(events)-asc_count,
            "first":events[0]["timestamp_ist"] if events else None,"last":events[-1]["timestamp_ist"] if events else None},
            "endpoint_rule":"Search includes FROM and TO. Cards use [Hora start,Hora end); TO is included in the last overlapping card. Active Hora always uses the event timestamp.",
            "precision_note":"Bisection brackets ≤ 0.002 seconds; numerical precision relative to the installed ephemeris, not a guarantee of absolute astronomical accuracy."}
