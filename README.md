<div align="center">

# 🌲 forest-i

### Nepal forest watch: satellites, fire hotspots and a live sensor node on one map

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Leaflet](https://img.shields.io/badge/Leaflet-map-199900?logo=leaflet&logoColor=white)
![Raspberry Pi](https://img.shields.io/badge/Raspberry%20Pi%203-gateway-A22846?logo=raspberrypi&logoColor=white)
![Arduino](https://img.shields.io/badge/Arduino%20Uno-sensors-00878F?logo=arduino&logoColor=white)
![Sentinel-2](https://img.shields.io/badge/Sentinel--2-satellite-0B3D91)
![NASA FIRMS](https://img.shields.io/badge/NASA%20FIRMS-hotspots-E03C31?logo=nasa&logoColor=white)
![Tests](https://img.shields.io/badge/tests-17%20passing-brightgreen)

**[Problem](#-the-problem)** · **[Solution](#-our-solution)** · **[Screenshots](#-screenshots)** · **[Dashboard guide](#-dashboard-guide)** · **[How it works](#%EF%B8%8F-how-it-works)** · **[Setup](#-setup)** · **[Hardware](#-hardware)** · **[Limits](#%EF%B8%8F-honest-limits)**

![forest-i dashboard](docs/screenshots/dashboard.jpg)

</div>

---

## 🔥 The problem

Every spring (February to May) Nepal's forests burn. The Chure hills and the Terai are hit hardest: the air is dry, leaves cover the ground and most fires are started by people. **2021 was a record fire season**, and smoke from it filled the Kathmandu valley.

The data to see this coming already exists, but it is scattered:

| What exists | Why it isn't enough on its own |
|---|---|
| 🛰️ **NASA FIRMS hotspots** | Points on a global map with no local context. Cloud and timing mean fires get missed |
| 🌍 **Sentinel-2 images** | Free, but raw. Someone has to process them to see burn scars or forest loss |
| 🌦️ **Weather forecasts** | Give temperature and humidity, not "is fire risk going up in *my* forest this week?" |
| 👥 **Community forest users** | First on the ground, but with no easy way to report or get a warning |

A ranger or community forest group has no single place that answers: **Is risk going up? Is anything burning near us? What changed in our forest? What should we do today?**

## 💡 Our solution

forest-i puts all of it on **one map**, explains every number, and sends a plain-language report to the team's phone.

```mermaid
flowchart LR
    subgraph Space["🛰️ From space (free, public)"]
        S2[Sentinel-2<br/>before/after images]
        FIRMS[NASA FIRMS<br/>VIIRS hotspots]
    end
    subgraph Web["🌦️ Weather"]
        OM[Open-Meteo<br/>last 14 days + 3-day forecast]
    end
    subgraph Ground["📟 On the ground"]
        UNO[Arduino Uno shield<br/>DHT11 · light · MQ-2 gas<br/>buttons · LEDs · buzzer · pump]
        CAM[USB webcam]
    end
    PI[(Raspberry Pi 3<br/>FastAPI + SQLite)]
    DASH[🗺️ Web dashboard<br/>English / नेपाली]
    AI[🤖 Free AI<br/>Gemini]
    WA[📱 WhatsApp<br/>field team]

    S2 -->|NDVI / dNBR change| DASH
    FIRMS --> PI
    OM --> PI
    UNO -->|USB serial, every 2 s| PI
    CAM --> PI
    PI --> DASH
    PI -->|facts| AI -->|situation report| WA
    DASH -->|commands| PI -->|ALERT / BUZZ / PUMP| UNO
```

| | What forest-i does |
|---|---|
| 🛰️ **Sees change from space** | Sentinel-2 analysis flags possible forest loss (NDVI) and burn scars (dNBR) in a pilot forest, with a before/after swipe |
| 🔥 **Shows fires as they happen** | NASA FIRMS hotspots clipped to Nepal's real border, refreshed every 30 min, with a **time slider** to replay the week |
| 📊 **Explains the risk** | A 0–100 fire-weather score where every point has a reason. No black box |
| 🔮 **Predicts the next 3 days** | The same score run on the weather forecast for today + 3 days |
| 📟 **Watches the ground** | Live temperature, humidity, light and smoke readings and a webcam, with alerts on the shield's LEDs and buzzer |
| 🤖 **Writes the report** | A free AI model turns the data into a short WhatsApp report with actions and a Nepali summary |
| 🙋 **Lets people report** | SW2 on the shield sends "fire seen here". SW1 acknowledges alerts |
| 🇳🇵 **Speaks Nepali** | One click switches the labels to Nepali |
| 📏 **Measures itself** | Controlled smoke tests record alert delay, misses and false alerts. We don't claim accuracy we haven't measured |

> **Every alert means "go and check", not "fire confirmed".** forest-i is built to support Nepal's existing fire monitoring, not replace it.

## 📸 Screenshots

Every screenshot is from the running system: live NASA data, real Sentinel-2 results, real sensor readings. There is no demo mode.

<table>
<tr>
<td width="50%" valign="top">

**🗺️ Nepal overview.** 216 real VIIRS hotspots from the last 7 days, district borders, the pilot area (yellow box) and the sensor node (blue dot). The time slider at the bottom replays the week.

</td>
<td width="50%" valign="top">

**🔥 Burn scars, spring 2021.** Drag the swipe line to compare 4 Feb and 20 Apr 2021. Orange patches are candidate burn scars (dNBR ≥ 0.27). Click one to see its size.

</td>
</tr>
<tr>
<td><img src="docs/screenshots/dashboard.jpg" alt="Nepal overview with hotspots"></td>
<td><img src="docs/screenshots/burn-swipe.jpg" alt="Before/after swipe with burn scars"></td>
</tr>
<tr>
<td width="50%" valign="top">

**📊 Risk and AI report.** The score with every factor explained, and a Gemini-written report ready for WhatsApp.

</td>
<td width="50%" valign="top">

**📟 Live sensor node.** Uno shield readings every 2 s, the MQ-2 learning its clean-air baseline, and system health.

</td>
</tr>
<tr>
<td><img src="docs/screenshots/risk-report.png" alt="Risk card and AI report"></td>
<td><img src="docs/screenshots/sensors.png" alt="Sensor node and system health"></td>
</tr>
</table>

## 🧭 Dashboard guide

The screen has three parts: **layers and controls** on the left, the **map** in the middle and **statistics** on the right. Every ⓘ on the dashboard opens a short explanation. Click a heading below to open it.

<details>
<summary><b>🔝 Top bar</b></summary>

| Control | What it does |
|---|---|
| **Search** | Type a place ("Chitwan"), a district or `lat, lon`. The map flies there |
| **Alert count** (red) | Number of open alerts. Only shown when something needs attention |
| **Gateway online** | Green when the browser can reach the Raspberry Pi |
| **Open pilot area** | Zooms to the pilot forest (Chure foothills, Makwanpur–Chitwan) |
| **नेपाली / English** | Switches the labels |
| **?** | What the layers mean and their limits |

</details>

<details>
<summary><b>🗂️ Left panel: layers</b></summary>

| Control | What it shows | Data |
|---|---|---|
| **Basemap** | Satellite, topographic or street map under everything | Esri World Imagery, OpenTopoMap, OpenStreetMap |
| **Satellite analysis** | Which change study to show: *Vegetation change* (Nov 2019 → Oct 2025) or *Burn indicator* (Feb → Apr 2021) | Sentinel-2 L2A |
| 🔥 **Satellite hotspots** | Heat signals from the last 7 days. Colour = confidence (yellow low, orange nominal, red high). Size = fire radiative power. White ring = newest 6 h on the time slider | NASA FIRMS VIIRS 375 m |
| 🔥 **Risk search radius** | The 30 km circle used to count nearby hotspots for the risk score | – |
| 🔥 **Possible burn scars** | Pixels whose burn ratio changed a lot in the 2021 fire season | Sentinel-2 dNBR |
| 🌳 **Possible vegetation loss** | Tree pixels where greenness (NDVI) fell by 0.2 or more, same season both years | Sentinel-2 NDVI + ESA WorldCover |
| 🌳 **Change patch outlines** | Each change patch. Click one for its area (ha) and dates | – |
| 🌳 **Pilot area boundary** | The yellow dashed box that was analysed | – |
| 🖼️ **Before / After** | The true-colour Sentinel-2 image from each date | Sentinel-2 |
| 🖼️ **Before / after swipe** | Before on the left, after on the right. Drag the line in the middle | Sentinel-2 |
| ⛰️ **Nepal border / Districts** | Country outline and the 75 districts | geoBoundaries |
| 📟 **Sensor node** | Where the hardware is. Blue = normal, red = alert | Uno shield |

</details>

<details>
<summary><b>🎛️ Left panel: control panel</b></summary>

These buttons send commands to the Arduino Uno over USB. The Pi only sends commands from a fixed list.

| Button | What happens on the shield |
|---|---|
| **Alert on / Alert off** | Turns the alert pattern (red LED, blinking LED1, beeping) on or off |
| **Beep** | Short beep to check the buzzer |
| **LED test** | Turns the RGB LED blue |
| **Sprinkler pump → Run pump** | Runs the pump for 2, 3, 5 or 10 s after a confirm box. It always switches itself off. 10 s is the hard limit, on both the Pi and the Uno |
| **Stop** | Stops the pump right away |
| **Start test / End test** | Wrap a controlled smoke test (incense near the MQ-2). System health then shows alert delay, misses and false alerts |

</details>

<details>
<summary><b>🗺️ Map: time slider and legend</b></summary>

| Control | What it does |
|---|---|
| **Slider** | Pick any hour in the last 7 days (Nepal time). Only hotspots seen in the window before that time are shown |
| **Window** | How far back from the slider: 6 h, 24 h, 3 days or all |
| **▶ Play** | Plays through the week in 3-hour steps |
| **Now** | Jumps back to live |
| **Legend** | Changes with the layers that are on |

</details>

<details>
<summary><b>📊 Right panel: statistics cards</b></summary>

Every card has ⓘ (explain), ⬇ (download its data as JSON) and ⤢ (collapse).

| Card | What it shows | Refresh |
|---|---|---|
| 🚨 **Alerts** | Open and past alerts with time, source and severity. **Ack** marks one as seen, **Acknowledge all** clears them (same as SW1). **Share** copies a message in English and Nepali with a Google Maps link | 2 s |
| 🔥 **Fire-weather risk** | Score 0–100 and level, each factor with its points and reason, and rain over the last 14 days | On load |
| 🤖 **AI situation report** | **Write report**: risk now, today + 3-day forecast, hotspots, alerts, sensor problems, actions and a Nepali summary. **Send on WhatsApp** opens WhatsApp with it ready for the team's number | On click |
| 📟 **Local sensor node** | Temperature, humidity, light, MQ-2 gas (raw and volts), its learned baseline and a 10-minute gas chart. "Warming up" for the first 4 min, "CHECK A3 WIRE" if the gas wire is loose or off | 2 s |
| 📷 **Camera** | Live webcam from the Pi and how much of the frame is flame-coloured. Falls back to this device's camera if the Pi has none | Live |
| 🛰️ **Satellite change** | Dates, cloud %, area analysed, area flagged, patches and the seasonal offset removed | On change |
| 🔥 **Satellite hotspots** | Total in Nepal, how many the slider shows, how many within 30 km, the newest, and a 7-day bar chart | 60 s |
| 🩺 **System health** | Uptime, Uno link, camera, message delivery % per device, smoke test results | 2 s |
| 📜 **Activity** | Everything that happened: commands, button presses, data refreshes, reconnects | 2 s |

</details>

<details>
<summary><b>🔘 On the hardware</b></summary>

| Part | Meaning |
|---|---|
| **SW1** | "We've seen it": acknowledges all alerts |
| **SW2** | "Fire or smoke seen here": critical field report |
| **RGB LED** | Green = all fine, red = open alert |
| **LED1** blinking + **buzzer** | Open alert |
| **LED2** | Pump running |

</details>

## ⚙️ How it works

### From a puff of smoke to the field team's phone

```mermaid
sequenceDiagram
    participant MQ2 as MQ-2 (Uno A3)
    participant Uno as Arduino Uno
    participant Pi as Raspberry Pi
    participant UI as Dashboard
    participant Team as Field team
    MQ2->>Uno: voltage rises
    Uno->>Pi: {"gas": 410, "gas_ok": 1} every 2 s
    Pi->>Pi: z ≥ 4 and ≥ 25% above baseline?
    Pi->>UI: gas alert (high)
    Pi->>Uno: ALERT 1
    Uno->>Team: red LED + buzzer
    Team->>UI: check camera, Write report
    UI->>Team: WhatsApp report
    Team->>Uno: press SW1
    Uno->>Pi: {"evt":"sw1"}
    Pi->>Uno: ALERT 0
```

### Alert rules

| Alert | Rule |
|---|---|
| 💨 **Gas** | The Pi learns a running average of the MQ-2. A reading with z ≥ 4 **and** at least 25% above it is flagged. 4 min warm-up after each Uno start. The average is frozen during a spike |
| 🔌 **Gas wiring** | Reading jumps by 60+ counts within one sample (loose wire) or is stuck at 0 (no power). Smoke checks pause until it's fixed |
| 🌡️ **Temperature / humidity** | ≥ 45 °C or ≤ 20 % (configurable) |
| 📷 **Camera** | More than 4 % of the frame is flame-coloured |
| 📴 **Offline** | No data from a device for 60 s |
| 🙋 **Field report** | Someone pressed SW2 |

### Fire-weather risk (0–100)

| Factor | Points |
|---|---|
| Angström index `I = RH/20 + (27 − T)/10` | I < 2.0 → 45, < 2.5 → 30, < 4.0 → 12 |
| Days without ≥ 1 mm rain | 3 per day, up to 20 |
| Wind | 8 from 12 km/h, 15 from 25 km/h |
| FIRMS hotspots within 30 km (7 days) | 5 each, up to 20 |

**Low** < 25 ≤ **Moderate** < 50 ≤ **High** < 75 ≤ **Very high**. The 3-day prediction runs the same rules on the Open-Meteo daily forecast (max temperature, lowest humidity, max wind, rain). The AI only writes these numbers up; it doesn't make them.

### Satellite analysis results

Pilot area: Chure foothills, Makwanpur–Chitwan (about 36,000 ha of tree cover).

| Study | Images | Flagged |
|---|---|---|
| 🌳 Vegetation change (NDVI drop ≥ 0.2, same season) | 2019-11-12 → 2025-10-16 | **22.6 ha** in 42 patches |
| 🔥 Burn indicator (dNBR ≥ 0.27, NBR after ≤ 0.1) | 2021-02-04 → 2021-04-20 | **1,347 ha** (3.7 %) in 856 patches |

<details>
<summary>How the analysis avoids false alarms</summary>

- Only **tree pixels** (ESA WorldCover) are checked, so farms and rivers don't count.
- Clouds and shadows are removed with the Sentinel-2 scene classification band.
- Vegetation change compares the **same season** in both years.
- Spring leaf fall lowers the burn ratio everywhere, so we subtract the forest-wide median change (0.13) first. Without that step the burn result was 6,553 ha, mostly leaf fall.
- A burn also needs a **low burn ratio afterwards** (NBR ≤ 0.1).
- Patches under about 0.3 ha are dropped.

Run it yourself (free data from Microsoft Planetary Computer, no account):

```bash
pip install numpy pillow rasterio pystac-client planetary-computer
python analysis/satellite_change.py            # both studies
python analysis/satellite_change.py burn_2021  # just one
```

Downloads are cached in `analysis/cache/`.

</details>

## 🚀 Setup

<details open>
<summary><b>Laptop (dashboard only)</b></summary>

```bash
pip install -r requirements.txt
cd backend
uvicorn main:app --port 8000
```

Open http://localhost:8000. Hotspots, weather and satellite results are live. The sensor card stays empty until an Uno is plugged in.

</details>

<details>
<summary><b>Raspberry Pi (the real gateway)</b></summary>

Use **Raspberry Pi OS 64-bit** (FastAPI's pydantic-core has ready wheels for 64-bit ARM).

```bash
git clone https://github.com/proobker/Forest-i.git forest-i
cd forest-i
FLASH_UNO=1 bash deploy/pi_setup.sh   # leave out FLASH_UNO=1 to keep the Uno's current sketch
```

The script installs everything, adds the user to the `dialout` and `video` groups, optionally flashes the Uno, and starts the `forest-i` service on boot. Open `http://<pi-address>:8000` from any computer or phone on the same network.

```bash
sudo systemctl status forest-i      # is it running?
journalctl -u forest-i -f           # live log
sudo systemctl restart forest-i     # after changing forest-i.env
```

</details>

<details>
<summary><b>Settings (<code>forest-i.env</code> on the Pi, never committed)</b></summary>

| Variable | Default | Meaning |
|---|---|---|
| `FI_SERIAL_PORT` | `auto` | Uno port, e.g. `/dev/ttyACM0`. `none` turns it off |
| `FI_CAMERA` | `0` | Webcam index. `-1` turns it off |
| `FI_NODE_LAT` / `FI_NODE_LON` | pilot centre | Where the sensor node really is |
| `FI_AI_URL` | Pollinations (free, no key) | Any OpenAI-style chat API. Gemini: `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` |
| `FI_AI_MODEL` | `openai` | e.g. `gemini-flash-latest` |
| `FI_AI_KEY` | empty | API key if needed (Gemini keys are free at aistudio.google.com) |
| `FI_AI_EFFORT` | empty | `low` makes Gemini answer in about 25 s instead of thinking for minutes |
| `FI_WHATSAPP_TO` | empty | Number for reports, e.g. `9779812345678` |
| `FI_FIRMS_MAP_KEY` | empty | Free FIRMS key, only for hotspot dates older than 7 days |
| `FI_TEMP_HIGH` / `FI_HUMIDITY_LOW` | `45` / `20` | Alert limits |
| `FI_GAS_WARMUP_S` | `240` | MQ-2 warm-up time (seconds) |
| `FI_AUTO_PUMP` | `0` | `1` = run the pump for 3 s on a gas alert |
| `FI_PILOT_NAME`, `FI_PILOT_LAT`, `FI_PILOT_LON`, `FI_PILOT_BBOX` | Chure foothills | Pilot area |

</details>

<details>
<summary><b>API</b></summary>

| Method | Path | What |
|---|---|---|
| GET | `/api/status` | Uptime, Uno link, camera, delivery %, pilot and node location |
| GET | `/api/sensors` | Latest reading per device |
| GET | `/api/history?device_id=…&minutes=15` | Reading history |
| POST | `/api/sensor` | A device posts a reading (validated) |
| GET / POST | `/api/alerts`, `/api/alerts/ack` | List alerts; acknowledge one (`{"id": 3}`) or all (`{}`) |
| GET | `/api/events` | Activity log |
| POST | `/api/command` | `{"cmd": "BUZZ 400"}`, allowed commands only |
| POST / GET | `/api/trial`, `/api/trial/report` | Smoke test start/stop and results |
| GET | `/api/hotspots` | NASA FIRMS hotspots in Nepal |
| GET | `/api/risk` | Fire-weather score with factors |
| POST | `/api/report` | AI situation report + WhatsApp link |
| GET | `/api/camera.jpg`, `/api/camera.mjpg` | Webcam still / stream |

</details>

<details>
<summary><b>Tests</b></summary>

```bash
python -m pytest -q tests
```

17 tests: gas baseline, Angström index, risk score, dry days, distance, smoke-test scoring, Nepal border filter, keeping hotspots when a feed fails, and the API (input checks, gas alert + ack, command whitelist, pump cap, trial report, loose or unpowered MQ-2, hot and dry alerts, report forecast and WhatsApp link).

</details>

## 🔧 Hardware

| Part | Job |
|---|---|
| Raspberry Pi 3 B+ | Gateway: server, database, dashboard |
| Arduino Uno + 9-in-1 learning shield (B04505) | DHT11, LDR, 2 buttons, LEDs, RGB LED, buzzer |
| MQ-2 gas sensor | Smoke and combustible gas |
| USB webcam | Live view and flame-colour check |
| Small pump + logic-level MOSFET or relay driver | Tabletop sprinkler |
| ESP32 + MQ-2 (optional) | Second gas node over Wi-Fi |

<details>
<summary><b>Wiring</b></summary>

| From | To |
|---|---|
| MQ-2 **AO** | Uno **A3** (not DO) |
| MQ-2 VCC / GND | Uno 5V / GND |
| Pump driver input | Uno **D7** (through a MOSFET or relay driver, never straight to the pump) |
| Uno USB | Raspberry Pi USB |
| Webcam | Raspberry Pi USB (use a powered hub if it drops out) |

Shield pins: SW1 = D2, SW2 = D3, DHT11 = D4, buzzer = D5, RGB = D9/D10/D11, LED2 = D12, LED1 = D13, LDR = A1.

**Safety**

- Never put 5 V on an ESP32 pin: use the 10 kΩ / 20 kΩ divider from MQ-2 AO into GPIO34.
- Give the pump its own supply, a flyback diode, a fuse and a common ground.
- The pump only runs when someone asks, for 10 s at most, and always switches itself off (enforced on the Pi and on the Uno).
- Don't hold a button while the Uno starts: the firmware learns each button's resting level at power-on.

</details>

<details>
<summary><b>Firmware and serial protocol</b></summary>

```bash
arduino-cli compile -b arduino:avr:uno firmware/uno_control_panel -u -p /dev/ttyACM0
arduino-cli compile -b esp32:esp32:esp32 firmware/esp32_sensor_node
```

The Uno needs the Adafruit "DHT sensor library". For the ESP32, copy `secrets.example.h` to `secrets.h` with your Wi-Fi and the Pi's address (`secrets.h` is never committed).

| Direction | Message |
|---|---|
| Uno → Pi, every 2 s | `{"dev":"UNO_PANEL","t":24.5,"h":49,"ldr":761,"gas":70,"gas_ok":1,"pump":0}` |
| Uno → Pi, events | `{"evt":"sw1"}` `{"evt":"sw2"}` `{"evt":"boot"}` `{"evt":"pump_off"}` |
| Pi → Uno | `ALERT 0\|1` · `PUMP <ms>` · `STOP` · `BUZZ <ms>` · `RGB R\|G\|B\|Y\|O` · `PING` |

</details>

## 📁 Repo layout

```
forest-i/
├── backend/     FastAPI server: sensors, alerts, Uno link, camera, FIRMS, weather, AI report
├── frontend/    Dashboard (plain HTML/CSS/JS + Leaflet, no build step); satellite results in data/
├── analysis/    Sentinel-2 NDVI / dNBR change script
├── firmware/    Uno control panel sketch, ESP32 sensor node sketch
├── deploy/      Pi setup script and systemd service
├── tests/       pytest tests
└── docs/        Screenshots
```

## 🎤 5-minute presentation

1. Start on the **Nepal overview**: real hotspots from the last 7 days. Press **▶** on the time slider to replay the week.
2. Click **Open pilot area**, choose **Burn indicator, spring 2021**, turn on **Before / after swipe** and drag it. Click an orange patch.
3. Show the **Fire-weather risk** card: every point has a reason.
4. Show the live **sensor card** and **camera**.
5. Press **Start test** and hold a smouldering incense stick near the MQ-2. The alert appears, the shield turns red and beeps.
6. Check the camera, press **SW1** to acknowledge, then **End test**.
7. Press **Write report**, then **Send on WhatsApp**.
8. Open **System health**: alert delay, misses, false alerts, delivery %.
9. Press **नेपाली** to show the Nepali labels.

## ⚠️ Honest limits

- A FIRMS hotspot is a **heat signal**, not a confirmed fire. Satellites miss fires under cloud or between passes.
- NDVI drops can be harvest, landslides, river changes or missed clouds. They need checking on the ground.
- The MQ-2 is **not calibrated** and reacts to many gases. Its values are ADC counts and volts, not ppm.
- The camera check only looks at colour. Orange objects can fool it.
- The risk score is an explained checklist, not a trained model. With no labelled test set, **we don't claim an accuracy number**.
- The AI only rewrites our numbers. Read the report before sending it.
- The pump is a small tabletop pump, not a firefighting system.

## 📚 Data sources

| Source | Used for |
|---|---|
| [Copernicus Sentinel-2 L2A](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a) via Microsoft Planetary Computer | Before/after images, NDVI and dNBR |
| [ESA WorldCover 2021](https://esa-worldcover.org/) | Tree-cover mask |
| [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) VIIRS 375 m NRT (S-NPP, NOAA-20, NOAA-21) | Fire hotspots |
| [Open-Meteo](https://open-meteo.com/) | Current weather, last 14 days, 3-day forecast |
| [geoBoundaries](https://www.geoboundaries.org/) | Nepal border and districts |
| Esri World Imagery, OpenTopoMap, OpenStreetMap | Basemaps |
| [Nepal Forest Fire Detection and Monitoring System](https://nepal.spatialapps.net/NepalForestFire/EN) | The national system forest-i is meant to support |
