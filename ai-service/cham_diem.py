"""Chấm điểm thử một hoặc nhiều URL từ dòng lệnh, không cần gửi thư.

Ví dụ:
  docker exec ai-service python cham_diem.py http://paypa1-login.top/ https://www.doitac.lab/
In ra điểm, vùng quyết định theo T1/T2 và 16 đặc trưng của từng URL.
Dùng để chọn URL cho thư mẫu KB02 (vùng quarantine) và KB03 (vùng block).
"""
import sys

from features import FEATURE_NAMES, extract
from main import THRESHOLDS, score_urls
from urlnorm import normalize_url

if len(sys.argv) < 2:
    sys.exit("Cách dùng: python cham_diem.py <url> [url ...]")

t1, t2 = THRESHOLDS["t1"], THRESHOLDS["t2"]
print(f"T1 = {t1:.4f}, T2 = {t2:.4f}")
urls = [normalize_url(u) or u for u in sys.argv[1:]]
for url, score in zip(urls, score_urls(urls)):
    verdict = "block" if score >= t2 else "quarantine" if score >= t1 else "allow"
    print(f"\n{url}\n  score = {score:.4f}  ->  {verdict}")
    for name, value in zip(FEATURE_NAMES, extract(url)):
        print(f"  {name:20s} {round(value, 4)}")
