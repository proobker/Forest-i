"""All tunables in one place; override with environment variables on the Pi."""
import os

env = os.environ.get

PILOT = {
    "name": env("FI_PILOT_NAME", "Chure foothills, Makwanpur–Chitwan"),
    "lat": float(env("FI_PILOT_LAT", "27.465")),
    "lon": float(env("FI_PILOT_LON", "84.925")),
    # west, south, east, north
    "bbox": [float(v) for v in env("FI_PILOT_BBOX", "84.80,27.38,85.05,27.55").split(",")],
}
NEPAL_BBOX = [80.05, 26.34, 88.20, 30.45]
HOTSPOT_RADIUS_KM = 30

SERIAL_PORT = env("FI_SERIAL_PORT", "auto")        # "auto", "none", or e.g. /dev/ttyACM0, COM5
SERIAL_BAUD = 115200
CAMERA_INDEX = int(env("FI_CAMERA", "0"))         # -1 disables the camera
SIMULATE = env("FI_SIMULATE", "0") == "1"         # labelled demo data when no hardware is attached
FIRMS_MAP_KEY = env("FI_FIRMS_MAP_KEY", "")       # optional: enables historical hotspot queries

# Alert thresholds (local demo node). Gas uses the learned-baseline detector in risk.py.
TEMP_HIGH_C = float(env("FI_TEMP_HIGH", "45"))
HUMIDITY_LOW = float(env("FI_HUMIDITY_LOW", "20"))
AUTO_PUMP = env("FI_AUTO_PUMP", "0") == "1"       # off by default: pump is a supervised manual demo
PUMP_MAX_MS = 10_000                              # firmware also enforces this cap
