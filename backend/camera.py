"""USB webcam using OpenCV. One thread grabs frames and every viewer gets the latest one.

We also check how much of the picture is flame coloured. This is only a colour check and
orange things can fool it. A trained model would be better once we have labelled photos.
"""
import threading
import time

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None


class Camera:
    def __init__(self, index, log=lambda kind, msg: None):
        self.index, self.jpeg, self.ts, self.flame_frac, self.log = index, None, 0.0, 0.0, log
        self.error = None if cv2 else "OpenCV not installed (Pi: sudo apt install python3-opencv, PC: pip install opencv-python-headless)"

    @property
    def ok(self):
        return self.jpeg is not None and time.time() - self.ts < 5

    def start(self):
        if self.index < 0:
            return
        if cv2 is None:
            self.log("camera", self.error)
            return
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            cap = cv2.VideoCapture(self.index)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            if not cap.isOpened():
                if self.error is None:  # say it once, then keep looking quietly
                    self.log("camera", f"No webcam at index {self.index}, still looking (FI_CAMERA picks another)")
                self.error = f"No webcam at index {self.index}"
                time.sleep(5)
                continue
            self.error = None
            self.log("camera", f"Webcam {self.index} connected")
            n = 0
            while True:
                ok, frame = cap.read()
                if not ok:
                    self.error = "Webcam read failed"
                    self.log("camera", "Webcam stopped sending, reconnecting")
                    break
                n += 1
                if n % 5 == 0:
                    self.flame_frac = flame_fraction(frame)
                ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                if ok:
                    self.jpeg, self.ts = buf.tobytes(), time.time()
                time.sleep(0.08)  # about 12 fps, enough and easy on the Pi 3
            cap.release()
            time.sleep(2)

    def push(self, jpeg):
        """A frame from somewhere else (the Pi relay) instead of a local webcam."""
        self.jpeg, self.ts, self.error = jpeg, time.time(), None
        if cv2 is not None:
            frame = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            if frame is not None:
                self.flame_frac = flame_fraction(frame)

    def mjpeg(self):
        last = 0.0
        while True:
            if self.jpeg and self.ts != last:
                last = self.ts
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + self.jpeg + b"\r\n"
            time.sleep(0.08)


def flame_fraction(frame):
    hsv = cv2.cvtColor(cv2.resize(frame, (160, 120)), cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([0, 120, 200]), np.array([35, 255, 255]))
    return float(np.count_nonzero(mask)) / mask.size
