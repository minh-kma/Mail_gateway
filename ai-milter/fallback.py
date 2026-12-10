"""Luật dự phòng khi AI Service lỗi hoặc quá 2 giây không trả lời (mục 2.4, PCN4).

Thư bị cách ly nếu có ít nhất một URL thỏa một trong ba điều kiện:
  1. tên miền nằm trong danh sách chặn (blocklist.txt)
  2. tên máy là địa chỉ IPv4          (giống đặc trưng F6)
  3. có ký tự @ đứng trước tên máy    (giống đặc trưng F7)
Luật dự phòng chỉ cách ly, không chặn.
"""
import os

from urlnorm import is_ip, split_host

BLOCKLIST_FILE = os.environ.get("BLOCKLIST_FILE", "/app/blocklist.txt")


def load_blocklist(path=BLOCKLIST_FILE):
    domains = set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].strip().lower()
            if line:
                domains.add(line)
    return domains


BLOCKLIST = load_blocklist()


def match(url):
    """Trả về lý do khớp luật dự phòng (chuỗi), hoặc None nếu không khớp."""
    host, has_at = split_host(url)
    if any(host == d or host.endswith("." + d) for d in BLOCKLIST):
        return "blocklist"
    if is_ip(host):
        return "ip_host"
    if has_at:
        return "at_sign"
    return None
