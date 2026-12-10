"""Trích URL từ thư (CN3).

Đọc các phần text/plain và text/html (bỏ qua tệp đính kèm). Thư viện email của
Python tự giải mã base64, quoted-printable và bảng mã ký tự khi gọi get_content().
Với HTML, lấy cả thuộc tính href của thẻ <a>, <area> và URL nằm trong chữ hiển thị.
Mọi URL được chuẩn hóa bằng common/urlnorm.py rồi loại trùng, giữ thứ tự xuất hiện.
"""
import re
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser

from urlnorm import normalize_url

URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"'(){}\[\]]+", re.IGNORECASE)
MAX_URLS = 100  # chặn trên số URL gửi sang AI Service cho một thư


class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag in ("a", "area"):
            for name, value in attrs:
                if name == "href" and value:
                    self.hrefs.append(value)

    def handle_data(self, data):
        self.text.append(data)


def _part_text(part):
    try:
        return part.get_content()
    except Exception:  # bảng mã lạ: giải mã thủ công, thay ký tự lỗi
        payload = part.get_payload(decode=True) or b""
        return payload.decode("utf-8", errors="replace")


def extract_urls(raw_message):
    """raw_message: bytes của toàn bộ thư (tiêu đề + thân). Trả về list URL đã chuẩn hóa."""
    msg = BytesParser(policy=policy.default).parsebytes(raw_message)
    found = []
    for part in msg.walk():
        if part.is_multipart() or part.get_content_disposition() == "attachment":
            continue
        ctype = part.get_content_type()
        if ctype == "text/plain":
            found += URL_RE.findall(_part_text(part))
        elif ctype == "text/html":
            parser = _LinkParser()
            parser.feed(_part_text(part))
            found += parser.hrefs
            found += URL_RE.findall(" ".join(parser.text))
    urls = []
    for u in found:
        norm = normalize_url(u)
        if norm and norm not in urls:
            urls.append(norm)
    return urls[:MAX_URLS]
