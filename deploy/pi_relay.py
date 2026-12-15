"""Pi relay: the Uno and the webcam are plugged into the Pi, the forest-i server runs on a laptop.

Reads the Uno's JSON lines and posts each one to the laptop; the laptop answers with commands
for the Uno (alert lights, buzzer). Also posts a webcam frame twice a second.

Run on the Pi:  FI_SERVER=http://192.168.1.64:8000 python3 deploy/pi_relay.py
Settings come from the environment (the systemd service reads forest-i.env).
"""
import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from serial_bridge import SerialBridge  # noqa: E402

SERVER = os.environ.get("FI_SERVER", "http://192.168.1.64:8000").rstrip("/")
CAMERA = int(os.environ.get("FI_CAMERA", "0"))
_last_log = {}


def log(kind, msg):
    # same message at most once a minute, so a laptop that is off doesn't flood the journal
    if time.time() - _last_log.get(msg, 0) > 60:
        _last_log[msg] = time.time()
        print(f"[{kind}] {msg}", flush=True)


def post(path, data, content_type):
    req = urllib.request.Request(SERVER + path, data, {"Content-Type": content_type})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read() or b"{}")


def on_uno(msg):
    try:
        cmds = post("/api/relay/uno", json.dumps(msg).encode(), "application/json").get("cmds", [])
    except Exception as e:
        log("relay", f"laptop not reachable at {SERVER}: {e}")
        return
    for c in cmds:
        try:
            bridge.send(c)
        except ValueError:
            log("relay", f"ignored command {c!r}")


def camera_loop():
    try:
        import cv2
    except ImportError:
        log("camera", "OpenCV not installed (sudo apt install python3-opencv), no camera")
        return
    while True:
        cap = cv2.VideoCapture(CAMERA)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # we only take 2 frames a second, so don't send old ones
        if not cap.isOpened():
            log("camera", f"No webcam at index {CAMERA}, still looking")
            time.sleep(5)
            continue
        log("camera", f"Webcam {CAMERA} connected")
        while True:
            ok, frame = cap.read()
            if not ok:
                log("camera", "Webcam stopped sending, reconnecting")
                break
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if ok:
                try:
                    post("/api/relay/camera", buf.tobytes(), "image/jpeg")
                except Exception as e:
                    log("relay", f"laptop not reachable at {SERVER}: {e}")
                    time.sleep(2)
            time.sleep(0.5)
        cap.release()
        time.sleep(2)


bridge = SerialBridge(os.environ.get("FI_SERIAL_PORT", "auto"), 115200, on_uno, log)

if __name__ == "__main__":
    log("relay", f"forest-i relay sending to {SERVER}")
    bridge.start()
    if CAMERA >= 0:
        threading.Thread(target=camera_loop, daemon=True).start()
    while True:
        time.sleep(3600)
