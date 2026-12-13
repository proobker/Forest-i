"""forest-i gateway server for the Raspberry Pi.

Run:  uvicorn main:app --host 0.0.0.0 --port 8000      (from the backend/ folder)
Demo without hardware:  FI_SIMULATE=1 uvicorn main:app --port 8000
"""
import random
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

import config
import db
import public_data
import report
import risk
from camera import Camera
from serial_bridge import SerialBridge, valid

STARTED = time.time()
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
STALE_S = 30


@asynccontextmanager
async def lifespan(app):
    startup()
    yield


app = FastAPI(title="forest-i", lifespan=lifespan)

_lock = threading.Lock()
baselines = {}            # device_id -> GasBaseline
last_seen = {}            # device_id -> ts
offline_flagged = set()
alert_output_on = False
sim = {"smoke_until": 0.0}


def log(kind, msg):
    db.log(kind, msg)


bridge = SerialBridge(config.SERIAL_PORT, config.SERIAL_BAUD, lambda m: on_uno(m), log)
cam = Camera(config.CAMERA_INDEX)


# ---------- core processing ----------

def raise_alert(source, kind, severity, message, dedupe_s=60):
    if db.add_alert(source, kind, severity, message, dedupe_s):
        log("alert", f"[{severity}] {source}: {message}")
        sync_alert_outputs()


def sync_alert_outputs():
    """Turn the Uno alert lights and buzzer on while any alert is open."""
    global alert_output_on
    on = db.open_alert_count() > 0
    if on != alert_output_on:
        alert_output_on = on
        bridge.send(f"ALERT {int(on)}")


