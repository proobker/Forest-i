"""Fire hotspots from NASA FIRMS and weather from Open-Meteo, with a small cache.

The 7-day FIRMS files don't need a key. Older dates need a free FIRMS MAP_KEY.
"""
import csv
import io
import json
import time
import threading
import urllib.request
from pathlib import Path

import config

_cache = {}
FIRMS_FEEDS = {
    "VIIRS S-NPP": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_South_Asia_7d.csv",
    "VIIRS NOAA-20": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_South_Asia_7d.csv",
    "VIIRS NOAA-21": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_South_Asia_7d.csv",
}
SNAPSHOT = Path(__file__).resolve().parent.parent / "data" / "hotspots_7d.json"
BORDER_FILE = Path(__file__).resolve().parent.parent / "frontend" / "data" / "npl_ADM0.geojson"
_latest = {"data": None}


def _get(url, ttl):
    hit = _cache.get(url)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    req = urllib.request.Request(url, headers={"User-Agent": "forest-i/0.1"})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read().decode("utf-8")
    _cache[url] = (time.time(), body)
    return body


def _nepal_rings():
    try:
        g = json.loads(BORDER_FILE.read_text())["features"][0]["geometry"]
    except (OSError, KeyError, ValueError):
        return []  # no border file, fall back to the bounding box only
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [p[0] for p in polys]


NEPAL_RINGS = _nepal_rings()


def in_ring(lon, lat, ring):
    """Ray casting point-in-polygon check."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def in_nepal(lon, lat):
    return not NEPAL_RINGS or any(in_ring(lon, lat, r) for r in NEPAL_RINGS)


def _parse_firms(text, satellite, bbox):
    w, s, e, n = bbox
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
        except (KeyError, ValueError):
            continue
        if w <= lon <= e and s <= lat <= n and in_nepal(lon, lat):
            t = row.get("acq_time", "0000").zfill(4)
            out.append({"lat": lat, "lon": lon, "date": row.get("acq_date"), "time_utc": f"{t[:2]}:{t[2:]}",
                        "satellite": satellite, "confidence": row.get("confidence"),
                        "frp_mw": float(row.get("frp") or 0), "daynight": row.get("daynight")})
    return out


def hotspots(start_date=None, days=None):
    """Hotspots inside Nepal. Last 7 days by default, or an older range if we have a MAP_KEY."""
    bbox = config.NEPAL_BBOX
    if start_date and config.FIRMS_MAP_KEY:
        area = ",".join(map(str, bbox))
        url = (f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{config.FIRMS_MAP_KEY}/"
               f"VIIRS_SNPP_SP/{area}/{min(int(days or 10), 10)}/{start_date}")
        pts = _parse_firms(_get(url, 86400), "VIIRS S-NPP (archive)", bbox)
        return {"source": "NASA FIRMS archive", "range": f"{start_date} +{days}d", "points": pts}
    if _latest["data"] is None and SNAPSHOT.exists():
        data = json.loads(SNAPSHOT.read_text())
        data["points"] = [p for p in data["points"] if in_nepal(p["lon"], p["lat"])]
        _latest["data"] = data
    if _latest["data"] is None:
        return {"source": "NASA FIRMS VIIRS 375 m NRT", "range": "last 7 days", "points": [],
                "loading": True, "fetched_ts": None}
    return _latest["data"]


def refresh_hotspots():
    """The FIRMS files are big and slow, so we download them in the background and save a copy."""
    pts, errors = [], []
    old = (_latest["data"] or {}).get("points", [])
    for sat, url in FIRMS_FEEDS.items():
        try:
            pts += _parse_firms(_get(url, 1500), sat, config.NEPAL_BBOX)
        except Exception as e:
            errors.append(f"{sat}: {e}")
            pts += [p for p in old if p["satellite"] == sat]  # keep the last good copy of this satellite
    if errors and not pts:
        raise RuntimeError("; ".join(errors))
    data = {"source": "NASA FIRMS VIIRS 375 m NRT", "range": "last 7 days", "points": pts,
            "fetched_ts": time.time(), "errors": errors}
    _latest["data"] = data
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(data))
    return data


def start_refresher(log):
    def loop():
        while True:
            try:  # fill the weather cache so the risk card loads fast
                weather(config.PILOT["lat"], config.PILOT["lon"])
            except Exception as e:
                log("data", f"Open-Meteo fetch failed: {e}")
            try:
                d = refresh_hotspots()
                log("data", f"FIRMS refreshed: {len(d['points'])} Nepal hotspot(s) in last 7 days")
                time.sleep(1800)
            except Exception as e:
                log("data", f"FIRMS refresh failed (serving last snapshot): {e}")
                time.sleep(300)
    threading.Thread(target=loop, daemon=True).start()


def forecast(lat, lon):
    """Daily weather: the last 14 days, today and the next 3 days."""
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           "&daily=precipitation_sum,temperature_2m_max,relative_humidity_2m_min,wind_speed_10m_max"
           "&past_days=14&forecast_days=4&timezone=Asia%2FKathmandu")
    return json.loads(_get(url, 1800))


def weather(lat, lon):
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation"
           "&daily=precipitation_sum,temperature_2m_max,relative_humidity_2m_min"
           "&past_days=14&forecast_days=1&timezone=Asia%2FKathmandu")
    d = json.loads(_get(url, 900))
    return {"source": "Open-Meteo", "current": d["current"], "daily": d["daily"]}
