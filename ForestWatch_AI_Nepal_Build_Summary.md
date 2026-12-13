> **Note:** this is the original plan, written before the build. The finished project differs: there is **no pump and no ESP32**. The hardware is a Raspberry Pi 3, an Arduino Uno with a 9-in-1 shield, an MQ-2 smoke sensor and a USB webcam. The [README](README.md) describes what was actually built. The "AI" part is now a local model (Ollama) that decides fire or not from the sensors and camera, and writes a short summary sent to Telegram every hour; see [docs/LOCAL_AI.md](docs/LOCAL_AI.md).

# ForestWatch AI Nepal
## Project Overview and Build Summary

**Project type:** AI-assisted forest monitoring and fire-risk demonstration  
**Project context:** Nepal  
**Prototype goal:** Build a working, affordable demonstration that combines satellite-based forest-change monitoring with local environmental sensors, a camera, a web dashboard, and a small sprinkler demonstration.

---

## 1. The idea

ForestWatch AI Nepal is a prototype for helping communities and forest-monitoring teams notice possible forest-cover changes and potential fire conditions earlier.

The system combines two kinds of monitoring:

1. **Large-area monitoring:** Satellite imagery and publicly available fire-hotspot data help identify possible vegetation changes and thermal anomalies over selected forest areas.
2. **Local monitoring:** A small sensor station measures environmental conditions. A camera provides a view of a miniature forest demonstration area. When readings cross configured thresholds, the system can raise an alert and operate a small demonstration pump.

The dashboard brings these sources together on one screen: a map, satellite comparison, sensor readings, camera view, alerts, and recent activity.

This is a prototype and decision-support demonstration—not a certified fire alarm, an operational forest surveillance network, or a real forest-fire suppression system. Alerts indicate conditions that need checking; they do not prove that a fire or deforestation has occurred.

## 2. What the finished demonstration should do

A successful demo should show this sequence:

1. The satellite section displays a selected Nepal pilot area and dated imagery from two different periods.
2. The system calculates or displays vegetation indicators such as NDVI and highlights areas that may have changed.
3. Public fire-hotspot data can be shown as a separate map layer.
4. The local sensor node sends readings to the Raspberry Pi.
5. The Pi stores the readings and serves them to the dashboard.
6. The dashboard shows sensor values and a warning when configured conditions are met.
7. The USB webcam displays the miniature demonstration area.
8. The Arduino control panel operates LEDs and a buzzer to indicate system status.
9. A user can manually trigger a small pump for a short sprinkler demonstration, using a correctly rated external supply and driver.

## 3. System architecture

The prototype uses three computing boards, each with a distinct role.

```text
             SATELLITE / PUBLIC DATA
       Sentinel-2 • NASA FIRMS • Weather data
                       |
                       v
             Raspberry Pi 3
       FastAPI • Database • Data processing
       Webcam/OpenCV • Dashboard server
             ^                 ^
             | Wi-Fi           | USB serial
             |                 |
           ESP32            Arduino Uno
       MQ-2 gas/smoke      9-in-1 learning shield
       sensor node        DHT11, LDR, LM35,
                          buttons, LEDs, buzzer
                               |
                               v
                      MOSFET/relay driver
                               |
                               v
                    Small demonstration pump
```

### Raspberry Pi 3 — central gateway

The Raspberry Pi is the main local computer. It will:

- Run a Python backend using FastAPI.
- Receive ESP32 readings over Wi-Fi.
- Receive Arduino readings and send commands over USB serial.
- Store recent readings and alert events in a lightweight database.
- Connect to the USB webcam and provide a camera feed or periodic images.
- Serve the web dashboard on the local network.
- Coordinate data from sensors, satellite layers, and public sources.

The Pi 3 is suitable for a small prototype and lightweight processing. Large satellite-image processing and model training should be done on a more capable computer or cloud service, with results sent to the Pi.

### ESP32 — wireless sensor node

The ESP32 will initially read the MQ-2 module and send readings to the Raspberry Pi using Wi-Fi and HTTP.

- Read the MQ-2 analog output.
- Send raw ADC readings and calculated sensor-pin voltage.
- Include a device identifier and timestamp where available.
- Send data periodically to the Pi's API.

The MQ-2 is a broad gas/combustible-smoke sensor. Its readings are not a direct, calibrated measurement of forest-fire probability or gas concentration. It needs warm-up and calibration, and it can respond to sources other than fires.

### Arduino Uno — local control panel

The Uno will use the Einstronic 9-in-1 Learning Shield as a local sensor and status panel.

It will:

