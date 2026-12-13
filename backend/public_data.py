"""NASA FIRMS hotspots + Open-Meteo weather, cached so the Pi does not hammer the APIs.

FIRMS: the public 7-day VIIRS South Asia CSVs need no key. Historical ranges need a free MAP_KEY.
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


def _parse_firms(text, satellite, bbox):
    w, s, e, n = bbox
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
        except (KeyError, ValueError):
            continue
        if w <= lon <= e and s <= lat <= n:
            t = row.get("acq_time", "0000").zfill(4)
            out.append({"lat": lat, "lon": lon, "date": row.get("acq_date"), "time_utc": f"{t[:2]}:{t[2:]}",
                        "satellite": satellite, "confidence": row.get("confidence"),
                        "frp_mw": float(row.get("frp") or 0), "daynight": row.get("daynight")})
    return out


def hotspots(start_date=None, days=None):
    """Nepal hotspots. Default: last 7 days (no key). With MAP_KEY + start_date: historical archive."""
    bbox = config.NEPAL_BBOX
    if start_date and config.FIRMS_MAP_KEY:
        area = ",".join(map(str, bbox))
        url = (f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{config.FIRMS_MAP_KEY}/"
               f"VIIRS_SNPP_SP/{area}/{min(int(days or 10), 10)}/{start_date}")
        pts = _parse_firms(_get(url, 86400), "VIIRS S-NPP (archive)", bbox)
        return {"source": "NASA FIRMS archive", "range": f"{start_date} +{days}d", "points": pts}
    if _latest["data"] is None and SNAPSHOT.exists():
        _latest["data"] = json.loads(SNAPSHOT.read_text())
    if _latest["data"] is None:
        return {"source": "NASA FIRMS VIIRS 375 m NRT", "range": "last 7 days", "points": [],
                "loading": True, "fetched_ts": None}
    return _latest["data"]


def refresh_hotspots():
    """The South Asia CSVs are MBs and slow, so fetch in the background and keep a disk snapshot."""
    pts, errors = [], []
    for sat, url in FIRMS_FEEDS.items():
        try:
            pts += _parse_firms(_get(url, 1500), sat, config.NEPAL_BBOX)
        except Exception as e:
            errors.append(f"{sat}: {e}")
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
            try:  # warm the weather cache so /api/risk answers instantly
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


def weather(lat, lon):
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation"
           "&daily=precipitation_sum,temperature_2m_max,relative_humidity_2m_min"
           "&past_days=14&forecast_days=1&timezone=Asia%2FKathmandu")
    d = json.loads(_get(url, 900))
    return {"source": "Open-Meteo", "current": d["current"], "daily": d["daily"]}
