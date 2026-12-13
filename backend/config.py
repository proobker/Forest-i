"""Settings. Change them with environment variables on the Pi."""
import os

env = os.environ.get

PILOT = {
    "name": env("FI_PILOT_NAME", "Chure foothills, Makwanpur–Chitwan"),
    "lat": float(env("FI_PILOT_LAT", "27.465")),
    "lon": float(env("FI_PILOT_LON", "84.925")),
    # west, south, east, north
    "bbox": [float(v) for v in env("FI_PILOT_BBOX", "84.80,27.38,85.05,27.55").split(",")],
    # where the sensor node really is; set it to your location
    "node": [float(env("FI_NODE_LAT", "27.465")), float(env("FI_NODE_LON", "84.925"))],
}
NEPAL_BBOX = [80.05, 26.34, 88.20, 30.45]
HOTSPOT_RADIUS_KM = 30

SERIAL_PORT = env("FI_SERIAL_PORT", "auto")        # "auto", "none", or e.g. /dev/ttyACM0, COM5
SERIAL_BAUD = 115200
CAMERA_INDEX = int(env("FI_CAMERA", "0"))         # -1 disables the camera
FIRMS_MAP_KEY = env("FI_FIRMS_MAP_KEY", "")       # optional, for older hotspot dates

# alert limits for the local node (gas uses the baseline check in risk.py)
# free AI for reports. Gemini: https://generativelanguage.googleapis.com/v1beta/openai/chat/completions
# with FI_AI_MODEL=gemini-flash-latest and a free key from aistudio.google.com. Empty FI_AI_URL turns AI off.
AI_URL = env("FI_AI_URL", "https://text.pollinations.ai/openai")
AI_MODEL = env("FI_AI_MODEL", "openai")
AI_KEY = env("FI_AI_KEY", "")
AI_EFFORT = env("FI_AI_EFFORT", "")  # e.g. "low" for Gemini, so it answers fast instead of thinking long
WHATSAPP_TO = env("FI_WHATSAPP_TO", "")          # number for reports, e.g. 9779812345678 (keep it in forest-i.env)
GAS_WARMUP_S = int(env("FI_GAS_WARMUP_S", "240"))  # a cold MQ-2 needs a few minutes
TEMP_HIGH_C = float(env("FI_TEMP_HIGH", "45"))
HUMIDITY_LOW = float(env("FI_HUMIDITY_LOW", "20"))
AUTO_PUMP = env("FI_AUTO_PUMP", "0") == "1"       # off by default, the pump should be run by hand
PUMP_MAX_MS = 10_000                              # the Uno has the same limit
