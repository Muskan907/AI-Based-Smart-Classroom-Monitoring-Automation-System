# 🧠 Smart Classroom — Attention Monitor
### ESP32 + Wokwi → Flask ML API → Live Dashboard

---

## 📂 Folder Structure

```
backend/
├── train_model.py          ← Run ONCE to train on your dataset.csv
├── app.py                  ← Flask server (main)
├── requirements.txt
├── dataset.csv             ← Your 50k-row dataset (already here)
├── model/
│   ├── attention_model.pkl ← RandomForest Regressor (score 0-100)
│   ├── grade_model.pkl     ← RandomForest Classifier (grade)
│   └── label_encoder.pkl   ← Grade label encoder
└── static/
    └── index.html          ← Dashboard UI

esp32/
├── sketch.ino              ← Wokwi code (paste into editor)
└── diagram.json            ← Wokwi circuit (unchanged)
```

---

## ⚡ Run Order (do exactly this)

### 1 — Install dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 2 — Train models (run ONCE)
```bash
python train_model.py
```
Expected output:
```
MAE: ~1.85   R²: ~0.98
Grade Accuracy: ~0.93
✅ Saved model/attention_model.pkl + grade_model.pkl
```

### 3 — Start Flask server
```bash
python app.py
```
→ Running on http://0.0.0.0:5000

### 4 — Expose with a tunnel (pick one)

**Option A — ngrok (free account)**
```bash
ngrok http 5000
```
Copy: `https://abc123.ngrok-free.app`

**Option B — Cloudflare Tunnel (no account, most stable)**
```bash
# Install: https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/install-and-setup/
cloudflared tunnel --url http://localhost:5000
```

**Option C — LocalTunnel (no install needed)**
```bash
npx localtunnel --port 5000
```

### 5 — Update sketch.ino
Replace this line:
```cpp
const char* SERVER_URL = "https://YOUR_NGROK_URL.ngrok-free.app/sensor";
```
With your actual tunnel URL + `/sensor`

### 6 — Wokwi
1. Go to https://wokwi.com → New ESP32 project
2. Replace `diagram.json` content (no changes needed)
3. Paste `sketch.ino` into the code editor
4. Click ▶ Start Simulation
5. Watch Serial Monitor for: `✅ Score: 84.2  Grade: Excellent`

### 7 — Open Dashboard
Visit: http://localhost:5000  
(or your tunnel URL from phone/another device)

---

## 📊 Dataset Columns Used

| Column | Used For |
|--------|---------|
| `temperature` | Feature → score prediction |
| `humidity` | Feature → score prediction |
| `light` | Feature → score prediction |
| `noise` | Feature → score prediction |
| `motion` | Feature → score prediction |
| `hour_of_day` | Feature → score prediction |
| `attention_score` | Regression target |
| `attention_grade` | Classification target |
| `fan_on` | Automation rule reference |
| `light_on` | Automation rule reference |
| `buzzer_on` | Automation rule reference |

> Note: Your dataset has NO `co2` column, so the potentiometer (GPIO 35) maps to **noise** only.

---

## 🤖 Automation Logic (reverse-engineered from dataset)

| Condition | Action |
|-----------|--------|
| `temperature > 30` OR `humidity > 70` OR `noise > 65` | 🌀 LED2 (Fan) ON |
| `light < 40 lux` | 💡 LED1 (Light) ON |
| `score < 45` (Critical/Low boundary) | 🔔 Buzzer ON |

---

## 🌐 API Endpoints

| Endpoint | Method | Payload | Response |
|----------|--------|---------|----------|
| `/sensor` | POST | `{temperature, humidity, light, noise, motion, hour_of_day}` | `{attention_score, attention_grade, grade_proba, fan_on, light_on, buzzer_on}` |
| `/status` | GET | — | Latest reading |
| `/history` | GET | — | Last 50 readings |
| `/manual` | POST | Same as `/sensor` | Same as `/sensor` |
| `/health` | GET | — | Model status |

---

## 🔁 Data Flow

```
Wokwi Simulator (browser)
  └── ESP32 sketch reads: DHT22, LDR, PIR, Potentiometer
        │
        │  HTTP POST /sensor  { temperature, humidity, light, noise, motion, hour_of_day }
        ▼
  ngrok / cloudflared tunnel
        │
        ▼
  Flask app.py
    ├── RandomForest Regressor  → attention_score (0–100)
    ├── RandomForest Classifier → attention_grade (Critical/Low/Good/Excellent)
    └── Rule engine             → fan_on, light_on, buzzer_on
        │
        ├── Response JSON → ESP32 → controls LED1, LED2, Buzzer
        │
        └── /status endpoint ← Dashboard polls every 2s
                                    └── index.html renders live
```

---

## ❓ Troubleshooting

| Problem | Fix |
|---------|-----|
| `Model not found` error | Run `python train_model.py` first |
| `HTTP -1` in Wokwi serial | ngrok URL wrong or tunnel not running |
| Score stays 0 on dashboard | Click "SEND TO MODEL" to test manually first |
| Grade proba all blank | Model loaded OK — data not sent yet |
| Wokwi WiFi fails | SSID must be `Wokwi-GUEST`, password `""` |
