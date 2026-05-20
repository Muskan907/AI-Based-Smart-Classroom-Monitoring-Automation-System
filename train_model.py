"""
train_model.py
Trains TWO models on your real dataset.csv:
  1. RandomForest Regressor  → predicts attention_score (0-100)
  2. RandomForest Classifier → predicts attention_grade  (Critical/Low/Good/Excellent)

Run once:  python train_model.py
Output:    model/attention_model.pkl
           model/grade_model.pkl
           model/label_encoder.pkl
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score, accuracy_score, classification_report
from sklearn.preprocessing import LabelEncoder
import joblib
import os

# ─── Load Dataset ─────────────────────────────────────────────────────────────
CSV_PATH = "dataset.csv"
df = pd.read_csv(CSV_PATH)
print(f"✅ Loaded dataset: {len(df):,} rows × {df.shape[1]} columns")

# ─── Features ────────────────────────────────────────────────────────────────
# NOTE: no co2 column in your dataset — pot maps to noise in ESP32 code
# hour_of_day is included because it's in your dataset
FEATURES = ['temperature', 'humidity', 'light', 'noise', 'motion', 'hour_of_day']

X = df[FEATURES]

# ─── Model 1: Attention Score Regressor ──────────────────────────────────────
y_score = df['attention_score']

Xtr, Xte, ytr, yte = train_test_split(X, y_score, test_size=0.2, random_state=42)

reg = RandomForestRegressor(n_estimators=150, random_state=42, n_jobs=-1)
reg.fit(Xtr, ytr)
preds = reg.predict(Xte)

mae = mean_absolute_error(yte, preds)
r2  = r2_score(yte, preds)
print(f"\n📊 Regression Model (attention_score)")
print(f"   MAE : {mae:.3f}")
print(f"   R²  : {r2:.4f}")

# Feature importances
fi = pd.Series(reg.feature_importances_, index=FEATURES).sort_values(ascending=False)
print("   Feature importances:")
for feat, imp in fi.items():
    bar = "█" * int(imp * 40)
    print(f"   {feat:<15} {bar} {imp:.3f}")

# ─── Model 2: Grade Classifier ───────────────────────────────────────────────
le = LabelEncoder()
y_grade = le.fit_transform(df['attention_grade'])

Xtr2, Xte2, ytr2, yte2 = train_test_split(X, y_grade, test_size=0.2, random_state=42)

clf = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
clf.fit(Xtr2, ytr2)
gpreds = clf.predict(Xte2)

acc = accuracy_score(yte2, gpreds)
print(f"\n🏷️  Classifier Model (attention_grade)")
print(f"   Accuracy: {acc:.4f}")
print(classification_report(yte2, gpreds, target_names=le.classes_))

# ─── Save Models ──────────────────────────────────────────────────────────────
os.makedirs("model", exist_ok=True)
joblib.dump(reg, "model/attention_model.pkl")
joblib.dump(clf, "model/grade_model.pkl")
joblib.dump(le,  "model/label_encoder.pkl")

print("✅ Saved:")
print("   model/attention_model.pkl")
print("   model/grade_model.pkl")
print("   model/label_encoder.pkl")
