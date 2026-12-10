"""Chuẩn hóa URL và tách tên máy.

Tệp này dùng chung cho ba nơi:
  - ai-milter/ai_milter.py: chuẩn hóa URL trích từ thư, kiểm tra luật dự phòng
  - ai-service/train.py  : chuẩn hóa URL của PhiUSIIL trước khi loại trùng
  - ai-service/features.py: chuẩn hóa URL, tách tên máy để tính 16 đặc trưng
Khi build image, Dockerfile của ai-milter và ai-service đều chép tệp này vào /app.
"""
import ipaddress
from urllib.parse import urlsplit, urlunsplit

# Ký tự thường dính vào cuối URL khi URL nằm trong câu văn
_TRAILING = ".,;:!?)]}>'\""


def normalize_url(raw):
    """Trả về URL đã chuẩn hóa, hoặc None nếu không phải URL http/https hợp lệ.

    Các bước: bỏ khoảng trắng và dấu câu dính ở cuối, thêm http:// cho URL bắt
    đầu bằng www., chữ thường cho scheme và phần tên máy, bỏ cổng mặc định,
    bỏ phần #fragment, đường dẫn rỗng đổi thành "/".
    """
    if not raw:
        return None
    s = raw.strip().strip("<>\"'").rstrip(_TRAILING)
    if s.lower().startswith("www."):
        s = "http://" + s
    try:
        parts = urlsplit(s)
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https") or not parts.netloc:
        return None
    netloc = parts.netloc.lower()
    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[:-3]
    elif scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[:-4]
    path = parts.path or "/"
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def split_host(url):
    """Tách tên máy từ URL đã chuẩn hóa.

    Trả về (host, has_at):
      host   : tên máy, đã bỏ http:// hoặc https://, tiền tố www., cổng và dấu chấm cuối
      has_at : True nếu có ký tự @ đứng trước tên máy (phần userinfo)
    """
    try:
        netloc = urlsplit(url).netloc
    except ValueError:
        return "", False
    has_at = "@" in netloc
    host = netloc.rsplit("@", 1)[-1]
    if host.startswith("["):  # IPv6 dạng [::1]:8080
        host = host[1:].split("]", 1)[0]
    else:
        host = host.split(":", 1)[0]
    host = host.strip(".").lower()
    if host.startswith("www."):
        host = host[4:]
    return host, has_at


def is_ip(host):
    """True nếu tên máy là địa chỉ IPv4 (đặc trưng F6, luật dự phòng)."""
    try:
        return isinstance(ipaddress.ip_address(host), ipaddress.IPv4Address)
    except ValueError:
        return False
