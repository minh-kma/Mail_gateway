"""AI Service: chấm điểm phishing cho URL bằng mô hình Random Forest.

API:
  GET  /health   -> trạng thái dịch vụ, T1, T2
  POST /predict  -> nhận {"urls": [...]}, trả điểm 0..1 cho từng URL
Mô hình và ngưỡng được nạp một lần khi khởi động, từ thư mục MODEL_DIR (/model).
"""
import json
import os

import joblib
import numpy as np
from fastapi import FastAPI
from pydantic import BaseModel, Field

from features import FEATURE_NAMES, extract

MODEL_DIR = os.environ.get("MODEL_DIR", "/model")
MODEL_FILE = os.path.join(MODEL_DIR, "model.joblib")
THRESHOLD_FILE = os.path.join(MODEL_DIR, "thresholds.json")

if not os.path.exists(MODEL_FILE):
    raise SystemExit(f"Không thấy {MODEL_FILE}. Chạy huấn luyện trước: docker compose run --rm ai-train")

bundle = joblib.load(MODEL_FILE)
if bundle["features"] != FEATURE_NAMES:
    raise SystemExit("Danh sách đặc trưng trong model.joblib khác features.py. Hãy huấn luyện lại.")
model = bundle["model"]
model.n_jobs = 1  # mỗi yêu cầu chỉ có vài URL, chạy một luồng nhanh hơn
with open(THRESHOLD_FILE, encoding="utf-8") as f:
    THRESHOLDS = json.load(f)

app = FastAPI(title="AI Service - chấm điểm URL phishing")


class PredictRequest(BaseModel):
    urls: list[str] = Field(..., max_length=200)


def score_urls(urls):
    if not urls:
        return []
    X = np.array([extract(u) for u in urls], dtype=float)
    # Không làm tròn điểm: AI Milter so trực tiếp với T1, T2
    return [float(s) for s in model.predict_proba(X)[:, 1]]


@app.get("/health")
def health():
    return {"status": "ok", "model": "RandomForestClassifier",
            "n_features": len(FEATURE_NAMES), "t1": THRESHOLDS["t1"], "t2": THRESHOLDS["t2"]}


@app.post("/predict")
def predict(req: PredictRequest):
    scores = score_urls(req.urls)
    return {
        "scores": [{"url": u, "score": s} for u, s in zip(req.urls, scores)],
        "max_score": max(scores) if scores else 0.0,
        "t1": THRESHOLDS["t1"],
        "t2": THRESHOLDS["t2"],
    }
