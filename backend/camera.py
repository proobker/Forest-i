"""USB webcam via OpenCV: one capture thread, latest JPEG shared with every viewer.

Also computes a crude "flame-coloured pixel" fraction per frame. shortcut: colour heuristic only,
easily fooled by orange objects/lighting; replace with a trained detector once labelled frames exist.
"""
import threading
import time

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None


class Camera:
    def __init__(self, index):
        self.index, self.jpeg, self.ts, self.flame_frac = index, None, 0.0, 0.0
        self.error = None if cv2 else "OpenCV not installed (sudo apt install python3-opencv)"

    @property
    def ok(self):
        return self.jpeg is not None and time.time() - self.ts < 5

    def start(self):
        if cv2 is None or self.index < 0:
            return
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            cap = cv2.VideoCapture(self.index)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            if not cap.isOpened():
                self.error = f"No webcam at index {self.index}"
                time.sleep(5)
                continue
            self.error = None
            n = 0
            while True:
                ok, frame = cap.read()
                if not ok:
                    self.error = "Webcam read failed"
                    break
                n += 1
                if n % 5 == 0:
                    self.flame_frac = flame_fraction(frame)
                ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                if ok:
                    self.jpeg, self.ts = buf.tobytes(), time.time()
                time.sleep(0.08)  # ~12 fps is plenty and keeps a Pi 3 cool
            cap.release()
            time.sleep(2)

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