- Read the shield's DHT11 temperature/humidity sensor.
- Read the light-dependent resistor (LDR).
- Read the LM35 temperature sensor.
- Read the two shield buttons.
- Control the shield LEDs and buzzer.
- Control the pump driver through a spare digital output, once the pump and driver are confirmed.
- Send sensor readings to the Pi over USB serial.
- Receive simple commands from the Pi, such as alert on/off and pump on/off.

The shield's sensors are connected to the Uno; they are not automatically available to the ESP32.

## 4. Hardware we already have

- Raspberry Pi 3
- Arduino Uno
- ESP32 development board (exact 30-pin or 38-pin variant still to be confirmed)
- Einstronic 9-in-1 Learning Shield for Arduino Uno
- MQ-2 gas/smoke sensor module
- USB webcam
- Water pump
- Multiple motors
- USB cables and power adapters

The pump's voltage/current label, exact pump type, available motor driver, ESP32 board variant, and MQ-2 module pin labels still need to be confirmed before final wiring is approved.

## 5. Arduino Uno shield pin assignments

The published pin mapping for the Einstronic shield is:

| Uno pin | Shield component / intended use |
|---|---|
| D2 | SW1 button |
| D3 | SW2 button |
| D4 | DHT11 data |
| D5 | Active buzzer |
| D6 | IR receiver |
| D9 | RGB LED red |
| D10 | RGB LED green |
| D11 | RGB LED blue |
| D12 | LED2 |
| D13 | LED1 |
| A0 | Potentiometer |
| A1 | LDR |
| A2 | LM35 |
| D7 | Proposed pump-driver control output |
| D8 | Spare output / future use |

D0 and D1 are left for the Uno's USB serial connection. The RGB LED polarity must be checked before choosing active-high or active-low firmware logic. D7 is only a proposed control pin; it must connect to a suitable driver, never directly to a pump or motor.

Shield manufacturer page: https://einstronic.com/product/9-in-1-learning-shield-for-arduino-uno/

## 6. MQ-2 and ESP32 electrical safety

A common MQ-2 breakout exposes VCC, GND, AO (analog output), and DO (digital output). Confirm the labels on the actual module.

- The MQ-2 heater normally requires a 5 V supply.
- ESP32 GPIO pins are 3.3 V logic and must not receive a 5 V analog signal directly.
- If the module's AO can reach 5 V, use a voltage divider before the ESP32 ADC input.
- A proposed divider is 10 kΩ from AO to the measurement junction and 20 kΩ from the junction to GND. Connect the junction to ESP32 GPIO34. This scales 5 V to about 3.33 V.
- Confirm the actual module output range and resistor tolerances before connecting.
- Use a stable 5 V supply capable of handling the MQ-2 heater current, and connect grounds appropriately.
- GPIO34 is an input-only ADC-capable pin on common ESP32 DevKit boards; verify the exact board pinout.
- Leave DO disconnected initially unless its output voltage and logic behavior have been checked.

The voltage calculated from the ESP32 ADC is the voltage at the ESP32 input after the divider. It is not a ppm reading. Allow the sensor to warm up and establish a baseline before interpreting changes.

## 7. Pump / sprinkler demonstration

The pump is intended only for a small tabletop or miniature-forest sprinkler demonstration. It is not intended to fight a real forest fire.

For a typical brushed DC pump, a low-side logic-level N-channel MOSFET circuit may be appropriate:

- Arduino D7 drives the MOSFET gate through a small series resistor.
- A gate pulldown resistor keeps the MOSFET off during startup.
- MOSFET source connects to supply ground.
- MOSFET drain connects to pump negative.
- Pump positive connects to the positive terminal of a separate supply rated for the pump.
- A correctly rated flyback diode is placed across a DC motor/pump, with its cathode toward the positive supply.
- The Arduino ground and external supply ground are common for this low-side arrangement.
- Add a suitable fuse and keep water away from electronics.

Do not connect the pump directly to an Uno, ESP32, Raspberry Pi, or GPIO pin. Do not power it from the Pi or board 5 V rail. A brushless or AC pump may need a different driver. The exact circuit cannot be finalized until the pump label and driver hardware are known.

For the demo, use a short, manually supervised run (for example, a few seconds), then stop and inspect for leaks or heating. Keep the water reservoir and electronics physically separated.

## 8. USB webcam

The USB webcam will observe the miniature demonstration area, not a distant real forest.

The Raspberry Pi will connect to it over USB. OpenCV can be used to capture frames or provide a simple local camera preview. If the webcam draws more current than the Pi's USB ports can reliably supply, use a powered USB hub.

Useful initial checks on the Pi:

