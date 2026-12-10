"""Luồng huấn luyện của module AI (mục 2.3, Hình 2.4).

Chạy bằng:  docker compose run --rm ai-train
Hoặc chạy bằng Python trên máy thật, đặt PYTHONPATH, DATA_FILE, MODEL_DIR (HDTH.md mục 3.1).
Đầu vào :   /data/PhiUSIIL_Phishing_URL_Dataset.csv  (thư mục data/ trên máy)
Đầu ra  :   /model (thư mục ai-service/model/ trên máy)
    model.joblib            mô hình Random Forest + danh sách đặc trưng
    thresholds.json         hai ngưỡng T1, T2 chọn trên tập kiểm định
    metrics.json            số liệu làm sạch, chia tập, chỉ số trên tập kiểm tra
    bao-cao-huan-luyen.txt  bản tóm tắt dễ đọc của metrics.json
    pr-kiem-dinh.csv        precision, recall theo từng ngưỡng trên tập kiểm định
"""
import json
import os
import sys
import time

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import train_test_split

from features import FEATURE_NAMES, extract
from urlnorm import normalize_url

DATA = os.environ.get("DATA_FILE", "/data/PhiUSIIL_Phishing_URL_Dataset.csv")
OUT = os.environ.get("MODEL_DIR", "/model")
SEED = 42                 # cố định để chạy lại cho cùng kết quả
PCN5_PRECISION = 0.98     # chỉ tiêu: precision tại T2 >= 0,98
PCN6_RECALL = 0.95        # chỉ tiêu: recall tại T1 >= 0,95
# Mức precision dùng để chọn ngưỡng trên tập kiểm định. Với 16 đặc trưng, recall
# trên 0,95 ở gần như mọi mức ngưỡng, nên hai ngưỡng được chọn theo precision:
# T1 theo đúng mức của PCN5, T2 chặt hơn vì thư bị chặn không ai xem lại.
PRECISION_T1 = 0.98
PRECISION_T2 = 0.999


def metrics_at(y, score, t):
    """Precision, recall, FPR và ma trận nhầm lẫn khi coi score >= t là phishing.
    Giữ nguyên giá trị (không làm tròn) để so với chỉ tiêu cho chính xác."""
    pred = (score >= t).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "threshold": float(t),
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "fpr": fp / (fp + tn) if fp + tn else None,
        "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
    }


def rounded(m):
    """Bản làm tròn 4 chữ số để ghi ra tệp và in ra màn hình."""
    return {k: (round(float(v), 4) if isinstance(v, float) else v) for k, v in m.items()}


def choose_thresholds(y, score):
    """T1 = ngưỡng nhỏ nhất có precision >= 0,98; T2 = ngưỡng nhỏ nhất có precision >= 0,999."""
    rows = [metrics_at(y, score, t) for t in np.unique(score)]
    def smallest(p):
        ok = [r["threshold"] for r in rows if r["precision"] is not None and r["precision"] >= p]
        return min(ok) if ok else None
    t1, t2 = smallest(PRECISION_T1), smallest(PRECISION_T2)
    if t1 is None or t2 is None or not t1 < t2:
        sys.exit("Không tìm được cặp ngưỡng T1 < T2 trên tập kiểm định. Xem pr-kiem-dinh.csv.")
    return t1, t2, rows


