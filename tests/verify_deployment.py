import urllib.request
import json
import sys

base = "https://testpapa.vercel.app"

print("=" * 60)
print(f"VERIFYING LIVE VERCEL DEPLOYMENT: {base}")
print("=" * 60)

# 1. Root /
try:
    req = urllib.request.Request(base + "/", headers={"User-Agent": "Mozilla/5.0"})
    res = urllib.request.urlopen(req)
    body = res.read()
    print(f"[PASS] / -> Status: {res.status}, Type: {res.headers.get('Content-Type')}, Bytes: {len(body)}")
except Exception as e:
    print(f"[FAIL] / -> Error: {e}")

# 2. Style & Script
for asset in ["/style.css", "/app.js", "/static/style.css", "/static/app.js"]:
    try:
        req = urllib.request.Request(base + asset, headers={"User-Agent": "Mozilla/5.0"})
        res = urllib.request.urlopen(req)
        print(f"[PASS] {asset} -> Status: {res.status}, Type: {res.headers.get('Content-Type')}")
    except Exception as e:
        print(f"[FAIL] {asset} -> Error: {e}")

# 3. Locations API
try:
    req = urllib.request.Request(base + "/api/locations", headers={"User-Agent": "Mozilla/5.0"})
    res = urllib.request.urlopen(req)
    data = json.loads(res.read())
    loc_names = [l["name"] for l in data.get("locations", [])]
    print(f"[PASS] /api/locations -> Status: {res.status}, Locations: {loc_names}")
except Exception as e:
    print(f"[FAIL] /api/locations -> Error: {e}")

# 4. Calculate API
try:
    payload = json.dumps({
        "date_str": "2026-10-13",
        "from_time": "08:00",
        "to_time": "12:00",
        "location_id": "4",
    }).encode("utf-8")
    req = urllib.request.Request(
        base + "/api/calculate",
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
    )
    res = urllib.request.urlopen(req)
    calc = json.loads(res.read())
    rows_count = len(calc.get("rows", []))
    day_ruler = calc.get("day_ruler")
    print(f"[PASS] /api/calculate -> Status: {res.status}, Rows: {rows_count}, Day Ruler: {day_ruler}")
except Exception as e:
    print(f"[FAIL] /api/calculate -> Error: {e}")

print("=" * 60)