```bash
lsusb
ls /dev/video*
```

Install OpenCV from the operating-system package manager if available:

```bash
sudo apt update
sudo apt install -y python3-opencv
```

## 9. Software and dashboard

### Backend

Use Python and FastAPI on the Raspberry Pi.

Initial responsibilities:

- `POST /api/sensor` — receive sensor readings.
- `GET /api/sensors` — return latest readings.
- Store readings with timestamps and device identifiers.
- Expose alert events and system status.
- Receive or issue safe, validated commands for the Uno.
- Provide data to the frontend.

A small SQLite database is sufficient for the first prototype. PostgreSQL/PostGIS can be considered later if the system grows.

### Frontend

Build a browser-based dashboard using HTML, CSS, and JavaScript. Leaflet can provide the interactive map.

Suggested dashboard sections:

- **Map:** Nepal pilot area, selected forest boundary, hotspot layer, and possible change areas.
- **Before/after imagery:** dated satellite images for the same area.
- **Vegetation indicator:** NDVI or another clearly labelled indicator.
- **Sensor panel:** MQ-2 raw reading, temperature, humidity, light level, and sensor status.
- **Camera:** webcam view of the miniature model.
- **Alerts:** timestamp, source, severity, and acknowledgement state.
- **Control panel:** safe manual test controls for LEDs/buzzer and the demonstration pump.

All simulated or example readings must be clearly labelled as demo data. Real sensor readings should include timestamps and device IDs.

## 10. Satellite, fire, and weather data

Potential data sources:

| Source | Intended use | Website |
|---|---|---|
| Sentinel-2 / Copernicus Data Space | Optical satellite imagery and vegetation comparison | https://dataspace.copernicus.eu/ |
| NASA FIRMS | Satellite thermal anomaly / hotspot data | https://firms.modaps.eosdis.nasa.gov/ |
| Google Earth Engine | Satellite analysis and image processing | https://earthengine.google.com/ |
| Global Forest Watch | Context and forest-change datasets | https://www.globalforestwatch.org/ |
| Open-Meteo | Weather variables useful for contextual fire-risk indicators | https://open-meteo.com/ |
| Nepal Forest Fire Detection and Monitoring System | Existing Nepal fire-monitoring context and comparison | https://nepal.spatialapps.net/NepalForestFire/EN |

### Important interpretation limits

- NDVI is commonly calculated as `(NIR - Red) / (NIR + Red)`.
- A decrease in NDVI can indicate vegetation change, but does not prove deforestation.
- Seasonality, crops, harvests, clouds, shadows, and natural disturbance can affect vegetation indices.
- A satellite hotspot is a thermal anomaly, not a confirmed forest fire.
- Satellite sensors can miss events because of clouds, revisit timing, or detection limits.
- Tree-cover loss is not automatically the same as permanent deforestation.

The project should show dates, source names, and uncertainty on the map. It should use terms such as **possible vegetation loss**, **potential hotspot**, and **requires verification**, rather than claiming certainty.

## 11. AI and analysis plan

For the first version, prioritize transparent analysis over a complex model that cannot be validated.

Possible stages:

1. Calculate NDVI for two dates over the same pilot area.
2. Compare the images and flag areas with substantial changes, after accounting for season and image quality.
3. Display NASA FIRMS hotspots as a separate layer.
4. Combine weather context (such as temperature, humidity, wind, and recent rainfall where available) into an explainable fire-risk indicator.
5. Use local sensor readings as supporting evidence for the miniature demo, not as a substitute for satellite monitoring.
6. Add a trained classifier or anomaly detector only after collecting suitable labelled data and evaluating it.

Evaluate any model using held-out data and report precision, recall, false-positive rate, and limitations. Do not claim an accuracy percentage without a documented test set.

## 12. Network and data flow

- ESP32 → Raspberry Pi: Wi-Fi HTTP POST with JSON.
- Arduino Uno → Raspberry Pi: USB serial, initially at 115200 baud.
- Raspberry Pi → Arduino Uno: USB serial commands.
- Browser → Raspberry Pi: HTTP requests to the FastAPI backend.
- Satellite/public data → processing pipeline → map/dashboard.

USB serial is preferred for the Uno because the Uno uses 5 V logic while Raspberry Pi GPIO uses 3.3 V logic. Do not connect Uno TX directly to a Pi GPIO UART input without proper level shifting.

An example sensor payload (illustrative only):

```json
{
  "device_id": "FW_NODE_001",
  "gas_raw": 1830,
  "gas_voltage": 1.48,
  "timestamp": "2026-12-12T12:00:00Z"
}
```

