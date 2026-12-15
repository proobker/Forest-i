"""Settings. Change them with environment variables on the Pi."""
import os
from pathlib import Path

# read forest-i.env from the project folder, so a plain "uvicorn main:app" gets the same settings
# as the Pi service and Docker. Values already set in the environment win.
_env_file = Path(__file__).resolve().parent.parent / "forest-i.env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _k, _sep, _v = _line.partition("=")
        if _sep and not _k.strip().startswith("#"):
            os.environ.setdefault(_k.strip(), _v.strip())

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

# Local AI: Ollama on this machine or a laptop on the same Wi-Fi (see docs/LOCAL_AI.md).
# It decides if sensor/camera data is fire related and writes the reports. Empty FI_AI_URL turns AI off (rules only).
AI_URL = env("FI_AI_URL", "http://localhost:11434/v1/chat/completions")
AI_MODEL = env("FI_AI_MODEL", "gemma3:4b")
AI_KEY = env("FI_AI_KEY", "")
AI_EFFORT = env("FI_AI_EFFORT", "")  # e.g. "low" for Gemini, so it answers fast instead of thinking long
AI_VISION = env("FI_AI_VISION", "1") == "1"       # send the camera photo too; use 0 for text-only models
AI_CHECK_S = int(env("FI_AI_CHECK_S", "120"))     # AI fire check this often, and at once when a rule fires

WHATSAPP_TO = env("FI_WHATSAPP_TO", "")          # number for the dashboard's WhatsApp button, e.g. 9779812345678
# automatic messages go to a free Telegram bot (see docs/LOCAL_AI.md). Keep both in forest-i.env
TELEGRAM_TOKEN = env("FI_TELEGRAM_TOKEN", "")      # from @BotFather
TELEGRAM_CHAT_ID = env("FI_TELEGRAM_CHAT_ID", "")  # your chat or the team group
REPORT_EVERY_MIN = float(env("FI_REPORT_EVERY_MIN", "60"))  # 0 stops the automatic reports

# alert limits for the local node (gas uses the baseline check in risk.py)
GAS_WARMUP_S = int(env("FI_GAS_WARMUP_S", "30"))  # short so the demo is ready fast; a cold MQ-2 can drift for a few minutes
TEMP_HIGH_C = float(env("FI_TEMP_HIGH", "45"))
HUMIDITY_LOW = float(env("FI_HUMIDITY_LOW", "20"))
