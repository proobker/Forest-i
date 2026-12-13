# forest-i

Forest watch for Nepal. forest-i puts three things on one map:

- **Satellite view**: Sentinel-2 before/after images of a pilot forest, with places where vegetation may have been lost or burned.
- **Fire hotspots**: NASA FIRMS VIIRS heat signals for Nepal from the last 7 days, plus a fire-weather risk score from Open-Meteo.
- **Local node**: an ESP32 with an MQ-2 gas sensor, an Arduino Uno with a sensor shield, a USB webcam and a small sprinkler pump, all connected to a Raspberry Pi.

Every alert means **"go and check"**, not "fire confirmed". forest-i is meant to support Nepal's existing fire monitoring, not replace it.

```
 Sentinel-2 · NASA FIRMS · Open-Meteo
                 │
                 ▼
          Raspberry Pi 3  ── FastAPI + SQLite + webcam + dashboard
           ▲          ▲
   Wi-Fi   │          │  USB serial
           │          │
  ESP32 + MQ-2     Arduino Uno + 9-in-1 shield ── MOSFET driver ── pump
```

## What is in the repo

| Folder | What it does |
|---|---|
| `backend/` | FastAPI server for the Pi: takes in sensor data, raises alerts, talks to the Uno, streams the webcam, fetches FIRMS and weather |
| `frontend/` | The dashboard (plain HTML/CSS/JS + Leaflet, no build step) |
| `analysis/satellite_change.py` | Sentinel-2 NDVI and dNBR change check. Run on a laptop, the results go into `frontend/data/` |
| `firmware/esp32_sensor_node/` | ESP32 sketch: reads the MQ-2 and posts JSON to the Pi every 2 s |
| `firmware/uno_control_panel/` | Uno sketch: DHT11, LM35, LDR, buttons, LEDs, buzzer, pump driver pin |
| `tests/` | Tests for the risk score, gas spike check and smoke-test scoring |

## Quick start (laptop)

```bash
pip install -r requirements.txt
cd backend
uvicorn main:app --port 8000
```

Open http://localhost:8000. Everything on the dashboard is real data: NASA hotspots, Open-Meteo weather, Sentinel-2 results
and the readings from the Uno if it is plugged in. With no Uno the sensor card simply stays empty.

## Raspberry Pi setup

Use **Raspberry Pi OS 64-bit** (the Pi 3 supports it). FastAPI needs pydantic-core, which has ready-made wheels for 64-bit ARM but may try to compile with Rust on the 32-bit OS.

```bash
sudo apt update
sudo apt install -y python3-opencv python3-pip
pip3 install -r requirements.txt
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000
```

Check the webcam with `lsusb` and `ls /dev/video*`. If it keeps dropping out, use a powered USB hub.

To start on boot, copy `deploy/forest-i.service` to `/etc/systemd/system/` and run
`sudo systemctl enable --now forest-i`.

### Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `FI_NODE_LAT` / `FI_NODE_LON` | pilot centre | Where the sensor node really is, for the map |
| `FI_AI_URL` / `FI_AI_MODEL` / `FI_AI_KEY` | Pollinations, no key | Free AI that writes the situation report |
| `FI_WHATSAPP_TO` | empty | Number the report goes to, e.g. `9779812345678` |
| `FI_SERIAL_PORT` | `auto` | Uno port, e.g. `/dev/ttyACM0`. `none` turns it off |
| `FI_CAMERA` | `0` | Webcam index. `-1` turns it off |
| `FI_FIRMS_MAP_KEY` | empty | Free FIRMS key, only needed for older hotspot dates |
| `FI_TEMP_HIGH` | `45` | Temperature alert (°C) |
| `FI_HUMIDITY_LOW` | `20` | Low humidity alert (%) |
| `FI_AUTO_PUMP` | `0` | `1` = run the pump for 3 s on a gas alert. Off by default |
| `FI_PILOT_NAME`, `FI_PILOT_LAT`, `FI_PILOT_LON`, `FI_PILOT_BBOX` | Chure foothills | Pilot area |

## Firmware

Both sketches build with `arduino-cli` (Uno needs the Adafruit "DHT sensor library").

```bash
arduino-cli compile -b arduino:avr:uno firmware/uno_control_panel
arduino-cli compile -b esp32:esp32:esp32 firmware/esp32_sensor_node
```

For the ESP32, copy `secrets.example.h` to `secrets.h` and fill in the Wi-Fi name, password and the Pi's address. `secrets.h` is not committed.

**Wiring safety**