def main():
    t_start = time.time()
    os.makedirs(OUT, exist_ok=True)
    info = {"seed": SEED, "versions": {
        "python": sys.version.split()[0], "scikit-learn": sklearn.__version__,
        "numpy": np.__version__, "pandas": pd.__version__}}

    # 1. Đọc dữ liệu, chỉ lấy cột URL và label; đảo nhãn để 1 = phishing
    df = pd.read_csv(DATA, usecols=["URL", "label"])
    info["raw"] = {"total": len(df), "legit": int((df.label == 1).sum()), "phishing": int((df.label == 0).sum())}
    df["y"] = 1 - df["label"]

    # 2. Chuẩn hóa URL giống AI Milter, loại URL lỗi, URL mang hai nhãn, URL trùng
    df["url"] = df["URL"].map(normalize_url)
    n_invalid = int(df["url"].isna().sum())
    df = df.dropna(subset=["url"])
    n_label = df.groupby("url")["y"].nunique()
    conflict = set(n_label[n_label > 1].index)
    df = df[~df["url"].isin(conflict)]
    before = len(df)
    df = df.drop_duplicates(subset=["url"])
    info["cleaning"] = {
        "invalid_url": n_invalid,
        "conflicting_label_urls": len(conflict),
        "duplicates_removed": before - len(df),
        "after_cleaning": len(df),
        "legit": int((df.y == 0).sum()),
        "phishing": int((df.y == 1).sum()),
    }

    # 3. Cân bằng: lấy ngẫu nhiên lớp hợp lệ cho bằng số URL phishing
    phish = df[df.y == 1]
    legit = df[df.y == 0].sample(n=len(phish), random_state=SEED)
    df = pd.concat([phish, legit]).sample(frac=1, random_state=SEED).reset_index(drop=True)
    info["balanced"] = {"total": len(df), "per_class": len(phish)}

    # 4. Chia 70/15/15, giữ tỷ lệ hai lớp trong mỗi tập
    train, rest = train_test_split(df, test_size=0.30, stratify=df.y, random_state=SEED)
    val, test = train_test_split(rest, test_size=0.50, stratify=rest.y, random_state=SEED)
    info["split"] = {"train": len(train), "validation": len(val), "test": len(test)}
    print("Sau làm sạch:", info["cleaning"], "| Chia tập:", info["split"], flush=True)

    # 5. Trích 16 đặc trưng
    def X(part):
        return np.array([extract(u) for u in part["url"]], dtype=float)
    X_train, X_val, X_test = X(train), X(val), X(test)
    y_train, y_val, y_test = train.y.values, val.y.values, test.y.values

    # 6. Huấn luyện Random Forest, tham số mặc định của scikit-learn (100 cây)
    model = RandomForestClassifier(random_state=SEED, n_jobs=-1)
    model.fit(X_train, y_train)
    info["model"] = {"type": "RandomForestClassifier", "n_estimators": model.n_estimators,
                     "max_features": str(model.max_features)}
    info["feature_importance"] = {n: round(float(v), 4) for n, v in
                                  sorted(zip(FEATURE_NAMES, model.feature_importances_), key=lambda x: -x[1])}

    # 7. Chọn T1, T2 trên tập kiểm định (theo precision, xem PRECISION_T1, PRECISION_T2)
    s_val = model.predict_proba(X_val)[:, 1]
    t1, t2, rows = choose_thresholds(y_val, s_val)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "pr-kiem-dinh.csv"), index=False, float_format="%.6f")
    info["thresholds"] = {"t1": t1, "t2": t2}
    info["validation"] = {"at_t1": rounded(metrics_at(y_val, s_val, t1)),
                          "at_t2": rounded(metrics_at(y_val, s_val, t2))}

    # 8. Giữ cố định T1, T2 và đo trên tập kiểm tra (PCN5, PCN6)
    s_test = model.predict_proba(X_test)[:, 1]
    at_t1, at_t2 = metrics_at(y_test, s_test, t1), metrics_at(y_test, s_test, t2)
    info["test"] = {"at_t1": rounded(at_t1), "at_t2": rounded(at_t2),
                    "PCN5_precision_at_T2>=0.98": bool(at_t2["precision"] >= PCN5_PRECISION),
                    "PCN6_recall_at_T1>=0.95": bool(at_t1["recall"] >= PCN6_RECALL)}
    # Phân bố quyết định trên tập kiểm tra theo Bảng 2.7
    band = np.where(s_test >= t2, "block", np.where(s_test >= t1, "quarantine", "allow"))
    info["test"]["bands"] = {
        lbl: {b: int(((band == b) & (y_test == yv)).sum()) for b in ("allow", "quarantine", "block")}
        for lbl, yv in (("legit", 0), ("phishing", 1))}

    # 9. Lưu kết quả
    joblib.dump({"model": model, "features": FEATURE_NAMES,
                 "sklearn_version": sklearn.__version__}, os.path.join(OUT, "model.joblib"), compress=3)
    with open(os.path.join(OUT, "thresholds.json"), "w", encoding="utf-8") as f:
        json.dump({"t1": t1, "t2": t2}, f, indent=2)
    info["train_seconds"] = round(time.time() - t_start, 1)
    with open(os.path.join(OUT, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
    write_summary(info)
    print(open(os.path.join(OUT, "bao-cao-huan-luyen.txt"), encoding="utf-8").read())


def write_summary(info):
    c, s, th, te = info["cleaning"], info["split"], info["thresholds"], info["test"]
    lines = [
        "KẾT QUẢ HUẤN LUYỆN MÔ HÌNH RANDOM FOREST",
        f"Phiên bản: {info['versions']}",
        "",
        f"Dữ liệu gốc: {info['raw']['total']} URL ({info['raw']['legit']} hợp lệ, {info['raw']['phishing']} phishing)",
        f"URL không hợp lệ bị loại: {c['invalid_url']}",
        f"URL mang cả hai nhãn bị loại: {c['conflicting_label_urls']}",
        f"URL trùng bị loại: {c['duplicates_removed']}",
        f"Còn lại sau làm sạch: {c['after_cleaning']} ({c['legit']} hợp lệ, {c['phishing']} phishing)",
        f"Sau cân bằng: {info['balanced']['total']} URL, mỗi lớp {info['balanced']['per_class']}",
        f"Chia tập: huấn luyện {s['train']}, kiểm định {s['validation']}, kiểm tra {s['test']}",
        "",
        f"Ngưỡng chọn trên tập kiểm định: T1 = {th['t1']:.4f}, T2 = {th['t2']:.4f}"
        f"  (giá trị đầy đủ trong thresholds.json)",
        f"  T1: ngưỡng nhỏ nhất có precision >= {PRECISION_T1}; T2: ngưỡng nhỏ nhất có precision >= {PRECISION_T2}",
        "",
        "Trên tập kiểm tra:",
        f"  Tại T2: precision = {te['at_t2']['precision']}, recall = {te['at_t2']['recall']}, FPR = {te['at_t2']['fpr']}"
        f"  (TP={te['at_t2']['tp']}, FP={te['at_t2']['fp']}, FN={te['at_t2']['fn']}, TN={te['at_t2']['tn']})",
        f"  Tại T1: precision = {te['at_t1']['precision']}, recall = {te['at_t1']['recall']}, FPR = {te['at_t1']['fpr']}"
        f"  (TP={te['at_t1']['tp']}, FP={te['at_t1']['fp']}, FN={te['at_t1']['fn']}, TN={te['at_t1']['tn']})",
        f"  PCN5 (precision tại T2 >= 0,98): {'ĐẠT' if te['PCN5_precision_at_T2>=0.98'] else 'KHÔNG ĐẠT'}",
        f"  PCN6 (recall tại T1 >= 0,95): {'ĐẠT' if te['PCN6_recall_at_T1>=0.95'] else 'KHÔNG ĐẠT'}",
        f"  Phân bố quyết định: {te['bands']}",
        "",
        "Độ quan trọng của đặc trưng:",
    ] + [f"  {k}: {v}" for k, v in info["feature_importance"].items()] + [
        "", f"Thời gian chạy: {info['train_seconds']} giây"]
    with open(os.path.join(OUT, "bao-cao-huan-luyen.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
