"""Numerical bracketing cases and real Swiss Ephemeris transition checks."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from hora_calculator.d2_transitions import (
    TIME_TOLERANCE, TransitionSearchError, angular_distance, card_hora_owner,
    find_d2_transitions, find_planet_d2_transitions,
    refine_d2_boundary_crossing, search_boundary_crossings,
)
from hora_calculator.d2 import (build_d2_chart, calculate_parashari_d2,
                               calculate_sidereal_ascendant, calculate_sidereal_positions, hora_schedule)
from hora_calculator.location_manager import get_location_by_preset_id
from hora_calculator.time_utils import IST_TZ, parse_date_and_time_range
from web_app import app


class TestBoundarySearch(unittest.TestCase):
    origin = datetime(2026,10,21,8,tzinfo=IST_TZ)

    def search(self,function,seconds=600,**kwargs):
        def state(instant):
            x=(instant-self.origin).total_seconds()
            longitude,speed=function(x)
            return longitude%360,speed
        return search_boundary_crossings(state,self.origin,self.origin+timedelta(seconds=seconds),**kwargs)

    def test_exact_midpoint_forward_and_retrograde(self):
        for direction in (1,-1):
            events=self.search(lambda t:(15+direction*(t-100)*.001,direction*.001),max_speed=.01,acceleration=.00001)
            self.assertEqual(len(events),1)
            event=events[0]
            self.assertLess(abs((event["instant"]-self.origin).total_seconds()-100),.002)
            self.assertEqual((event["old_d2_sign"],event["new_d2_sign"]),(5,4) if direction==1 else (4,5))

    def test_no_false_d1_sign_boundary_or_wrap(self):
        for boundary in (0,30,360):
            events=self.search(lambda t:(boundary+(t-100)*.001,.001),max_speed=.01,acceleration=.00001)
            self.assertEqual(events,[])
        self.assertEqual(calculate_parashari_d2(359.999),calculate_parashari_d2(.001))

    def test_stationary_recrossing_with_equal_window_endpoint_placements(self):
        # Two genuine crossings inside one five-minute window. Endpoint D2
        # comparison would find none. Motion reverses at t=150 seconds.
        def motion(t):
            return 15.01-.000001*(t-150)**2,-.000002*(t-150)
        events=self.search(motion,seconds=300,max_speed=.01,acceleration=.000003)
        self.assertEqual(len(events),2)
        self.assertLess(abs((events[0]["instant"]-self.origin).total_seconds()-50),.002)
        self.assertLess(abs((events[1]["instant"]-self.origin).total_seconds()-250),.002)
        self.assertEqual([event["old_d2_sign"] for event in events],[5,4])

    def test_very_close_stationary_recrossings(self):
        events=self.search(lambda t:(15+1e-8-.000001*(t-150)**2,-.000002*(t-150)),
                           seconds=300,max_speed=.01,acceleration=.000003)
        self.assertEqual(len(events),2)
        expected=(149.9,150.1)
        for event,seconds in zip(events,expected):
            self.assertLess(abs((event["instant"]-self.origin).total_seconds()-seconds),.002)

    def test_stationary_touch_does_not_change_placement(self):
        events=self.search(lambda t:(15-.000001*(t-150)**2,-.000002*(t-150)),
                           seconds=300,max_speed=.01,acceleration=.000003)
        self.assertEqual(events,[])

    def test_bisection_convergence_and_unbracketed_error(self):
        position=lambda dt:(14+(dt-self.origin).total_seconds()*.01,.01)
        root,left,right=refine_d2_boundary_crossing(position,15,self.origin,self.origin+timedelta(seconds=200))
        self.assertEqual(root,self.origin+timedelta(seconds=100))
        self.assertLessEqual((right-left).total_seconds(),TIME_TOLERANCE)
        with self.assertRaises(TransitionSearchError):
            refine_d2_boundary_crossing(position,45,self.origin,self.origin+timedelta(seconds=200))

    def test_shared_sampling_boundary_and_exact_query_endpoints(self):
        # Guard begins at -0.1 sec, so t=299.9 is a shared scan endpoint.
        for root_time in (0,299.9,600):
            events=self.search(lambda t:(15+(t-root_time)*.001,.001),max_speed=.01,acceleration=.00001)
            self.assertEqual(len(events),1)
            self.assertLess(abs((events[0]["instant"]-self.origin).total_seconds()-root_time),.002)
            if root_time in (0,600):
                self.assertEqual(events[0]["instant"],self.origin+timedelta(seconds=root_time))

    def test_limits_fail_instead_of_partial_success(self):
        with self.assertRaises(TransitionSearchError):
            self.search(lambda t:(10+t*10,10))
        loc=get_location_by_preset_id("1")
        with self.assertRaises(ValueError): find_d2_transitions(self.origin,self.origin+timedelta(days=32),loc)
        with self.assertRaises(ValueError): find_d2_transitions(self.origin.replace(tzinfo=None),self.origin,loc)


class TestRealTransitions(unittest.TestCase):
    client=TestClient(app)
    payload={"date_str":"2026-10-21","from_time":"08:00","to_time":"15:00","location_id":"1"}

    def test_real_ascendant_events_and_independent_root_validation_all_locations(self):
        start,end=parse_date_and_time_range("2026-10-21","08:00","15:00")
        for location_id in ("1","2","3","4"):
            location=get_location_by_preset_id(location_id)
            result=find_d2_transitions(start,end,location)
            self.assertGreater(len(result["events"]),0)
            for event in result["events"]:
                self.assertEqual(event["event_type"],"ascendant_change")
                self.assertLessEqual(event["bracket_width_seconds"],.002)
                instant=datetime.fromisoformat(event["timestamp_ist"])
                # Separate calculation path and tighter root resolution.
                left,right=instant-timedelta(seconds=.1),instant+timedelta(seconds=.1)
                fn=lambda t:angular_distance(calculate_sidereal_ascendant(t,location),event["boundary_longitude"])
                a=fn(left)
                while (right-left).total_seconds()>.0001:
                    mid=left+(right-left)/2
                    if a*fn(mid)<=0:right=mid
                    else:left,a=mid,fn(mid)
                self.assertLess(abs((instant-(left+(right-left)/2)).total_seconds()),.002)
                old,new=event["before_chart"],event["after_chart"]
                self.assertEqual(old,build_d2_chart(instant-timedelta(seconds=1),location))
                self.assertEqual(new,build_d2_chart(instant+timedelta(seconds=1),location))
                self.assertNotEqual(old["ascendant_sign"],new["ascendant_sign"])
                self.assertEqual(event["old_d2_sign"],old["ascendant_sign"])
                self.assertEqual(event["new_d2_sign"],new["ascendant_sign"])
                self.assertGreater(len(event["changed_placements"]),1)
                for before,after in zip(old["positions"][1:],new["positions"][1:]):
                    self.assertEqual(before["d2_sign"],after["d2_sign"])
                    self.assertNotEqual(before["d2_house"],after["d2_house"])

    def test_planetary_midpoint_moon_and_multiple_events_inside_one_hora(self):
        # Around new Moon the Ascendant and Moon can both change within a Hora;
        # the table must preserve their distinct causes, even close together.
        start,end=parse_date_and_time_range("2026-10-22","00:00","23:59")
        location=get_location_by_preset_id("1")
        result=find_d2_transitions(start,end,location)
        planets=[e for e in result["events"] if e["event_type"]=="planet_sign_change"]
        self.assertTrue(any(e["abbreviation"]=="Mo" for e in planets))
        for event in planets:
            index=next(i for i,p in enumerate(event["before_chart"]["positions"]) if p["abbreviation"]==event["abbreviation"])
            self.assertNotEqual(event["before_chart"]["positions"][index]["d2_sign"],event["after_chart"]["positions"][index]["d2_sign"])
        counts={}
        for event in result["events"]:counts[event["card_hora_start"]]=counts.get(event["card_hora_start"],0)+1
        self.assertEqual(sum(counts.values()),len(result["events"]))
        self.assertGreaterEqual(max(counts.values()),2)

    def test_api_midnight_utc_hora_ownership_uniqueness_and_cache(self):
        payload={**self.payload,"from_time":"22:00","to_time":"02:00"}
        response=self.client.post("/api/d2/transitions",json=payload)
        self.assertEqual(response.status_code,200,response.text)
        data=response.json()
        self.assertTrue(data["end"].startswith("2026-10-22"))
        self.assertEqual(len({e["id"] for e in data["events"]}),len(data["events"]))
        instants=[e["timestamp_utc"] for e in data["events"]]
        self.assertEqual(instants,sorted(instants))
        for event in data["events"]:
            instant=datetime.fromisoformat(event["timestamp_ist"])
            self.assertEqual(instant.astimezone(timezone.utc),datetime.fromisoformat(event["timestamp_utc"]))
            self.assertLessEqual(datetime.fromisoformat(event["active_hora"]["start"]),instant)
            self.assertGreater(datetime.fromisoformat(event["active_hora"]["end"]),instant)
            self.assertEqual(event["card_hora_start"],event["active_hora"]["start"])
        with patch("hora_calculator.d2_transitions._object_transitions",side_effect=AssertionError("cache missed")):
            self.assertEqual(self.client.post("/d2/transitions",json=payload).json(),data)

    def test_card_boundary_ownership_and_final_endpoint(self):
        start,end=parse_date_and_time_range("2026-10-21","08:00","15:00")
        schedule=hora_schedule(start,end,get_location_by_preset_id("1"))
        boundary=schedule[1].start_time
        self.assertEqual(card_hora_owner(boundary,schedule,start,end),schedule[1].start_time.isoformat())
        self.assertEqual(card_hora_owner(boundary,schedule,start,boundary),schedule[0].start_time.isoformat())

    def test_real_mercury_retrograde_and_direct_recrossing_across_station(self):
        location=get_location_by_preset_id("1")
        start=datetime(2026,11,1,tzinfo=IST_TZ)
        end=datetime(2026,12,1,tzinfo=IST_TZ)
        events=find_planet_d2_transitions("Me",start,end,location)
        self.assertEqual(len(events),2)
        self.assertEqual([(e["old_d2_sign"],e["new_d2_sign"]) for e in events],[(4,5),(5,4)])
        for index,event in enumerate(events):
            instant=event["instant"]
            before=next(p for p in calculate_sidereal_positions(instant-timedelta(seconds=.1),location) if p["abbreviation"]=="Me")
            after=next(p for p in calculate_sidereal_positions(instant+timedelta(seconds=.1),location) if p["abbreviation"]=="Me")
            self.assertEqual(calculate_parashari_d2(before["longitude"]),event["old_d2_sign"])
            self.assertEqual(calculate_parashari_d2(after["longitude"]),event["new_d2_sign"])
            self.assertEqual(before["speed"]<0,index==0)

    def test_full_day_search_matches_dense_independent_ascendant_scan(self):
        start,end=parse_date_and_time_range("2026-10-21","00:00","23:59")
        location=get_location_by_preset_id("1")
        events=[e for e in find_d2_transitions(start,end,location)["events"] if e["event_type"]=="ascendant_change"]
        expected=[]
        previous=start
        old=calculate_parashari_d2(calculate_sidereal_ascendant(start,location))
        while previous<end:
            instant=min(end,previous+timedelta(seconds=20))
            new=calculate_parashari_d2(calculate_sidereal_ascendant(instant,location))
            if new!=old:expected.append((previous,instant,old,new))
            previous,old=instant,new
        self.assertEqual(len(events),len(expected))
        for event,(left,right,old,new) in zip(events,expected):
            instant=datetime.fromisoformat(event["timestamp_ist"])
            self.assertLessEqual(left,instant)
            self.assertLessEqual(instant,right)
            self.assertEqual((event["old_d2_sign"],event["new_d2_sign"]),(old,new))

    def test_no_changes_validation_failure_and_assets(self):
        response=self.client.post("/api/d2/transitions",json={**self.payload,"from_time":"08:00","to_time":"08:01"})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["summary"]["total"],0)
        for changes in ({"location_id":"999"},{"from_time":"25:00"},{"date_str":"bad"}):
            self.assertIn(self.client.post("/api/d2/transitions",json={**self.payload,**changes}).status_code,(400,422))
        with patch("web_app.find_d2_transitions",side_effect=TransitionSearchError("incomplete search")):
            response=self.client.post("/api/d2/transitions",json=self.payload)
            self.assertEqual(response.status_code,400)
            self.assertIn("incomplete search",response.json()["detail"])
        root=Path(__file__).resolve().parents[1]
        for folder in ("static","public","public/static"):
            self.assertEqual((root/"d2-transitions.js").read_bytes(),(root/folder/"d2-transitions.js").read_bytes())


if __name__=="__main__":unittest.main()
