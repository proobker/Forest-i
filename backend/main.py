"""forest-i gateway server for the Raspberry Pi.

Run:  uvicorn main:app --host 0.0.0.0 --port 8000      (from the backend/ folder)
"""
import queue
import re
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

import ai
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
suspects = queue.Queue()  # rule hits waiting for the AI to decide
last_suspect = {}         # (source, kind) -> ts, so one smoke puff asks the AI once a minute, not every 2 s
ai_state = {"ts": None, "fire": None, "confidence": None, "reason": None, "by": "not run yet"}
relay = {"ts": 0.0, "ip": None, "cmds": []}  # the Pi relay: when it last posted, from where, commands waiting for it
RELAY_STALE_S = 10


def log(kind, msg):
    db.log(kind, msg)


bridge = SerialBridge(config.SERIAL_PORT, config.SERIAL_BAUD, lambda m: on_uno(m), log)
cam = Camera(config.CAMERA_INDEX, log)


# ---------- core processing ----------

def raise_alert(source, kind, severity, message, dedupe_s=60):
    if db.add_alert(source, kind, severity, message, dedupe_s):
        log("alert", f"[{severity}] {source}: {message}")
        sync_alert_outputs()
        if severity in ("high", "critical") and report.telegram_on():
            text = f"🚨 *forest-i alert* ({severity})\n{message}\nPlease go and check."
            threading.Thread(target=telegram, args=(text, "alert"), daemon=True).start()


def telegram(text, what):
    try:
        report.send_telegram(text)
        log("telegram", f"{what} sent on Telegram")
    except Exception as e:
        log("telegram", f"{what} NOT sent: {e}")


def suspect(source, kind, severity, message):
    """A rule fired. With AI on, the AI decides if it is really fire related. With AI off it is an alert at once."""
    if not config.AI_URL:
        return raise_alert(source, kind, severity, message)
    now = time.time()
    if now - last_suspect.get((source, kind), 0) < 60:
        return
    last_suspect[(source, kind)] = now
    suspects.put((source, kind, severity, message))


def ai_decide(batch):
    """Ask the AI about the latest data (and the rule hits in batch). Raise, or skip, the alerts it decides on."""
    facts = {"time": time.strftime("%Y-%m-%d %H:%M"), "sensors": get_sensors(),
             "camera": {"working": cam.ok, "flame_coloured_pct": round(cam.flame_frac * 100, 1)},
             "rule_hits": [m for *_, m in batch]}
    try:
        v = ai.fire_check(facts, cam.jpeg if cam.ok else None)
    except Exception as e:
        if not ai_state["by"].startswith("rules"):  # log once, not every check
            log("ai", f"AI fire check unavailable ({e}), the rules decide until it is back")
        ai_state.update(ts=time.time(), fire=None, confidence=None, reason=None, by=f"rules (AI unavailable: {e})")
        for s in batch:  # safety first: without the AI every rule hit is an alert
            raise_alert(*s)
        return
    if ai_state["by"].startswith("rules"):
        log("ai", f"AI fire check working ({config.AI_MODEL})")
    ai_state.update(ts=time.time(), by=f"AI ({config.AI_MODEL})", **v)
    short = f"AI {v['confidence']}% sure: {v['reason']}"
    if v["fire"]:
        for source, kind, severity, msg in batch:
            raise_alert(source, kind, severity, f"{msg}. {short}")
        if not batch:
            sev = "critical" if v["confidence"] >= 80 else "high"
            raise_alert("AI", "ai_fire", sev, f"Possible fire at the station. {short}")
    else:
        for _, kind, _, msg in batch:
            log("ai", f"No alert for {kind}, AI says not fire. {short}")


def ai_watch():
    while True:
        try:
            batch = [suspects.get(timeout=config.AI_CHECK_S)]
        except queue.Empty:
            batch = []
        while not suspects.empty():
            batch.append(suspects.get_nowait())
        ai_decide(batch)


def auto_report():
    """Every FI_REPORT_EVERY_MIN minutes: write the situation report and send it on Telegram."""
    while True:
        time.sleep(config.REPORT_EVERY_MIN * 60)
        try:
            text = make_report()["text"]
        except Exception as e:
            log("report", f"automatic report failed: {e}")
            continue
        telegram(text, "automatic report")


def relay_live():
    return time.time() - relay["ts"] < RELAY_STALE_S


def send_uno(cmd):
    """To the Uno on USB, or else to the Uno on the Pi (the relay picks it up with its next post)."""
    if bridge.send(cmd):
        return True
    if relay_live():
        relay["cmds"] = (relay["cmds"] + [cmd])[-10:]
        return True
    return False