The numeric values above are examples, not measured or calibrated results.

## 13. Suggested project structure

```text
forestwatch/
├── backend/
│   ├── main.py
│   ├── database.py
│   ├── sensor_api.py
│   ├── ai_engine.py
│   ├── fire_detection.py
│   ├── forest_analysis.py
│   └── alerts.py
├── esp32/
│   └── sensor_node.ino
├── arduino/
│   └── control_panel.ino
├── camera/
│   └── camera.py
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
└── requirements.txt
```

## 14. Build plan

### Phase 1 — Confirm components and power
- Read the ESP32 board markings and confirm its pin layout.
- Confirm the MQ-2 module's VCC/GND/AO/DO labels.
- Read the pump's rated voltage and current from its label or datasheet.
- Identify whether the pump is brushed DC, brushless DC, or AC.
- Identify the available MOSFET/relay/motor-driver module and its ratings.
- Check the ratings of all power adapters.

### Phase 2 — Test each board separately
- Test the Uno shield's buttons, LEDs, buzzer, DHT11, LDR, and LM35.
- Test the MQ-2 on a suitable 5 V supply and measure its analog output safely.
- Test ESP32 Wi-Fi and ADC input with a safe test voltage.
- Test the webcam on the Pi.
- Test the pump only after selecting and checking the correct driver and supply.

### Phase 3 — Connect the devices
- Send ESP32 readings to the Pi API.
- Send Uno readings to the Pi over USB serial.
- Add Pi-to-Uno status and control commands.
- Add timestamps, device IDs, validation, and basic error handling.

### Phase 4 — Build the dashboard
- Create the sensor and alert panels.
- Add the webcam view.
- Add a Leaflet map centred on the chosen Nepal pilot area.
- Add dated satellite imagery and a separate hotspot layer.
- Clearly distinguish live, historical, and illustrative data.

### Phase 5 — Add analysis and test
- Implement NDVI comparison or a simple vegetation-change workflow.
- Add weather context and an explainable risk indicator.
- Test with normal conditions and controlled, safe demonstrations.
- Record false alerts, missed alerts, sensor uptime, and response delay.
- Prepare a repeatable demo script.

## 15. What makes the project different

A map of fire hotspots alone would overlap with existing fire-monitoring services. The stronger project idea is to combine:

- Satellite-based vegetation-change context.
- Public satellite fire-hotspot information.
- Local IoT environmental measurements.
- A camera-based miniature demonstration.
- A local alert and verification workflow.
- A simple community-oriented dashboard for a selected pilot area.

The prototype should complement existing Nepal monitoring systems, not claim to replace them.

## 16. Success criteria for the hackathon prototype

A convincing prototype should demonstrate:

- Sensor readings arriving reliably at the Pi.
- The dashboard updating from actual readings.
- A clear alert triggered by a controlled test condition.
- The Uno's LEDs and buzzer responding correctly.
- The pump operating safely through a proper driver, if the hardware is suitable.
- A working webcam preview.
- A dated satellite comparison for one selected area.
- A hotspot layer with source and date information.
- Clear explanations of uncertainty and limitations.

Useful measurements include sensor uptime, message-delivery success, alert delay, precision/recall for any tested model, and the number of false alerts during controlled tests.

## 17. Decisions still required before final wiring

These details have not yet been confirmed:

1. Is the MQ-2 module the four-pin VCC/GND/AO/DO type?
2. What exact voltage and current are printed on the pump?
3. Is the pump brushed DC, brushless DC, or AC?
4. Which driver hardware is available (logic-level MOSFET module, relay module, L298N, or another driver)?
5. Is the ESP32 board a 30-pin or 38-pin DevKit, and what exact model is printed on it?
6. What are the voltage/current ratings printed on the power adapters?

Do not finalize or energize the pump circuit until these are known.

---

## Final project summary

**ForestWatch AI Nepal** will be a small integrated forest-monitoring prototype. Satellite imagery and public hotspot data will provide a view of possible forest changes across a selected Nepal pilot area. An ESP32 with an MQ-2 sensor and an Arduino Uno with the learning shield will collect local environmental readings. A Raspberry Pi 3 will act as the gateway, backend, webcam host, and dashboard server. The browser dashboard will combine maps, dated satellite comparisons, sensor readings, camera imagery, and alerts. A correctly driven miniature pump may demonstrate a local sprinkler response.

The central message is: **use satellite context to observe large areas, local sensors to add nearby evidence, and a clear dashboard to help people investigate possible risks—while treating automated detections as warnings that require verification.**

### the name we plan to use is forest-i

