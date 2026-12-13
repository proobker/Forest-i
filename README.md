<div align="center">

<img src="docs/banner.svg" alt="forest-i, presented by ToT · Thoughts of Trees" width="100%">

**A forest watch for Nepal that looks down from space, listens on the ground, and texts the rangers.**
<br>Built by **ToT · Thoughts of Trees** 🌳💭

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Leaflet](https://img.shields.io/badge/Leaflet-map-199900?logo=leaflet&logoColor=white)
![Raspberry Pi](https://img.shields.io/badge/Raspberry%20Pi%203-gateway-A22846?logo=raspberrypi&logoColor=white)
![Arduino](https://img.shields.io/badge/Arduino%20Uno-sensors-00878F?logo=arduino&logoColor=white)
![Sentinel-2](https://img.shields.io/badge/Sentinel--2-satellite-0B3D91)
![NASA FIRMS](https://img.shields.io/badge/NASA%20FIRMS-hotspots-E03C31?logo=nasa&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-free%20AI%20reports-8E75B2?logo=googlegemini&logoColor=white)
![Tests](https://img.shields.io/badge/tests-17%2F17%20passing-brightgreen)
![Data](https://img.shields.io/badge/demo%20data-none%2C%20all%20real-success)

<img src="docs/stats.svg" alt="forest-i in numbers" width="100%">

**[🔥 Problem](#-the-problem)** · **[💡 Solution](#-our-solution)** · **[🎬 See it move](#-see-it-in-action)** · **[🧭 Dashboard guide](#-dashboard-guide)** · **[📈 Data](#-the-data-in-charts)** · **[⚙️ How it works](#%EF%B8%8F-how-it-works)** · **[🏆 Scorecard](#-scorecard)** · **[🚀 Setup](#-setup)** · **[🔧 Hardware](#-hardware)**

</div>

---

## 🔥 The problem

Every spring, from February to May, Nepal's forests catch fire. The Chure hills and the Terai get it worst: dry air, a carpet of fallen leaves, and fires that mostly start from people. **2021 was a record season**, and its smoke filled the Kathmandu valley.

The frustrating part? The data to see it coming already exists. It's just scattered:

| What already exists | Why it doesn't solve the problem on its own |
|---|---|
| 🛰️ **NASA FIRMS hotspots** | Dots on a world map. No local context, and clouds mean some fires are never seen |
| 🌍 **Sentinel-2 images** | Free and sharp, but raw. Somebody has to process them before a burn scar shows up |
| 🌦️ **Weather forecasts** | Say "19 °C, 57 % humidity", not "fire risk in *your* forest is climbing this week" |
| 👥 **Community forest users** | First on the scene, but no simple way to raise the alarm or receive one |

So a ranger can't get a straight answer to four simple questions: **Is the risk going up? Is anything burning near us? What changed in our forest? What do we do today?**

## 💡 Our solution

**forest-i answers all four on one screen**, shows its working for every number, and sends a plain-language report to the team's WhatsApp.

```mermaid
flowchart LR
    subgraph Space["🛰️ From space, free and public"]
        S2["Sentinel-2<br/>before and after images"]
        FIRMS["NASA FIRMS<br/>VIIRS hotspots"]
    end
    subgraph Web["🌦️ Weather"]
        OM["Open-Meteo<br/>last 14 days + 3-day forecast"]
    end
    subgraph Ground["📟 On the ground"]
        UNO["Arduino Uno shield<br/>DHT11 · light · MQ-2 smoke<br/>buttons · LEDs · buzzer · pump"]
        CAM["USB webcam"]
    end
    PI[("Raspberry Pi 3<br/>FastAPI + SQLite")]
    DASH["🗺️ Web dashboard<br/>English and Nepali"]
    AI["🤖 Gemini<br/>free AI"]
    WA["📱 WhatsApp<br/>field team"]

    S2 -->|"NDVI and dNBR change"| DASH
    FIRMS --> PI
    OM --> PI
    UNO -->|"USB serial, every 2 s"| PI
    CAM --> PI
    PI --> DASH
    PI -->|"facts"| AI
    AI -->|"situation report"| WA
    DASH -->|"commands"| PI
    PI -->|"ALERT, BUZZ, PUMP"| UNO
```

| | What forest-i does | In one line |
|---|---|---|
| 🛰️ | **Sees change from space** | Sentinel-2 finds possible forest loss and burn scars, with a before/after swipe |
| 🔥 | **Shows fires as they happen** | NASA hotspots clipped to Nepal's real border, refreshed every 30 min, with a replayable week |
| 📊 | **Explains the risk** | A 0–100 score where every point has a reason. No black boxes |
| 🔮 | **Looks 3 days ahead** | The same score, run on the weather forecast |
| 📟 | **Listens on the ground** | Temperature, humidity, light and smoke every 2 s, plus a webcam |
| 🚨 | **Makes noise when it matters** | Red LED and buzzer on the shield, alert on the dashboard |
| 🤖 | **Writes the report for you** | A free AI turns the numbers into a WhatsApp message with actions and a Nepali summary |
| 🙋 | **Lets people talk back** | One button says "fire seen here", another says "got it" |
| 🇳🇵 | **Speaks Nepali** | One click switches the labels |
| 📏 | **Grades itself** | Smoke tests record alert delay, misses and false alarms |

> 🪵 **Our one rule:** every alert means **"go and check"**, never "fire confirmed". forest-i is built to back up Nepal's existing fire monitoring, not replace it.

## 🎬 See it in action

Everything below is the live system: real NASA data, real Sentinel-2 results, real sensor readings. **There is no demo mode.** We removed it on purpose.

<table>
<tr>
<td width="50%" valign="top">

**⏯️ Replay the week.** The time slider plays 7 days of real NASA hotspots across Nepal in 3-hour steps. Watch the fires flicker along the Terai.

<img src="docs/screenshots/time-slider.gif" alt="Time slider replaying a week of hotspots">

</td>
<td width="50%" valign="top">

**↔️ Swipe through 2021.** Left is 4 Feb 2021, right is 20 Apr 2021. The orange patches are candidate burn scars that showed up in between.

<img src="docs/screenshots/swipe.gif" alt="Before/after swipe over the pilot forest">

</td>
</tr>
</table>

<details open>
<summary><b>📸 More screenshots</b></summary>

<br>

| 🗺️ Nepal overview | 🔥 Burn scars up close |
|---|---|
| <img src="docs/screenshots/dashboard.jpg" alt="Nepal overview"> | <img src="docs/screenshots/burn-swipe.jpg" alt="Burn scars"> |
| 216 hotspots, 75 districts, the pilot forest (yellow box) and our sensor node (blue dot) | Sentinel-2 dNBR ≥ 0.27 after removing spring leaf fall. Click a patch for its size |
| **📊 Risk + AI report** | **📟 Live sensor node** |
| <img src="docs/screenshots/risk-report.png" alt="Risk and AI report"> | <img src="docs/screenshots/sensors.png" alt="Sensor node"> |
| Every point of the score explained, next to a Gemini-written report ready for WhatsApp | Uno shield readings every 2 s while the MQ-2 learns its clean-air baseline |

</details>

### 🔌 The real hardware

<img src="docs/screenshots/hardware.jpg" alt="Raspberry Pi 3, Arduino Uno with sensor shield and MQ-2 gas sensor" width="100%">

Raspberry Pi 3 B+ (front, the brain) talking over USB to an Arduino Uno with a 9-in-1 sensor shield (back, glowing blue), with an MQ-2 smoke sensor wired to A3 (middle). Cheap, off-the-shelf, and it all runs on a desk or in a forest office.

## 🧭 Dashboard guide

Three parts: **layers and controls** on the left, the **map** in the middle, **statistics** on the right. Every ⓘ on the dashboard explains itself. Open a section below for the full tour.

<details>
<summary><b>🔝 Top bar</b></summary>

| Control | What it does |
|---|---|
| **Search** | Type a place ("Chitwan"), a district or `lat, lon`. The map flies there |
| **Alert count** (red) | How many alerts are open. Hidden when all is calm |
| **Gateway online** | Green when your browser can reach the Raspberry Pi |
| **Open pilot area** | Zooms to the pilot forest (Chure foothills, Makwanpur–Chitwan) |
| **नेपाली / English** | Switches the labels |
| **?** | What every layer means, and its limits |

</details>

<details>
<summary><b>🗂️ Left panel: layers</b></summary>

| Control | What it shows | Data |
|---|---|---|
| **Basemap** | Satellite, topographic or street map | Esri, OpenTopoMap, OpenStreetMap |
| **Satellite analysis** | Which study to show: *Vegetation change* (Nov 2019 → Oct 2025) or *Burn indicator* (Feb → Apr 2021) | Sentinel-2 L2A |
| 🔥 **Satellite hotspots** | Heat signals from the last 7 days. Colour = confidence (yellow low, orange nominal, red high), size = how hot, white ring = newest 6 h | NASA FIRMS VIIRS 375 m |
| 🔥 **Risk search radius** | The 30 km circle used to count nearby hotspots | – |
| 🔥 **Possible burn scars** | Pixels whose burn ratio changed a lot in the 2021 season | Sentinel-2 dNBR |
| 🌳 **Possible vegetation loss** | Tree pixels that lost a lot of greenness, same season both years | Sentinel-2 NDVI + ESA WorldCover |
| 🌳 **Change patch outlines** | Each patch. Click one for its area and dates | – |
| 🌳 **Pilot area boundary** | The yellow box we analysed | – |
| 🖼️ **Before / After** | True-colour Sentinel-2 image from each date | Sentinel-2 |
| 🖼️ **Before / after swipe** | Drag the line to compare | Sentinel-2 |
| ⛰️ **Nepal border / Districts** | Country outline and all 75 districts | geoBoundaries |
| 📟 **Sensor node** | Where the hardware is. Blue = calm, red = alert | Uno shield |

</details>

<details>
<summary><b>🎛️ Left panel: control panel</b></summary>

These buttons talk to the Arduino over USB. The Pi only sends commands from a fixed list, so nobody can send it anything weird.

| Button | What happens on the shield |
|---|---|
| **Alert on / Alert off** | Red LED, blinking LED1 and beeping, on or off |
| **Beep** | A short beep to check the buzzer |
| **LED test** | Turns the RGB LED blue |
| **Sprinkler pump → Run pump** | 2, 3, 5 or 10 s after a confirm box. Always switches itself off. 10 s is a hard limit, enforced twice (Pi and Uno) |
| **Stop** | Stops the pump right now |
| **Start test / End test** | Wrap a smoke test (incense near the MQ-2). System health then reports delay, misses and false alarms |

</details>

<details>
<summary><b>🗺️ Map: time slider and legend</b></summary>

| Control | What it does |
|---|---|
| **Slider** | Pick any hour in the last 7 days (Nepal time) |
| **Window** | Show the last 6 h, 24 h, 3 days or everything before that hour |
| **▶ Play** | Replays the week in 3-hour steps |
| **Now** | Back to live |
| **Legend** | Follows whatever layers are switched on |

</details>

<details>
<summary><b>📊 Right panel: statistics cards</b></summary>

Every card has ⓘ (explain), ⬇ (download its data as JSON) and ⤢ (collapse).

| Card | What it shows | Refresh |
|---|---|---|
| 🚨 **Alerts** | Every alert with time, source and severity. **Ack** one, **Acknowledge all** (same as SW1), or **Share** a ready-made English + Nepali message with a map link | 2 s |
| 🔥 **Fire-weather risk** | Score, level, each factor with its points and reason, and 14 days of rain | On load |
| 🤖 **AI situation report** | **Write report** → risk now, 4-day outlook, hotspots, alerts, sensor issues, actions, Nepali summary. **Send on WhatsApp** opens it ready for the team | On click |
| 📟 **Local sensor node** | Temperature, humidity, light, smoke (raw + volts), learned baseline, 10-minute chart. Says "warming up" for 4 min and "CHECK A3 WIRE" if the sensor is loose or unplugged | 2 s |
| 📷 **Camera** | Live webcam and how much of the frame looks like flame | Live |
| 🛰️ **Satellite change** | Dates, cloud %, area analysed, area flagged, patches, seasonal offset | On change |
| 🔥 **Satellite hotspots** | Nepal total, how many the slider shows, how many within 30 km, newest, 7-day chart | 60 s |
| 🩺 **System health** | Uptime, Uno link, camera, delivery % per device, smoke test results | 2 s |
| 📜 **Activity** | The full diary: commands, button presses, refreshes, reconnects | 2 s |

</details>

<details>
<summary><b>🔘 On the hardware</b></summary>

| Part | Meaning |
|---|---|
| **SW1** | "We've got it": acknowledges all alerts |
| **SW2** | "Fire or smoke seen here": critical field report |
| **RGB LED** | Green = calm, red = open alert |
| **LED1** blinking + **buzzer** | Open alert |
| **LED2** | Pump running |

</details>

## 📈 The data, in charts

All charts use real numbers pulled from the running system.

**🔥 NASA hotspots in Nepal, last 7 days.** A busy weekend, then it calms down as the week goes on.

```mermaid
xychart-beta
    title "VIIRS hotspots in Nepal per day (6–12 Dec 2026)"
    x-axis ["6 Dec", "7 Dec", "8 Dec", "9 Dec", "10 Dec", "11 Dec", "12 Dec"]
    y-axis "Hotspots" 0 --> 80
    bar [72, 22, 35, 27, 23, 21, 16]
    line [72, 22, 35, 27, 23, 21, 16]
```

**🛰️ Which satellite saw them.** S-NPP had no Nepal detections this week, so NOAA-20 and NOAA-21 did all the work.

```mermaid
pie showData
    title Hotspots by satellite, last 7 days
    "NOAA-21" : 131
    "NOAA-20" : 85
```

**🔥 Burn indicator, spring 2021.** About 1 in 27 hectares of the pilot forest shows a candidate burn scar.

```mermaid
pie showData
    title Pilot forest in spring 2021, hectares
    "Candidate burn scar" : 1347
    "No burn signal" : 34841
```

**🔮 Fire-weather risk, next 4 days (pilot forest).** Low all week. Dry days are adding up, so Wednesday ticks upward.

```mermaid
xychart-beta
    title "Risk score (0-100), today + 3 days"
    x-axis ["Sun 13", "Mon 14", "Tue 15", "Wed 16"]
    y-axis "Score" 0 --> 100
    bar [12, 15, 6, 21]
```

**🧱 Where the code lives.** About 3,300 lines, all written for this project.

```mermaid
pie showData
    title Lines of code by part
    "Dashboard (HTML/CSS/JS)" : 1465
    "Backend (Python)" : 1026
    "Satellite analysis" : 288
    "Firmware (Arduino)" : 227
    "Tests" : 168
    "Deploy" : 84
```

**⏱️ How we built it.** One day, 27 commits, one feature per commit.

```mermaid
timeline
    title forest-i build day, 13 Dec 2026, Nepal time
    11.48 : Plan, storage, explainable risk engine
    11.59 : FastAPI gateway, Uno + ESP32 firmware
    12.16 : GIS dashboard with swipe compare
    12.24 : Smoke test tracking, Nepali share message, API tests
    12.32 : Nepal border filter, Sentinel-2 analysis + results
    13.08 : MQ-2 on the Uno, Raspberry Pi deploy script
    13.45 : Hotspot time slider, shield sensor fixes
    14.00 : 3-day forecast + AI report to WhatsApp
    14.19 : Demo mode removed, real data only
    14.35 : Bug fixes found by testing on real hardware
```

## ⚙️ How it works

### 💨 From a puff of smoke to the ranger's phone

```mermaid
sequenceDiagram
    autonumber
    participant MQ2 as 💨 MQ-2 (A3)
    participant Uno as 🔌 Arduino Uno
    participant Pi as 🍓 Raspberry Pi
    participant UI as 🗺️ Dashboard
    participant Team as 👥 Field team
    MQ2->>Uno: voltage rises
    Uno->>Pi: {"gas": 410, "gas_ok": 1} every 2 s
    Pi->>Pi: z ≥ 4 and ≥ 25% above baseline?
    Pi->>UI: 🚨 gas alert (high)
    Pi->>Uno: ALERT 1
    Uno->>Team: red LED + buzzer
    Team->>UI: check camera, Write report
    UI->>Team: 📱 WhatsApp report
    Team->>Uno: press SW1
    Uno->>Pi: {"evt":"sw1"}
    Pi->>Uno: ALERT 0, back to green
```

### 🚨 Alert rules

| Alert | When it fires |
|---|---|
| 💨 **Smoke** | The Pi learns what "normal" looks like for the MQ-2. A reading with z ≥ 4 **and** at least 25 % above normal is flagged. 4 min warm-up after every Uno start. "Normal" is frozen during a spike so smoke can't teach itself to be normal |
| 🔌 **Sensor wiring** | The reading jumps 60+ counts within one sample (loose wire) or sits at 0 (unplugged). Smoke checks pause until it's fixed, so a bad wire can't cause a false alarm |
| 🌡️ **Hot / dry** | ≥ 45 °C or ≤ 20 % humidity (both configurable) |
| 📷 **Camera** | More than 4 % of the frame is flame-coloured |
| 📴 **Offline** | No data from a device for 60 s |
| 🙋 **Field report** | Someone pressed SW2 |

### 📊 Fire-weather risk (0–100), fully explained

| Factor | Points |
|---|---|
| Angström index `I = RH/20 + (27 − T)/10` | I < 2.0 → 45, < 2.5 → 30, < 4.0 → 12 |
| Days without ≥ 1 mm of rain | 3 per day, up to 20 |
| Wind | 8 from 12 km/h, 15 from 25 km/h |
| NASA hotspots within 30 km (7 days) | 5 each, up to 20 |

🟢 **Low** < 25 ≤ 🟡 **Moderate** < 50 ≤ 🟠 **High** < 75 ≤ 🔴 **Very high**

The 3-day outlook runs the same rules on the Open-Meteo daily forecast. **The AI only writes the numbers up; it never makes them up.**

### 🛰️ Satellite results

Pilot area: Chure foothills, Makwanpur–Chitwan, about 36,000 ha of tree cover.

| Study | Images | Flagged |
|---|---|---|
| 🌳 Vegetation change (NDVI drop ≥ 0.2, same season) | 2019-11-12 → 2025-10-16 | **22.6 ha** in 42 patches |
| 🔥 Burn indicator (dNBR ≥ 0.27, NBR after ≤ 0.1) | 2021-02-04 → 2021-04-20 | **1,347 ha** (3.7 %) in 856 patches |

<details>
<summary>🧪 How we stop the satellite from crying wolf</summary>

- Only **tree pixels** count (ESA WorldCover), so farms and rivers are ignored.
- Clouds and shadows are removed with Sentinel-2's own scene classification.
- Vegetation change compares the **same season** in both years.
- Spring leaf fall darkens the whole forest, so we subtract the forest-wide median change (0.13) first. **Without this step the result was 6,553 ha, mostly leaves.** With it: 1,347 ha.
- A burn must also look **burnt afterwards** (NBR ≤ 0.1).
- Patches smaller than about 0.3 ha are dropped.

```bash
pip install numpy pillow rasterio pystac-client planetary-computer
python analysis/satellite_change.py            # both studies
python analysis/satellite_change.py burn_2021  # just one
```

Free data from Microsoft Planetary Computer, no account. Downloads are cached in `analysis/cache/`.

</details>

## 🏆 Scorecard

How forest-i measures up, part by part. ✅ = done and working on real hardware. 🟡 = works, with a known gap we're being upfront about.

| Area | Status | Evidence |
|---|:---:|---|
| 🎯 **Real problem, real place** | ✅ | Nepal's spring fire season; pilot forest in the Chure hills, one of the most fire-prone belts |
| 🛰️ **Satellite analysis** | ✅ | Sentinel-2 NDVI + dNBR, tree mask, cloud mask, seasonal correction. 1,347 ha burn indicator, 22.6 ha loss |
| 🔥 **Live fire data** | ✅ | 3 NASA VIIRS satellites, clipped to Nepal's border, refreshed every 30 min, survives feed failures |
| 📊 **Explainable risk** | ✅ | Every point shown with its reason. 3-day outlook from the forecast |
| 📟 **Working hardware** | ✅ | Pi 3 + Uno shield + MQ-2 + webcam, running as a service that starts on boot |
| 🚨 **Alerts that loop back** | ✅ | Dashboard → shield LED/buzzer → SW1 acknowledge → dashboard |
| 🤖 **AI that helps, not hallucinates** | ✅ | Gemini writes reports from our computed facts only; falls back to a plain report if the AI is down |
| 📱 **Reaches people** | ✅ | One-tap WhatsApp report, bilingual share message, SW2 field report |
| 🇳🇵 **Local language** | ✅ | Full Nepali label switch |
| 🛡️ **Safety** | ✅ | Command whitelist, input validation, pump capped at 10 s twice over, no secrets in the repo |
| 🧪 **Tested** | ✅ | 17 automated tests; bugs found on real hardware were fixed and covered by tests |
| 🎨 **Design** | ✅ | GIS layout with layers panel, legend, swipe compare, time slider and statistics cards |
| 📖 **Documentation** | ✅ | This README, in-app ⓘ help on every card, setup script, API table |
| 📏 **Measured accuracy** | 🟡 | Smoke-test harness records delay, misses and false alarms. No labelled field dataset yet, so **no accuracy % claimed** |
| 🌲 **Field deployment** | 🟡 | Proven on a desk with real sensors. Next step: a weatherproof box and a solar panel |
| 💨 **Calibrated smoke sensor** | 🟡 | MQ-2 gives relative readings (counts and volts), not ppm |

## 🚀 Setup

<details open>
<summary><b>💻 Laptop (just the dashboard)</b></summary>

```bash
pip install -r requirements.txt
cd backend
uvicorn main:app --port 8000
```

Open http://localhost:8000. Hotspots, weather and satellite results are live straight away. The sensor card waits for an Uno to be plugged in.

</details>

<details>
<summary><b>🍓 Raspberry Pi (the real gateway)</b></summary>

Use **Raspberry Pi OS 64-bit** (FastAPI's pydantic-core ships ready-made for 64-bit ARM).

```bash
git clone https://github.com/proobker/Forest-i.git forest-i
cd forest-i
FLASH_UNO=1 bash deploy/pi_setup.sh   # leave out FLASH_UNO=1 to keep the Uno's current sketch
```

The script installs everything, adds the user to the `dialout` and `video` groups, can flash the Uno, and starts the `forest-i` service on every boot. Then open `http://<pi-address>:8000` from any phone or laptop on the same network.

```bash
sudo systemctl status forest-i      # is it running?
journalctl -u forest-i -f           # live log
sudo systemctl restart forest-i     # after changing forest-i.env
```

</details>

<details>
<summary><b>⚙️ Settings (<code>forest-i.env</code> on the Pi, never committed)</b></summary>

| Variable | Default | Meaning |
|---|---|---|
| `FI_SERIAL_PORT` | `auto` | Uno port, e.g. `/dev/ttyACM0`. `none` turns it off |
| `FI_CAMERA` | `0` | Webcam index. `-1` turns it off |
| `FI_NODE_LAT` / `FI_NODE_LON` | pilot centre | Where the sensor node really is |
| `FI_AI_URL` | Pollinations (free, no key) | Any OpenAI-style chat API. Gemini: `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` |
| `FI_AI_MODEL` | `openai` | e.g. `gemini-flash-latest` |
| `FI_AI_KEY` | empty | API key if needed (free Gemini keys at aistudio.google.com) |
| `FI_AI_EFFORT` | empty | `low` makes Gemini answer in about 25 s instead of thinking for minutes |
| `FI_WHATSAPP_TO` | empty | Number for reports, e.g. `9779812345678` |
| `FI_FIRMS_MAP_KEY` | empty | Free FIRMS key, only for hotspot dates older than 7 days |
| `FI_TEMP_HIGH` / `FI_HUMIDITY_LOW` | `45` / `20` | Alert limits |
| `FI_GAS_WARMUP_S` | `240` | MQ-2 warm-up time (seconds) |
| `FI_AUTO_PUMP` | `0` | `1` = run the pump for 3 s on a smoke alert |
| `FI_PILOT_NAME`, `FI_PILOT_LAT`, `FI_PILOT_LON`, `FI_PILOT_BBOX` | Chure foothills | Pilot area |

</details>

<details>
<summary><b>🔗 API</b></summary>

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
<summary><b>🧪 Tests</b></summary>

```bash
python -m pytest -q tests
```

17 tests: smoke baseline, Angström index, risk score, dry days, distance, smoke-test scoring, Nepal border filter, keeping hotspots when a feed fails, and the API (input checks, smoke alert + acknowledge, command whitelist, pump cap, trial report, loose or unplugged MQ-2, hot and dry alerts, 3-day forecast and WhatsApp link).

</details>

## 🔧 Hardware

| Part | Job |
|---|---|
| 🍓 Raspberry Pi 3 B+ | The brain: server, database, dashboard |
| 🔌 Arduino Uno + 9-in-1 learning shield (B04505) | DHT11, light sensor, 2 buttons, LEDs, RGB LED, buzzer |
| 💨 MQ-2 gas sensor | Smoke and combustible gas |
| 📷 USB webcam | Live view and flame-colour check |
| 💧 Small pump + MOSFET or relay driver | Tabletop sprinkler |
| 📡 ESP32 + MQ-2 (optional) | A second smoke node over Wi-Fi |

<details>
<summary><b>🪛 Wiring</b></summary>

| From | To |
|---|---|
| MQ-2 **AO** | Uno **A3** (AO, not DO) |
| MQ-2 VCC / GND | Uno 5V / GND |
| Pump driver input | Uno **D7** (via a MOSFET or relay driver, never straight to the pump) |
| Uno USB | Raspberry Pi USB |
| Webcam | Raspberry Pi USB (powered hub if it keeps dropping) |

Shield pins: SW1 = D2, SW2 = D3, DHT11 = D4, buzzer = D5, RGB = D9/D10/D11, LED2 = D12, LED1 = D13, LDR = A1.

**⚠️ Safety**

- Never put 5 V on an ESP32 pin: use the 10 kΩ / 20 kΩ divider from MQ-2 AO into GPIO34.
- Give the pump its own supply, a flyback diode, a fuse and a common ground.
- The pump only runs when someone asks, for 10 s at most, and always switches itself off.
- Don't hold a button while the Uno starts: the firmware learns each button's resting level at power-on.

</details>

<details>
<summary><b>💾 Firmware and serial protocol</b></summary>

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
└── docs/        Banner, stats, screenshots, GIFs, hardware photo
```

## 🎤 The 5-minute pitch

1. 🗺️ Open on the **Nepal overview** and hit **▶** on the time slider: a real week of fires.
2. 🔍 **Open pilot area**, pick **Burn indicator, spring 2021**, switch on **Before / after swipe** and drag. Click an orange patch.
3. 📊 Show the **risk card**: every point has a reason.
4. 📟 Show the live **sensor card** and **camera**.
5. 💨 **Start test**, bring a smouldering incense stick to the MQ-2. The dashboard alerts, the shield goes red and beeps.
6. ✅ Check the camera, press **SW1**, then **End test**.
7. 🤖 **Write report** → **Send on WhatsApp**.
8. 🩺 Open **System health**: alert delay, misses, false alarms, delivery %.
9. 🇳🇵 Hit **नेपाली**.

## ⚠️ Honest limits

We'd rather tell you than have you find out:

- A NASA hotspot is a **heat signal**, not a confirmed fire. Satellites miss fires under cloud or between passes.
- An NDVI drop can be harvest, a landslide, a river moving or a missed cloud. It needs eyes on the ground.
- The MQ-2 is **not calibrated** and reacts to lots of gases. Its values are counts and volts, not ppm.
- The camera check only looks at colour. An orange jacket can fool it.
- The risk score is an explained checklist, not a trained model. With no labelled test set, **we don't claim an accuracy number**.
- The AI only rewrites our numbers. Read the report before you send it.
- The pump is a tabletop sprinkler, not a fire engine.

## 📚 Data sources

| Source | Used for |
|---|---|
| [Copernicus Sentinel-2 L2A](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a) via Microsoft Planetary Computer | Before/after images, NDVI and dNBR |
| [ESA WorldCover 2021](https://esa-worldcover.org/) | Tree-cover mask |
| [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) VIIRS 375 m NRT (S-NPP, NOAA-20, NOAA-21) | Fire hotspots |
| [Open-Meteo](https://open-meteo.com/) | Current weather, last 14 days, 3-day forecast |
| [geoBoundaries](https://www.geoboundaries.org/) | Nepal border and districts |
| Esri World Imagery, OpenTopoMap, OpenStreetMap | Basemaps |
| [Nepal Forest Fire Detection and Monitoring System](https://nepal.spatialapps.net/NepalForestFire/EN) | The national system forest-i is built to support |

---

<div align="center">

**🌳 ToT · Thoughts of Trees 🌳**
<br><sub>Because the forest can't call for help, so we built something that can.</sub>

</div>
