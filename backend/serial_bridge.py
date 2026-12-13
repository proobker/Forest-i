"""USB serial link to the Arduino Uno control panel.

Uno -> Pi: one JSON object per line, e.g. {"dev":"UNO_PANEL","t":24.1,"h":55,"lm35":25.3,"ldr":612,"sw1":0,"sw2":0}
           or events {"evt":"sw1"} / {"evt":"pump_off"}.
Pi -> Uno: plain text commands, see COMMANDS.
"""
import json
import re
import threading
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # backend still runs without pyserial (simulator / ESP32 only)
    serial = None

# Whitelist: only these command shapes are ever written to the board.
COMMANDS = {
    "ALERT": re.compile(r"^ALERT [01]$"),
    "PUMP": re.compile(r"^PUMP (\d{1,5})$"),     # run ms; firmware caps at 10000
    "STOP": re.compile(r"^STOP$"),
    "BUZZ": re.compile(r"^BUZZ (\d{1,4})$"),     # ms
    "RGB": re.compile(r"^RGB [RGBYO]$"),         # red/green/blue/yellow/off
    "PING": re.compile(r"^PING$"),
}
ARDUINO_VIDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}  # Arduino, clones CH340, FTDI, CP210x


def valid(cmd):
    return any(p.match(cmd) for p in COMMANDS.values())


class SerialBridge:
    def __init__(self, port, baud, on_message, log):
        self.port_cfg, self.baud, self.on_message, self.log = port, baud, on_message, log
        self.ser, self.port, self.last_rx = None, None, 0.0
        self._wlock = threading.Lock()

    @property
    def connected(self):
        return self.ser is not None and self.ser.is_open

    def start(self):
        if serial is None or self.port_cfg == "none":
            return
        threading.Thread(target=self._loop, daemon=True).start()

    def _find_port(self):
        if self.port_cfg != "auto":
            return self.port_cfg
        for p in list_ports.comports():
            if p.vid in ARDUINO_VIDS:
                return p.device
        return None

    def _loop(self):
        while True:
            port = self._find_port()
            if not port:
                time.sleep(3)
                continue
            try:
                self.ser = serial.Serial(port, self.baud, timeout=1)
                self.port = port
                self.log("serial", f"Connected to Uno on {port}")
                while True:
                    line = self.ser.readline().decode("utf-8", "replace").strip()
                    if not line.startswith("{"):
                        continue
                    try:
                        msg = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    self.last_rx = time.time()
                    self.on_message(msg)
            except Exception as e:  # unplugged, permission, etc. — keep retrying
                if self.ser is not None:
                    self.log("serial", f"Uno link lost: {e}")
                try:
                    self.ser and self.ser.close()
                except Exception:
                    pass
                self.ser = None
                time.sleep(3)

    def send(self, cmd):
        if not valid(cmd):
            raise ValueError(f"rejected command {cmd!r}")
        if not self.connected:
            return False
        with self._wlock:
            self.ser.write((cmd + "\n").encode())
        return True
