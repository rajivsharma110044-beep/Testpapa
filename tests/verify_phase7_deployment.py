"""Live API/asset/export regression checks; optional protected-preview cookie jar."""
import http.cookiejar
import io
import json
import os
from pathlib import Path
import sys
import time
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from datetime import datetime
from hora_calculator.d1_d9 import generate_d1_d9_charts
from hora_calculator.location_manager import get_location_by_preset_id


def verify(base):
    session = requests.Session()
    cookie_file = os.environ.get("CHART_TEST_COOKIE_FILE")
    if cookie_file:
        jar = http.cookiejar.MozillaCookieJar(cookie_file)
        jar.load(ignore_discard=True,ignore_expires=True)
        session.cookies = jar
    checks = []
    def request(method,path,payload=None,signature=None):
        start=time.perf_counter()
        response=session.request(method,base.rstrip('/')+path,json=payload,timeout=90)
        assert response.status_code==200, f"{path}: HTTP {response.status_code} {response.text[:200]}"
        if signature: assert response.content.startswith(signature), f"{path}: invalid export signature"
        checks.append({"method":method,"path":path,"status":response.status_code,
                       "bytes":len(response.content),"seconds":round(time.perf_counter()-start,3)})
        print('PASS',method,path,len(response.content),'bytes')
        return response
    html=request('GET','/').text
    assert 'tabBtnD1D9' in html and '/static/d1-d9.js' in html
    for name in ('app.js','style.css','d2.js','d2-transitions.js','moon-tracker.js','d1-d9.js'):
        for prefix in ('/','/static/'):
            response=request('GET',prefix+name)
            # Compare text: Git checkouts may use different CRLF line endings.
            assert response.text.replace('\r\n','\n')==(ROOT/name).read_text(encoding='utf-8')
    assert len(request('GET','/api/locations').json()['locations'])==4
    assert len(request('GET','/api/nakshatras').json()['nakshatras'])==27
    request('GET','/api/solar-times?date=2026-10-27&location_id=1')
    payload={"date_str":"2026-10-27","from_time":"08:00","to_time":"08:10","location_id":"1"}
    assert request('POST','/api/calculate',payload).json()['rows']
    assert request('POST','/api/sub-sub-hora',payload).json()['rows']
    assert request('POST','/api/d2/hora-charts',payload).json()['charts']
    instant={**payload,"timestamp":"2026-10-27T08:05:17+05:30"}
    assert len(request('POST','/api/d2/chart-at-time',instant).json()['chart']['positions'])==10
    request('POST','/api/d2/transitions',payload)
    calendar={"nakshatra_id":1,"from_date":"2026-10-01","to_date":"2026-10-31","location_id":"1"}
    assert request('POST','/api/nakshatra-calendar',calendar).json()['occurrences']
    request('GET','/api/moon/position')
    moon=request('POST','/api/moon/position',{"timestamp":instant['timestamp']}).json()
    for location in ('1','2','3','4'):
        data=request('POST','/api/charts/d1-d9',{"timestamp":instant['timestamp'],"location_id":location}).json()
        expected=generate_d1_d9_charts(datetime.fromisoformat(instant['timestamp']),get_location_by_preset_id(location))
        assert data['timestamp']==data['d1']['timestamp']==data['d9']['timestamp']
        for actual,reference in zip(data['positions'],expected['positions']):
            assert abs(actual['longitude']-reference['longitude'])<1e-7
            for key in ('d1_sign','d1_house','d9_sign','d9_house','retrograde'):
                assert actual[key]==reference[key],(actual['name'],key)
        assert abs(data['positions'][2]['longitude']-moon['longitude'])<1e-7
    for timestamp in ('1850-01-01T00:00:01+05:30','2100-12-31T23:59:59+05:30'):
        data=request('POST','/api/charts/d1-d9',{"timestamp":timestamp,"location_id":"1"}).json()
        assert data['timestamp']==timestamp and len(data['positions'])==10
    for path,body,signature in (
        ('/api/download/excel',payload,b'PK'),('/api/download/pdf',payload,b'%PDF'),
        ('/api/download/sub-sub-excel',payload,b'PK'),('/api/download/sub-sub-pdf',payload,b'%PDF'),
        ('/api/nakshatra-calendar/export/excel',calendar,b'PK')):
        request('POST',path,body,signature)
    csv=request('POST','/api/nakshatra-calendar/export/csv',calendar)
    assert 'text/csv' in csv.headers['content-type']
    output=ROOT/'tests/scratch'/('phase7-live-'+('preview' if 'qkx1kolbx' in base else 'production')+'.json')
    output.write_text(json.dumps({"base":base,"checks":checks},indent=2),encoding='utf-8')
    print(f'{len(checks)} live checks passed: {base}')


if __name__=='__main__': verify(sys.argv[1])
