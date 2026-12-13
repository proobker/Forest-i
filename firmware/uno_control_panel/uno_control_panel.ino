// forest-i Arduino Uno control panel (Einstronic 9-in-1 shield) <-> Raspberry Pi over USB serial 115200
//
// Uno -> Pi, one JSON line every 2 s:  {"dev":"UNO_PANEL","t":24.0,"h":55,"lm35":25.1,"ldr":512,"gas":310,"pump":0}
//          events:                     {"evt":"sw1"}  {"evt":"sw2"}  {"evt":"pump_off"}  {"evt":"boot"}
// Pi -> Uno commands (one per line):   ALERT 0|1   PUMP <ms>   STOP   BUZZ <ms>   RGB R|G|B|Y|O   PING
//
// SW1 = acknowledge alerts (field team saw it).  SW2 = "fire observed" human report.
// D7 goes to a MOSFET or relay driver for the pump, never straight to the pump. Pump runs are capped here
// as well as on the Pi, and always switch off on their own.
//
// MQ-2 gas sensor: AO -> A3, VCC -> 5V, GND -> GND (the Uno runs on 5 V, so no divider needed).
//
// Library: "DHT sensor library" by Adafruit (Library Manager).

#include <DHT.h>

const uint8_t SW1 = 2, SW2 = 3, DHT_PIN = 4, BUZZER = 5, PUMP = 7;
const uint8_t RGB_R = 9, RGB_G = 10, RGB_B = 11, LED2 = 12, LED1 = 13;
const uint8_t LDR = A1, LM35 = A2, MQ2 = A3;
const bool RGB_ACTIVE_LOW = false;     // check your shield's RGB LED polarity and flip if colours invert
const unsigned long PUMP_MAX_MS = 10000;

DHT dht(DHT_PIN, DHT11);
bool alertOn = false;
unsigned long pumpUntil = 0, buzzUntil = 0, lastSend = 0;
char line[32];
uint8_t len = 0;

void rgb(bool r, bool g, bool b) {
  digitalWrite(RGB_R, r ^ RGB_ACTIVE_LOW);
  digitalWrite(RGB_G, g ^ RGB_ACTIVE_LOW);
  digitalWrite(RGB_B, b ^ RGB_ACTIVE_LOW);
}

void pumpOff() {
  if (digitalRead(PUMP)) Serial.println(F("{\"evt\":\"pump_off\"}"));
  digitalWrite(PUMP, LOW);
  digitalWrite(LED2, LOW);
  pumpUntil = 0;
}

void handle(char* cmd) {
  if (!strncmp(cmd, "ALERT ", 6)) {
    alertOn = cmd[6] == '1';
    if (!alertOn) { digitalWrite(BUZZER, LOW); digitalWrite(LED1, LOW); }
  } else if (!strncmp(cmd, "PUMP ", 5)) {
    unsigned long ms = min((unsigned long)atol(cmd + 5), PUMP_MAX_MS);
    if (ms > 0) { digitalWrite(PUMP, HIGH); digitalWrite(LED2, HIGH); pumpUntil = millis() + ms; }
  } else if (!strcmp(cmd, "STOP")) {
    pumpOff();
  } else if (!strncmp(cmd, "BUZZ ", 5)) {
    buzzUntil = millis() + min(atol(cmd + 5), 3000L);
    digitalWrite(BUZZER, HIGH);
  } else if (!strncmp(cmd, "RGB ", 4)) {
    char c = cmd[4];
    rgb(c == 'R' || c == 'Y', c == 'G' || c == 'Y', c == 'B');
  } else if (!strcmp(cmd, "PING")) {
    Serial.println(F("{\"evt\":\"pong\"}"));
  }
}

bool pressed(uint8_t pin, bool& was) {   // edge detect with crude debounce; shield buttons pull LOW
  bool now = digitalRead(pin) == LOW;
  bool edge = now && !was;
  was = now;
  if (edge) delay(30);
  return edge;
}

void setup() {
  Serial.begin(115200);
  pinMode(SW1, INPUT_PULLUP);
  pinMode(SW2, INPUT_PULLUP);
  const uint8_t outs[] = {BUZZER, PUMP, RGB_R, RGB_G, RGB_B, LED1, LED2};
  for (uint8_t p : outs) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  dht.begin();
  rgb(false, true, false);
  Serial.println(F("{\"evt\":\"boot\"}"));
}

void loop() {
  unsigned long now = millis();

  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (len) { line[len] = 0; handle(line); len = 0; }
    } else if (len < sizeof(line) - 1) {
      line[len++] = c;
    }
  }

  if (pumpUntil && (long)(now - pumpUntil) >= 0) pumpOff();
  if (buzzUntil && (long)(now - buzzUntil) >= 0) { buzzUntil = 0; if (!alertOn) digitalWrite(BUZZER, LOW); }

  // Alert pattern: red RGB, LED1 blinking, short beep every 2 s. Normal: green.
  if (alertOn) {
    bool phase = (now / 250) % 8 == 0;
    rgb(true, false, false);
    digitalWrite(LED1, (now / 300) % 2);
    if (!buzzUntil) digitalWrite(BUZZER, phase);
  }

  static bool w1 = false, w2 = false;
  if (pressed(SW1, w1)) Serial.println(F("{\"evt\":\"sw1\"}"));
  if (pressed(SW2, w2)) Serial.println(F("{\"evt\":\"sw2\"}"));

  if (now - lastSend >= 2000) {
    lastSend = now;
    float t = dht.readTemperature(), h = dht.readHumidity();
    float lm35 = analogRead(LM35) * (5000.0 / 1023.0) / 10.0;   // 10 mV per °C
    Serial.print(F("{\"dev\":\"UNO_PANEL\",\"t\":"));
    if (isnan(t)) Serial.print(F("null")); else Serial.print(t, 1);
    Serial.print(F(",\"h\":"));
    if (isnan(h)) Serial.print(F("null")); else Serial.print(h, 0);
    Serial.print(F(",\"lm35\":")); Serial.print(lm35, 1);
    Serial.print(F(",\"ldr\":")); Serial.print(analogRead(LDR));
    Serial.print(F(",\"gas\":")); Serial.print(analogRead(MQ2));
    Serial.print(F(",\"pump\":")); Serial.print(digitalRead(PUMP));
    Serial.println('}');
    if (!alertOn) rgb(false, true, false);
  }
}
