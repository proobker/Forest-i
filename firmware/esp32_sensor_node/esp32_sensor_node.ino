// forest-i ESP32 MQ-2 wireless node -> Raspberry Pi  (POST /api/sensor, JSON, every 2 s)
//
// Wiring (confirm on YOUR module/board first):
//   MQ-2 VCC -> stable 5 V supply   MQ-2 GND -> GND (common with ESP32)
//   MQ-2 AO  -> 10k -> junction -> 20k -> GND ; junction -> GPIO34   (5 V scaled to ~3.33 V)
//   MQ-2 DO  -> not connected
// Never feed 5 V straight into an ESP32 pin.
//
// Copy secrets.example.h to secrets.h and fill in Wi-Fi + Pi address. secrets.h is git-ignored.

#include <WiFi.h>
#include <HTTPClient.h>
#include "secrets.h"   // WIFI_SSID, WIFI_PASS, PI_URL e.g. "http://192.168.1.50:8000/api/sensor"

const char* DEVICE_ID = "ESP32_MQ2_01";
const int GAS_PIN = 34;          // input-only ADC1 pin (works while Wi-Fi is on, unlike ADC2)
const int LED_PIN = 2;           // on-board LED on most DevKits
const uint32_t PERIOD_MS = 2000;

void connectWifi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) {
    digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    delay(250);
  }
  digitalWrite(LED_PIN, LOW);
  Serial.printf("WiFi %s  IP %s\n", WiFi.status() == WL_CONNECTED ? "ok" : "FAILED",
                WiFi.localIP().toString().c_str());
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(GAS_PIN, ADC_11db);   // ~0-3.3 V range
  connectWifi();
}

void loop() {
  static uint32_t last = 0;
  if (millis() - last < PERIOD_MS) return;
  last = millis();

  // Average 32 samples: the ESP32 ADC is noisy.
  uint32_t raw = 0, mv = 0;
  for (int i = 0; i < 32; i++) { raw += analogRead(GAS_PIN); mv += analogReadMilliVolts(GAS_PIN); }
  raw /= 32; mv /= 32;

  connectWifi();
  if (WiFi.status() != WL_CONNECTED) return;

  char body[200];
  // gas_voltage = voltage at the ESP32 pin (after divider), NOT ppm. Pi learns a baseline.
  snprintf(body, sizeof(body),
           "{\"device_id\":\"%s\",\"gas_raw\":%lu,\"gas_voltage\":%.3f,\"rssi\":%d,\"uptime_s\":%lu}",
           DEVICE_ID, (unsigned long)raw, mv / 1000.0, WiFi.RSSI(), millis() / 1000);

  HTTPClient http;
  http.setTimeout(3000);
  http.begin(PI_URL);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(body);
  http.end();
  Serial.printf("%s -> %d\n", body, code);
  if (code == 200) { digitalWrite(LED_PIN, HIGH); delay(30); digitalWrite(LED_PIN, LOW); }
}
