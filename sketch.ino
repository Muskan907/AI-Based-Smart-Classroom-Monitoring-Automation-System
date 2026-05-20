#include <WiFi.h>
#include <HTTPClient.h>
#include <DHT.h>
#include <ArduinoJson.h>

// ─── WiFi (Wokwi built-in) ───────────────────────────────────────────────────
const char* ssid     = "Wokwi-GUEST";
const char* password = "";

// ─── ⚠️ Paste your ngrok / localtunnel / cloudflared URL here ────────────────
const char* SERVER_URL = "https://geometric-salutary-banker.ngrok-free.dev/sensor";

// ─── Pin Definitions (matches your diagram.json — UNCHANGED) ─────────────────
#define DHT_PIN     4       // DHT22 data
#define DHT_TYPE    DHT22
#define LDR_PIN     34      // LDR digital out → maps to lux
#define PIR_PIN     5       // PIR OUT → motion (0/1)
#define POT_PIN     35      // Potentiometer → maps to noise (30-100 dB)

// Actuator outputs (diagram unchanged)
#define LED_LIGHT   12      // Red LED labelled "Light"
#define LED_FAN     13      // Red LED labelled "fan"
#define BUZZER_PIN  14      // Buzzer

DHT dht(DHT_PIN, DHT_TYPE);

unsigned long lastSend = 0;
const unsigned long INTERVAL = 3000; // ms between readings

// ─── Helpers ──────────────────────────────────────────────────────────────────
int getHour() {
  // Wokwi has no RTC — simulate hour based on millis cycling through a day
  // 1 real second = 1 simulated minute → full day in 24 real minutes
  unsigned long totalSec = millis() / 1000;
  int simHour = 8 + (totalSec / 60) % 9; // cycles 8→16 (school hours)
  return simHour;
}

void controlActuators(bool lightOn, bool fanOn, bool buzzerOn) {
  digitalWrite(LED_LIGHT, lightOn  ? HIGH : LOW);
  digitalWrite(LED_FAN,   fanOn    ? HIGH : LOW);

  if (buzzerOn) {
    digitalWrite(BUZZER_PIN, HIGH);
    delay(150);
    digitalWrite(BUZZER_PIN, LOW);
  } else {
    digitalWrite(BUZZER_PIN, LOW);
  }
}

void setup() {
  Serial.begin(115200);
  dht.begin();

  pinMode(LDR_PIN,    INPUT);
  pinMode(PIR_PIN,    INPUT);
  pinMode(POT_PIN,    INPUT);
  pinMode(LED_LIGHT,  OUTPUT);
  pinMode(LED_FAN,    OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  Serial.println("╔══════════════════════════════╗");
  Serial.println("║  Smart Classroom Monitor     ║");
  Serial.println("╚══════════════════════════════╝");

  WiFi.begin(ssid, password);
  Serial.print("Connecting WiFi");
  int tries = 0;
  while (WiFi.status() != WL_CONNECTED && tries < 25) {
    delay(400); Serial.print("."); tries++;
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n✅ WiFi OK — " + WiFi.localIP().toString());
  } else {
    Serial.println("\n⚠️  WiFi failed — offline mode");
  }
}

void loop() {
  unsigned long now = millis();
  if (now - lastSend < INTERVAL) return;
  lastSend = now;

  // ── Sensor Reads ────────────────────────────────────────────────────────────
  float temperature = dht.readTemperature();
  float humidity    = dht.readHumidity();
  if (isnan(temperature)) temperature = 25.0;
  if (isnan(humidity))    humidity    = 55.0;

  // LDR digital out: 0 = dark room → ~20 lux, 1 = lit room → ~500 lux
  // (Matches your dataset: light range ~14–100 lux for dark, 50–90 for dim)
  int ldrRaw = digitalRead(LDR_PIN);
  float light = ldrRaw == 0 ? 18.0 : 65.0;

  // PIR: 0=no motion, 1=motion
  int motion = digitalRead(PIR_PIN);

  // Potentiometer (0–4095) → noise 30–100 dB
  int potRaw  = analogRead(POT_PIN);
  float noise = map(potRaw, 0, 4095, 30, 100);

  // Hour of day (simulated school hours 8–16)
  int hour_of_day = getHour();

  // ── Serial Print ────────────────────────────────────────────────────────────
  Serial.println("─────────────────────────────────");
  Serial.printf("Hour:      %d\n",         hour_of_day);
  Serial.printf("Temp:      %.1f °C\n",    temperature);
  Serial.printf("Humidity:  %.1f %%\n",    humidity);
  Serial.printf("Light:     %.0f lux\n",   light);
  Serial.printf("Noise:     %.0f dB\n",    noise);
  Serial.printf("Motion:    %s\n",         motion ? "YES" : "NO");

  // ── HTTP POST ────────────────────────────────────────────────────────────────
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("⚠️  No WiFi — skipping send");
    return;
  }

  HTTPClient http;
  http.begin(SERVER_URL);
  http.addHeader("Content-Type", "application/json");

  StaticJsonDocument<256> doc;
  doc["temperature"]  = temperature;
  doc["humidity"]     = humidity;
  doc["light"]        = light;
  doc["noise"]        = noise;
  doc["motion"]       = motion;
  doc["hour_of_day"]  = hour_of_day;

  String payload;
  serializeJson(doc, payload);

  int httpCode = http.POST(payload);

  if (httpCode == 200) {
    String resp = http.getString();
    Serial.println("← Server: " + resp);

    StaticJsonDocument<512> r;
    deserializeJson(r, resp);

    float score   = r["attention_score"];
    String grade  = r["attention_grade"].as<String>();
    bool  lightOn = r["light_on"];
    bool  fanOn   = r["fan_on"];
    bool  buzzOn  = r["buzzer_on"];

    controlActuators(lightOn, fanOn, buzzOn);

    Serial.printf("✅ Score: %.1f  Grade: %s\n", score, grade.c_str());
    Serial.printf("   Light: %s | Fan: %s | Buzzer: %s\n",
      lightOn ? "ON" : "OFF",
      fanOn   ? "ON" : "OFF",
      buzzOn  ? "ON" : "OFF"
    );
  } else {
    Serial.printf("❌ HTTP %d\n", httpCode);
  }

  http.end();
}