def sync_alert_outputs():
    """Turn the Uno alert lights and buzzer on while any alert is open."""
    global alert_output_on
    on = db.open_alert_count() > 0
    if on != alert_output_on:
        alert_output_on = on
        send_uno(f"ALERT {int(on)}")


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
    if data.get("gas_anomaly"):
        suspect(device_id, "gas", "high",
                    f"MQ-2 reading {data['gas_raw']} is {data['gas_rise_pct']}% above baseline "
                    f"{data['gas_baseline']} (z={data['gas_z']}), possible smoke, verify on camera")
    t = data.get("temperature")
    if t is not None and t >= config.TEMP_HIGH_C:
        suspect(device_id, "temp", "medium", f"Temperature {t:.1f}°C ≥ {config.TEMP_HIGH_C}°C")
    h = data.get("humidity")
    if h is not None and h <= config.HUMIDITY_LOW:
        raise_alert(device_id, "humidity", "low", f"Humidity {h:.0f}% ≤ {config.HUMIDITY_LOW}%, dry conditions")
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
        data = {"temperature": msg.get("t"), "humidity": msg.get("h"), "light_raw": msg.get("ldr")}
        if gas is not None and (msg.get("gas_ok", 1) == 0 or gas == 0):
            # jumping around = loose wire; stuck at 0 = no power or AO off. Neither is smoke, so skip the smoke check.
            why = "is jumping around" if gas else "reads 0 (no power or AO wire off)"
            data["gas_wiring_fault"] = True
            raise_alert(dev, "sensor", "low", f"MQ-2 signal on A3 {why}. Check the MQ-2 wires (AO to A3, VCC to 5V, GND).",
                        dedupe_s=600)
        elif gas is not None:
            # MQ-2 on Uno A3: 10-bit reading of a 0-5 V signal
            data.update(gas_raw=gas, gas_voltage=round(gas * 5 / 1023, 3))
        process(dev, "live", data)


def command(cmd, by="dashboard"):
    if not valid(cmd):
        raise HTTPException(400, f"Command not allowed: {cmd}")
    sent = send_uno(cmd)
    note = "sent to Uno" if sent else "NOT sent, Uno offline"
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
            suspect("CAMERA", "flame_colour", "medium",
                        f"{cam.flame_frac * 100:.1f}% of camera frame is flame-coloured, check the live view")
        time.sleep(5)


def startup():
    db.conn()
    log("system", f"forest-i started (serial={config.SERIAL_PORT})")
    bridge.start()
    cam.start()
    public_data.start_refresher(log)
    threading.Thread(target=watchdog, daemon=True).start()
    if config.AI_URL:
        threading.Thread(target=ai_watch, daemon=True).start()
        log("ai", f"AI fire check on: {config.AI_MODEL} every {config.AI_CHECK_S} s and on every rule hit")
    else:
        log("ai", "AI off (FI_AI_URL empty), the rules decide every alert")
    if config.REPORT_EVERY_MIN > 0 and report.telegram_on():
        threading.Thread(target=auto_report, daemon=True).start()
        log("telegram", f"automatic report every {config.REPORT_EVERY_MIN:g} min")
    else:
        log("telegram", "automatic reports off (set FI_TELEGRAM_TOKEN and FI_TELEGRAM_CHAT_ID)")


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
    out = risk.score_trials(windows, db.alert_times(["gas", "flame_colour", "ai_fire"], since))
    out.update(running=open_start is not None, since=since if windows else None)
    return out


@app.get("/api/status")
def status():
    now = time.time()
    s = db.stats(now - 600)
    for row in s:  # devices send every 2 s, so this is how many we expected
        span = max(row["last"] - row["first"], 1)
        row["delivery_pct"] = round(min(100, 100 * row["n"] / (span / 2 + 1)), 1)
    return {"uptime_s": int(now - STARTED),
            "serial": {"connected": bridge.connected or relay_live(),
                       "port": bridge.port or (f"via Pi relay {relay['ip']}" if relay_live() else None)},
            "camera": {"ok": cam.ok, "error": cam.error, "flame_frac": round(cam.flame_frac, 4)},
            "ai": ai_state, "telegram_auto": report.telegram_on() and config.REPORT_EVERY_MIN > 0,
            "open_alerts": db.open_alert_count(), "devices_10min": s, "pilot": config.PILOT}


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
    facts = report.gather(get_risk(), get_sensors(), get_alerts(), public_data.hotspots(), ai_state)
    text, by = report.ai_report(facts)
    log("report", f"situation report written by {by}")
    return {"text": text, "by": by, "whatsapp_url": report.whatsapp_link(text), "facts": facts}


# ---------- Pi relay: the Uno and webcam sit on the Pi, this server runs on the laptop ----------

def relay_seen(request):
    if not relay_live():
        log("relay", f"Pi relay connected from {request.client.host}")
        relay["cmds"] = [f"ALERT {int(db.open_alert_count() > 0)}"]  # bring the Uno lights in step after a gap
    relay.update(ts=time.time(), ip=request.client.host)


@app.post("/api/relay/uno")
def relay_uno(msg: dict, request: Request):
    """One JSON line from the Uno, forwarded by the Pi. Answers with the commands waiting for the Uno."""
    # this came over the network, not USB, so check it like /api/sensor does
    if len(msg) > 20 or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", str(msg.get("dev", "UNO_PANEL"))):
        raise HTTPException(400, "bad Uno message")
    if any(k in msg and not isinstance(msg[k], (int, float)) for k in ("t", "h", "ldr", "gas", "gas_ok")):
        raise HTTPException(400, "Uno readings must be numbers")
    if "evt" in msg and not re.fullmatch(r"[a-z0-9_]{1,16}", str(msg["evt"])):
        raise HTTPException(400, "bad event name")
    relay_seen(request)
    on_uno(msg)
    cmds, relay["cmds"] = [c for c in relay["cmds"] if valid(c)], []
    return {"cmds": cmds}


@app.post("/api/relay/camera")
async def relay_camera(request: Request):
    """One JPEG frame from the Pi's webcam."""
    body = await request.body()
    if not body.startswith(b"\xff\xd8") or len(body) > 2_000_000:
        raise HTTPException(400, "send one JPEG under 2 MB")
    relay_seen(request)
    cam.push(body)
    return {"ok": True}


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