def process(device_id, source, data):
    data = {k: v for k, v in data.items() if v is not None}
    with _lock:
        last_seen[device_id] = time.time()
        if device_id in offline_flagged:
            offline_flagged.discard(device_id)
            log("device", f"{device_id} back online")
        if "gas_raw" in data:
            b = baselines.setdefault(device_id, risk.GasBaseline(warmup=config.GAS_WARMUP_S // 2))  # one reading every 2 s
            g = b.update(data["gas_raw"])
            data.update(gas_baseline=g["baseline"], gas_z=g["z"], gas_rise_pct=g["rise_pct"],
                        gas_warming_up=g["warming_up"], gas_anomaly=g["anomaly"])
    db.add_reading(device_id, source, data)
    tag = " (simulated)" if source == "simulated" else ""
    if data.get("gas_anomaly"):
        raise_alert(device_id, "gas", "high",
                    f"MQ-2 reading {data['gas_raw']} is {data['gas_rise_pct']}% above baseline "
                    f"{data['gas_baseline']} (z={data['gas_z']}), possible smoke, verify on camera{tag}")
        if config.AUTO_PUMP:
            command(f"PUMP 3000", "auto")
    t = data.get("temperature")
    if t is not None and t >= config.TEMP_HIGH_C:
        raise_alert(device_id, "temp", "medium", f"Temperature {t:.1f}°C ≥ {config.TEMP_HIGH_C}°C{tag}")
    h = data.get("humidity")
    if h is not None and h <= config.HUMIDITY_LOW:
        raise_alert(device_id, "humidity", "low", f"Humidity {h:.0f}% ≤ {config.HUMIDITY_LOW}%, dry conditions{tag}")
    return data


def on_uno(msg):
    evt = msg.get("evt")
    if evt == "sw1":
        n = db.ack_alert()
        log("field", f"SW1 pressed on control panel, {n} alert(s) acknowledged")
        sync_alert_outputs()
    elif evt == "sw2":
        raise_alert("UNO_PANEL", "field_report", "critical",
                    "Field team pressed SW2: fire/smoke observed on site (human report)")
    elif evt == "boot":
        # the MQ-2 heater starts cold again, so learn its normal level from scratch
        with _lock:
            baselines.pop(msg.get("dev", "UNO_PANEL"), None)
        log("uno", "Uno restarted, gas baseline reset")
    elif evt:
        log("uno", f"event {evt}")
    else:
        dev = msg.get("dev", "UNO_PANEL")
        gas = msg.get("gas")
        data = {"temperature": msg.get("t"), "humidity": msg.get("h"), "light_raw": msg.get("ldr"),
                "pump_on": msg.get("pump")}
        if gas is not None and msg.get("gas_ok", 1) == 0:
            # the reading is jumping around: a loose wire, not smoke. Don't feed it to the smoke check.
            data["gas_wiring_fault"] = True
            raise_alert(dev, "sensor", "low", "MQ-2 signal on A3 is jumping around. Check the MQ-2 wires (AO to A3, VCC to 5V, GND).",
                        dedupe_s=600)
        elif gas is not None:
            # MQ-2 on Uno A3: 10-bit reading of a 0-5 V signal
            data.update(gas_raw=gas, gas_voltage=round(gas * 5 / 1023, 3))
        process(dev, "live", data)


def command(cmd, by="dashboard"):
    if not valid(cmd):
        raise HTTPException(400, f"Command not allowed: {cmd}")
    if cmd.startswith("PUMP") and int(cmd.split()[1]) > config.PUMP_MAX_MS:
        raise HTTPException(400, f"Pump run capped at {config.PUMP_MAX_MS} ms")
    sent = bridge.send(cmd)
    note = "sent to Uno" if sent else ("simulated, no Uno connected" if config.SIMULATE else "NOT sent, Uno offline")
    log("command", f"{cmd} by {by}: {note}")
    return {"cmd": cmd, "sent": sent, "note": note}


def watchdog():
    while True:
        now = time.time()
        for dev, ts in list(last_seen.items()):
            if now - ts > 60 and dev not in offline_flagged:
                offline_flagged.add(dev)
                raise_alert(dev, "offline", "low", f"No data from {dev} for {int(now - ts)} s")
        if cam.ok and cam.flame_frac > 0.04:
            raise_alert("CAMERA", "flame_colour", "medium",
                        f"{cam.flame_frac * 100:.1f}% of camera frame is flame-coloured, check the live view")
        time.sleep(5)


def simulator():
    """Fake readings (marked as simulated) so we can demo without the hardware."""
    t0 = time.time()
    while True:
        smoke = time.time() < sim["smoke_until"]
        drift = 15 * random.random()
        gas = int(1150 + drift + random.gauss(0, 12) + (random.uniform(700, 1100) if smoke else 0))
        process("ESP32_MQ2_01", "simulated",
                {"gas_raw": gas, "gas_voltage": round(gas / 4095 * 3.3, 3), "rssi": random.randint(-70, -55),
                 "uptime_s": int(time.time() - t0)})
        if not bridge.connected:
            process("UNO_PANEL", "simulated",
                    {"temperature": round(24 + random.gauss(0, .3) + (9 if smoke else 0), 1),
                     "humidity": round(52 + random.gauss(0, 1) - (25 if smoke else 0)),
                     "lm35_c": round(25 + random.gauss(0, .4), 1), "light_raw": 600 + random.randint(-15, 15)})
        time.sleep(2)


def startup():
    db.conn()
    log("system", f"forest-i started (simulate={config.SIMULATE}, serial={config.SERIAL_PORT})")
    bridge.start()
    cam.start()
    public_data.start_refresher(log)
    threading.Thread(target=watchdog, daemon=True).start()
    if config.SIMULATE:
        threading.Thread(target=simulator, daemon=True).start()


# ---------- API ----------

class SensorIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    device_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,32}$")
    gas_raw: Optional[int] = Field(None, ge=0, le=4095)
    gas_voltage: Optional[float] = Field(None, ge=0, le=5)
    temperature: Optional[float] = Field(None, ge=-40, le=125)
    humidity: Optional[float] = Field(None, ge=0, le=100)
    rssi: Optional[int] = Field(None, ge=-127, le=0)
    uptime_s: Optional[int] = Field(None, ge=0)


@app.post("/api/sensor")
def post_sensor(r: SensorIn):
    data = process(r.device_id, "live", r.model_dump(exclude={"device_id"}))
    return {"ok": True, "gas_anomaly": data.get("gas_anomaly", False)}


@app.get("/api/sensors")
def get_sensors():
    now = time.time()
    return [{**r, "online": now - r["ts"] < STALE_S} for r in db.latest_readings()]


@app.get("/api/history")
def get_history(device_id: str, minutes: int = Query(15, ge=1, le=1440)):
    return db.history(device_id, time.time() - minutes * 60)


@app.get("/api/alerts")
def get_alerts():
    return db.alerts()


class AckIn(BaseModel):
    id: Optional[int] = None


@app.post("/api/alerts/ack")
def ack(a: AckIn):
    n = db.ack_alert(a.id)
    log("alert", f"{n} alert(s) acknowledged from dashboard")
    sync_alert_outputs()
    return {"acked": n}


@app.get("/api/events")
def get_events():
    return db.events()


class CommandIn(BaseModel):
    cmd: str = Field(max_length=24)


@app.post("/api/command")
def post_command(c: CommandIn):
    return command(c.cmd.strip().upper())


@app.post("/api/demo/smoke")
def demo_smoke():
    if not config.SIMULATE:
        raise HTTPException(400, "Only available in simulation mode")
    sim["smoke_until"] = time.time() + 20
    log("demo", "Simulated smoke event injected for 20 s (demo data)")
    trial("start", "simulated smoke")
    threading.Timer(20, trial, ("stop", "simulated smoke")).start()
    return {"ok": True}


class TrialIn(BaseModel):
    action: str = Field(pattern="^(start|stop)$")


def trial(action, label="controlled smoke test"):
    log("trial", f"{action} {label}")


@app.post("/api/trial")
def post_trial(t: TrialIn):
    _, open_start = db.trial_windows()
    if t.action == "start" and open_start:
        raise HTTPException(400, "A test is already running")
    if t.action == "stop" and not open_start:
        raise HTTPException(400, "No test is running")
    trial(t.action)
    return {"ok": True}


@app.get("/api/trial/report")
def trial_report():
    """Detection delay, missed tests and false alerts for the controlled smoke tests."""
    windows, open_start = db.trial_windows()
    since = windows[0][0] if windows else time.time()
    out = risk.score_trials(windows, db.alert_times(["gas", "flame_colour"], since))
    out.update(running=open_start is not None, since=since if windows else None)
    return out


@app.get("/api/status")
def status():
    now = time.time()
    s = db.stats(now - 600)
    for row in s:  # devices send every 2 s, so this is how many we expected
        span = max(row["last"] - row["first"], 1)
        row["delivery_pct"] = round(min(100, 100 * row["n"] / (span / 2 + 1)), 1)
    return {"uptime_s": int(now - STARTED), "simulate": config.SIMULATE,
            "serial": {"connected": bridge.connected, "port": bridge.port},
            "camera": {"ok": cam.ok, "error": cam.error, "flame_frac": round(cam.flame_frac, 4)},
            "open_alerts": db.open_alert_count(), "auto_pump": config.AUTO_PUMP,
            "pump_max_ms": config.PUMP_MAX_MS, "devices_10min": s, "pilot": config.PILOT}


@app.get("/api/hotspots")
def get_hotspots(start_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
                 days: int = Query(10, ge=1, le=10)):
    try:
        return public_data.hotspots(start_date, days)
    except Exception as e:
        raise HTTPException(502, f"FIRMS unavailable: {e}")


@app.get("/api/risk")
def get_risk():
    p = config.PILOT
    try:
        w = public_data.weather(p["lat"], p["lon"])
    except Exception as e:
        raise HTTPException(502, f"Open-Meteo unavailable: {e}")
    hd = public_data.hotspots()
    hs, hs_err = hd["points"], ("FIRMS still loading" if hd.get("loading") else None)
    near = [h for h in hs if risk.haversine_km(p["lat"], p["lon"], h["lat"], h["lon"]) <= config.HOTSPOT_RADIUS_KM]
    cur = w["current"]
    # skip today, it isn't over yet
    dry = risk.dry_days_from(w["daily"]["precipitation_sum"][:-1])
    out = risk.fire_weather_risk(cur["temperature_2m"], cur["relative_humidity_2m"], cur["wind_speed_10m"],
                                 dry, len(near))
    out.update(weather=cur, daily=w["daily"], hotspots_near=near, hotspot_error=hs_err, pilot=p,
               sources=["Open-Meteo forecast API", "NASA FIRMS VIIRS NRT"], computed_ts=time.time())
    return out


@app.post("/api/report")
def make_report():
    facts = report.gather(get_risk(), get_sensors(), get_alerts(), public_data.hotspots())
    text, by = report.ai_report(facts)
    log("report", f"situation report written by {by}")
    return {"text": text, "by": by, "whatsapp_url": report.whatsapp_link(text), "facts": facts}


@app.get("/api/camera.jpg")
def camera_jpg():
    if not cam.jpeg:
        raise HTTPException(503, cam.error or "Camera starting")
    return Response(cam.jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/camera.mjpg")
def camera_mjpg():
    if not cam.jpeg:
        raise HTTPException(503, cam.error or "Camera starting")
    return StreamingResponse(cam.mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")


app.mount("/", StaticFiles(directory=FRONTEND), name="frontend")
