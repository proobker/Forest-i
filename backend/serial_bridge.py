"""Talks to the Arduino Uno over USB serial.

The Uno sends one JSON line at a time, for example
  {"dev":"UNO_PANEL","t":24.1,"h":55,"ldr":612,"gas":310,"gas_ok":1}
or a button event like {"evt":"sw1"}.
We send back short text commands (see COMMANDS).
"""
import json
import re
import threading
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # still works without pyserial, just no Uno
    serial = None

# only these commands are ever sent to the board
COMMANDS = {
    "ALERT": re.compile(r"^ALERT [01]$"),
    "BUZZ": re.compile(r"^BUZZ (\d{1,4})$"),     # ms
    "RGB": re.compile(r"^RGB [RGBYO]$"),         # red/green/blue/yellow/off
    "PING": re.compile(r"^PING$"),
}
ARDUINO_VIDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}  # Arduino and common clone USB chips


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
        if serial is None:
            self.log("serial", "pyserial not installed, no Uno (pip install pyserial)")
            return
        if self.port_cfg == "none":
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
        told = False
        while True:
            port = self._find_port()
            if not port:
                if not told:  # say it once, then keep looking quietly
                    seen = ", ".join(f"{p.device} ({p.description})" for p in list_ports.comports()) or "none"
                    self.log("serial", f"No Uno on USB yet, still looking. Serial ports seen: {seen}")
                    told = True
                time.sleep(3)
                continue
            told = False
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
            except Exception as e:  # unplugged etc, try again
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
