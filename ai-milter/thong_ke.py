"""Thống kê nhật ký quyết định của AI Milter (số liệu cho Chương 3).

Chạy:  docker exec ai-milter python3 thong_ke.py            (toàn bộ nhật ký)
       docker exec ai-milter python3 thong_ke.py --cuoi 30   (chỉ 30 dòng cuối)
In ra số thư theo quyết định và theo ai_status, độ trễ trung bình, p50, p95, lớn nhất
(PCN3: p95 không quá 2000 ms).
"""
import json
import math
import sys
from collections import Counter

LOG_FILE = "/var/log/ai-milter/decisions.jsonl"


def percentile(values, p):
    """Phân vị theo phương pháp nearest-rank."""
    if not values:
        return None
    s = sorted(values)
    return s[max(0, math.ceil(p / 100 * len(s)) - 1)]


def main():
    with open(LOG_FILE, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    if "--cuoi" in sys.argv:
        rows = rows[-int(sys.argv[sys.argv.index("--cuoi") + 1]):]
    if not rows:
        sys.exit("Chưa có dòng nhật ký nào.")

    lat = [r["latency_ms"] for r in rows]
    print(f"Số thư: {len(rows)}  (từ {rows[0]['time']} đến {rows[-1]['time']})")
    print("Theo quyết định:", dict(Counter(r["verdict"] for r in rows)))
    print("Theo ai_status:", dict(Counter(r["ai_status"].split(";")[0] for r in rows)))
    print(f"Độ trễ (ms): trung bình {sum(lat) / len(lat):.1f}, p50 {percentile(lat, 50)}, "
          f"p95 {percentile(lat, 95)}, lớn nhất {max(lat)}")
    print("PCN3 (p95 <= 2000 ms):", "ĐẠT" if percentile(lat, 95) <= 2000 else "KHÔNG ĐẠT")


if __name__ == "__main__":
    main()
