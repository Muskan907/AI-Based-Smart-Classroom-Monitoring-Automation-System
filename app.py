"""
app.py  ─  Smart Classroom Flask API
OPTIMIZED for fast response + buzzer on motion
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import joblib
import numpy as np
import os
import time
from collections import deque
from datetime import datetime
import threading

app = Flask(__name__, static_folder="static")
CORS(app)

# ─── Load Models ──────────────────────────────────────────────────────────────
reg = None
clf = None
le  = None

def load_models():
    global reg, clf, le
    try:
        reg = joblib.load("model/attention_model.pkl")
        clf = joblib.load("model/grade_model.pkl")
        le  = joblib.load("model/label_encoder.pkl")
        print("✅ All models loaded")
    except Exception as e:
        print(f"⚠️  Model load failed: {e}")
        print("   Run: python train_model.py")

load_models()

# ─── In-Memory State ──────────────────────────────────────────────────────────
latest_data = {
    "temperature":     25.0,
    "humidity":        55.0,
    "light":           400.0,
    "noise":           40.0,
    "motion":          0,
    "hour_of_day":     12,
    "attention_score": 0.0,
    "attention_grade": "—",
    "fan_on":          False,
    "light_on":        False,
    "buzzer_on":       False,
    "status":          "waiting",
    "timestamp":       time.time()
}

history = deque(maxlen=100)  # Keep more history
history_lock = threading.Lock()

# ─── Automation Rules - FIXED ─────────────────────────────────────────────────
def decide_automation(score, temperature, humidity, light, noise, motion):
    """
    UPDATED RULES:
    - fan_on:    temperature > 30 OR humidity > 70 OR noise > 65
    - light_on:  light < 40
    - buzzer_on: motion detected OR score < 45  ✅ FIXED
    """
    fan_on    = bool(temperature > 30 or humidity > 70 or noise > 65)
    light_on  = bool(light < 40)
    buzzer_on = bool(motion == 1 or score < 45)  # ✅ BUZZER ON MOTION!
    
    return fan_on, light_on, buzzer_on

# ─── Prediction Function ──────────────────────────────────────────────────────
def predict(temperature, humidity, light, noise, motion, hour_of_day):
    features = np.array([[temperature, humidity, light, noise, motion, hour_of_day]])

    if reg is not None:
        score = float(reg.predict(features)[0])
        score = round(max(0.0, min(100.0, score)), 2)
    else:
        t_s = max(0, 1 - abs(temperature - 25) / 10)
        l_s = 1.0 if 300 <= light <= 700 else (0.5 if light < 300 else 0.6)
        n_s = 1.0 if noise < 40 else (0.6 if noise < 70 else 0.2)
        m_s = 1.0 if motion == 0 else 0.5  # Motion reduces score slightly
        h_s = max(0, 1 - abs(humidity - 55) / 45)
        score = round(100 * (0.25*t_s + 0.20*l_s + 0.20*n_s + 0.15*m_s + 0.10*h_s + 0.10), 2)

    if clf is not None and le is not None:
        grade_idx = int(clf.predict(features)[0])
        grade = le.inverse_transform([grade_idx])[0]
        proba = clf.predict_proba(features)[0]
        grade_proba = {le.classes_[i]: round(float(p)*100, 1) for i, p in enumerate(proba)}
    else:
        grade = "Good" if score >= 60 else ("Critical" if score < 40 else "Low")
        grade_proba = {}

    return score, grade, grade_proba

# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route("/sensor", methods=["POST"])
def receive_sensor():
    global latest_data
    try:
        data = request.get_json(force=True, silent=True)
        if not data:
            return jsonify({"error": "No JSON data"}), 400

        temperature  = float(data.get("temperature",  25.0))
        humidity     = float(data.get("humidity",     55.0))
        light        = float(data.get("light",       400.0))
        noise        = float(data.get("noise",        40.0))
        motion       = int  (data.get("motion",          0))
        hour_of_day  = int  (data.get("hour_of_day", datetime.now().hour))

        score, grade, grade_proba = predict(temperature, humidity, light, noise, motion, hour_of_day)
        
        # ✅ PASS motion parameter to automation
        fan_on, light_on, buzzer_on = decide_automation(
            score, temperature, humidity, light, noise, motion
        )

        # Handle manual overrides
        override = data.get('_override', {})
        if isinstance(override, dict):
            if 'light_on' in override: light_on = override['light_on']
            if 'fan_on' in override: fan_on = override['fan_on']
            if 'buzzer_on' in override: buzzer_on = override['buzzer_on']

        ts = time.time()
        latest_data = {
            "temperature":     temperature,
            "humidity":        humidity,
            "light":           light,
            "noise":           noise,
            "motion":          motion,
            "hour_of_day":     hour_of_day,
            "attention_score": score,
            "attention_grade": grade,
            "grade_proba":     grade_proba,
            "fan_on":          fan_on,
            "light_on":        light_on,
            "buzzer_on":       buzzer_on,
            "status":          "live",
            "timestamp":       ts
        }

        with history_lock:
            history.append({
                "time":            ts,
                "attention_score": score,
                "attention_grade": grade,
                "temperature":     temperature,
                "humidity":        humidity,
                "light":           light,
                "noise":           noise,
                "motion":          motion
            })

        # Fast logging
        motion_str = "🚶" if motion else "  "
        buzzer_str = "🔔" if buzzer_on else "  "
        print(f"[{datetime.now().strftime('%H:%M:%S')}] "
              f"Score={score:5.1f} {motion_str} {buzzer_str} | "
              f"T={temperature:4.1f}°C H={humidity:3.0f}% L={light:4.0f} N={noise:3.0f}dB M={motion}")

        return jsonify({
            "attention_score": score,
            "attention_grade": grade,
            "grade_proba":     grade_proba,
            "fan_on":          fan_on,
            "light_on":        light_on,
            "buzzer_on":       buzzer_on,
            "status":          "ok"
        }), 200

    except Exception as e:
        print(f"❌ Error in /sensor: {e}")
        return jsonify({"error": str(e)}), 400


@app.route("/status", methods=["GET"])
def get_status():
    return jsonify(latest_data)


@app.route("/history", methods=["GET"])
def get_history():
    with history_lock:
        return jsonify(list(history))


@app.route("/manual", methods=["POST"])
def manual():
    return receive_sensor()


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status":       "ok",
        "reg_loaded":   reg is not None,
        "clf_loaded":   clf is not None,
        "grade_classes": list(le.classes_) if le else []
    })


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


if __name__ == "__main__":
    print("🚀 Smart Classroom API → http://0.0.0.0:5000")
    print("⚡ Optimized for FAST updates (1s interval)")
    print("🔔 Buzzer activates on MOTION + low score")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)