- MQ-2 AO can reach 5 V. Use the 10 kΩ / 20 kΩ divider into GPIO34. Never put 5 V on an ESP32 pin.
- Uno D7 goes to a logic-level MOSFET or relay **driver**, never straight to the pump. Use a separate supply for the pump, a flyback diode, a fuse, and a common ground.
- The pump only runs when someone presses the button, for at most 10 s, and it always switches off by itself (checked on the Pi and on the Uno).

### Serial commands (Pi → Uno)

`ALERT 0|1`, `PUMP <ms>`, `STOP`, `BUZZ <ms>`, `RGB R|G|B|Y|O`, `PING`. The Pi only sends commands that match this list.

SW1 on the shield acknowledges alerts. SW2 is a "fire seen on site" report from a person.

## Satellite analysis

```bash
pip install numpy pillow rasterio pystac-client planetary-computer
python analysis/satellite_change.py
```

It uses free Sentinel-2 L2A images and the ESA WorldCover tree map from Microsoft Planetary Computer (no account). Two cases:

1. **Vegetation change** (Nov 2019 vs Nov 2025): tree-cover pixels where NDVI dropped by 0.2 or more. Both images are from the same season so normal leaf changes matter less.
2. **Burn indicator** (Feb vs Apr 2021, a record fire year): pixels with dNBR of 0.27 or more (USGS moderate-low burn level) after removing the forest-wide median change (spring leaf fall), and with a low NBR afterwards (≤ 0.1).

Results for the default pilot area (Chure foothills, Makwanpur–Chitwan, about 36,000 ha of tree cover):

| Case | Images | Flagged |
|---|---|---|
| Vegetation change | 2019-11-12 → 2025-10-16 | 22.6 ha in 42 patches |
| Burn indicator | 2021-02-04 → 2021-04-20 | 1,347 ha in 856 patches (seasonal offset 0.13 removed) |

Downloads are cached in `analysis/cache/`. Run one case with `python analysis/satellite_change.py burn_2021`.

Clouds and shadows are removed with the Sentinel-2 scene classification band. Small patches under about 0.3 ha are dropped.

## How alerts work

| Alert | Rule |
|---|---|
| Gas | The Pi learns a running average of the MQ-2 reading. A reading with z ≥ 4 **and** at least 25% above the average is flagged. The first minute is warm-up. The average is not updated during a spike |
| Temperature / humidity | Fixed limits (see settings) |
| Camera | More than 4% of the frame is flame coloured (rough colour check) |
| Offline | No data from a device for 60 s |
| Field report | Someone pressed SW2 |

The **fire-weather risk** score (0–100) adds up points from the Angström index, days without rain, wind and FIRMS hotspots within 30 km. The dashboard shows every factor and why it scored.

## Measuring how well it works

Use **Start test / End test** in the control panel around each controlled smoke test. The System health card then shows:

- tests detected and missed
- alert delay (mean and max)
- false alerts since the first test
- message delivery % for each device

We do not claim an accuracy number. There is no labelled test set yet.

## Presentation script (5 minutes)

1. Open the dashboard. Point out the pilot area, the Nepal hotspot layer and the fire-weather risk card with its reasons.
2. Turn on **Before / after swipe** and drag the line across the pilot area. Click a red patch to show its area and dates.
3. Switch the analysis to **Burn indicator, spring 2021** and turn on **Possible burn scars**.
4. Show the live sensor card and the webcam view of the tabletop forest.
5. Press **Start test**, bring a smouldering incense stick near the MQ-2. The alert appears, the Uno LED turns red and the buzzer beeps.
6. Look at the camera, then press **SW1** on the shield to acknowledge. Press **End test**.
7. Press **Run pump** for 3 s to show the sprinkler.
8. Open System health: delivery %, alert delay, false alerts.
9. Press **नेपाली** to show the Nepali labels for community users.

## Limits

- NDVI drops can be harvest, landslides, river changes or clouds that were missed. They need checking.
- A FIRMS hotspot is a heat signal, not a confirmed fire. Satellites miss fires under cloud or between passes.
- The MQ-2 is not calibrated and reacts to many gases. Its values are ADC counts and volts, not ppm.
- The camera check only looks at colour.
- The pump is a small tabletop pump, not a firefighting system.

## Data sources

- Copernicus Sentinel-2 L2A, via Microsoft Planetary Computer
- ESA WorldCover 2021 v200
- NASA FIRMS VIIRS 375 m NRT (S-NPP, NOAA-20, NOAA-21)
- Open-Meteo forecast API
- geoBoundaries Nepal ADM0 / ADM2
- Basemaps: Esri World Imagery, OpenTopoMap, OpenStreetMap
