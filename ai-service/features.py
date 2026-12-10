"""Khối trích đặc trưng: 16 đặc trưng tính từ toàn bộ URL (Bảng 2.6).

F1 đến F9 và F11 tính trên tên máy (đã bỏ scheme, www., cổng, phần trước @).
F10 và F12 đến F16 tính trên toàn bộ URL đã chuẩn hóa: scheme, www., đường dẫn, tham số.

Dùng chung cho luồng huấn luyện (train.py) và luồng chấm điểm (main.py),
nên cùng một URL luôn cho ra cùng một vectơ đặc trưng.
"""
import math
from collections import Counter
from urllib.parse import urlsplit

from rapidfuzz.distance import Levenshtein

from lists import BRANDS, KEYWORDS, SECOND_LEVEL, SHORTENERS, SUSPICIOUS_TLDS
from urlnorm import is_ip, normalize_url, split_host

FEATURE_NAMES = [
    "F1_host_length",       # độ dài tên máy
    "F2_num_dots",          # số dấu chấm (số tên miền con)
    "F3_num_hyphens",       # số dấu gạch ngang
    "F4_digit_ratio",       # tỷ lệ chữ số
    "F5_entropy",           # entropy Shannon
    "F6_is_ip",             # tên máy là IPv4
    "F7_has_at",            # có @ trước tên máy
    "F8_suspicious_tld",    # TLD hay bị lạm dụng
    "F9_shortener",         # dịch vụ rút gọn link
    "F10_keyword_count",    # số từ khóa nhạy cảm trong toàn URL
    "F11_brand_distance",   # Levenshtein nhỏ nhất tới danh sách thương hiệu
    "F12_url_length",       # độ dài toàn URL
    "F13_path_length",      # độ dài đường dẫn và tham số sau tên máy
    "F14_special_chars",    # số ký tự ? = & % trong URL
    "F15_https",            # dùng HTTPS
    "F16_www",              # tên máy có tiền tố www.
]


def _entropy(s):
    if not s:
        return 0.0
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


def main_domain(host):
    """Tên miền chính: nhãn đứng trước TLD (hoặc trước hậu tố cấp hai như com.vn)."""
    labels = [x for x in host.split(".") if x]
    if not labels:
        return ""
    if len(labels) >= 3 and labels[-2] in SECOND_LEVEL and len(labels[-1]) == 2:
        return labels[-3]
    if len(labels) >= 2:
        return labels[-2]
    return labels[0]


def extract(url):
    """Trả về list 16 số theo thứ tự FEATURE_NAMES. URL có thể chưa chuẩn hóa."""
    norm = normalize_url(url) or url
    host, has_at = split_host(norm)
    parts = urlsplit(norm)
    path = parts.path if parts.path != "/" else ""          # "/" đơn lẻ coi như không có đường dẫn
    tail = path + ("?" + parts.query if parts.query else "")
    netloc = parts.netloc.rsplit("@", 1)[-1]
    n = len(host)
    ip = is_ip(host)
    tld = host.rsplit(".", 1)[-1] if "." in host else ""
    main = host if ip else main_domain(host)
    brand_dist = min(Levenshtein.distance(main, b) for b in BRANDS)
    return [
        n,
        host.count("."),
        host.count("-"),
        (sum(ch.isdigit() for ch in host) / n) if n else 0.0,
        _entropy(host),
        int(ip),
        int(has_at),
        int((not ip) and tld in SUSPICIOUS_TLDS),
        int(host in SHORTENERS),
        sum(norm.lower().count(k) for k in KEYWORDS),
        brand_dist,
        len(norm),
        len(tail),
        sum(norm.count(ch) for ch in "?=&%"),
        int(parts.scheme == "https"),
        int(netloc.startswith("www.")),
    ]
