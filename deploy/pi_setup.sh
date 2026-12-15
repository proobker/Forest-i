#!/bin/bash
# Set up forest-i on a Raspberry Pi. Run from the project folder:  bash deploy/pi_setup.sh
# Safe to run again: it skips what is already done.
# The Uno is only flashed when you ask for it:  FLASH_UNO=1 bash deploy/pi_setup.sh
# Server on a laptop instead (the Pi only forwards the Uno and webcam):
#   RELAY_TO=http://<laptop-ip>:8000 bash deploy/pi_setup.sh
# Settings for the server go in forest-i.env (see README), e.g. FI_SERIAL_PORT=none
set -e
cd "$(dirname "$0")/.."
DIR=$(pwd)

echo "== system packages"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-opencv python3-serial python3-pip python3-venv curl

echo "== python packages"
# use the apt OpenCV and pyserial inside the venv
[ -d .venv ] || python3 -m venv --system-site-packages .venv
.venv/bin/pip install -q fastapi uvicorn

echo "== serial port access"
sudo usermod -aG dialout,video "$USER"

if [ "$FLASH_UNO" = "1" ]; then
echo "== arduino-cli"
if ! command -v arduino-cli >/dev/null && [ ! -x "$HOME/bin/arduino-cli" ]; then
  mkdir -p "$HOME/bin"
  curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh | BINDIR="$HOME/bin" sh
fi
export PATH="$HOME/bin:$PATH"
arduino-cli core update-index >/dev/null
arduino-cli core list | grep -q arduino:avr || arduino-cli core install arduino:avr
arduino-cli lib list | grep -q "DHT sensor library" || arduino-cli lib install "DHT sensor library" "Adafruit Unified Sensor"

echo "== flash the Uno"
PORT=$(ls /dev/ttyACM* /dev/ttyUSB* 2>/dev/null | head -1 || true)
if [ -n "$PORT" ]; then
  sudo systemctl stop forest-i 2>/dev/null || true   # free the port
  arduino-cli compile -b arduino:avr:uno firmware/uno_control_panel
  arduino-cli upload -b arduino:avr:uno -p "$PORT" firmware/uno_control_panel
else
  echo "No Uno found on USB, skipping flash"
fi
fi

[ -f forest-i.env ] || echo "FI_SERIAL_PORT=auto" > forest-i.env

if [ -n "$RELAY_TO" ]; then
# the server runs on a laptop: only forward the Uno and webcam to it
echo "== relay to $RELAY_TO"
sed -i '/^FI_SERVER=/d' forest-i.env
echo "FI_SERVER=$RELAY_TO" >> forest-i.env
sudo systemctl disable --now forest-i 2>/dev/null || true   # it would hold the Uno's serial port
sudo tee /etc/systemd/system/forest-i-relay.service >/dev/null <<UNIT
[Unit]
Description=forest-i relay (Uno + webcam to the laptop server)
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/forest-i.env
ExecStart=$DIR/.venv/bin/python deploy/pi_relay.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now forest-i-relay
sudo systemctl restart forest-i-relay
sleep 3
journalctl -u forest-i-relay -n 5 --no-pager
exit 0
fi

echo "== start on boot"
sudo tee /etc/systemd/system/forest-i.service >/dev/null <<EOF
[Unit]
Description=forest-i gateway
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$DIR/backend
EnvironmentFile=-$DIR/forest-i.env
ExecStart=$DIR/.venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now forest-i
sudo systemctl restart forest-i
sleep 3
systemctl --no-pager status forest-i | head -5
echo "Dashboard: http://$(hostname -I | awk '{print $1}'):8000"
