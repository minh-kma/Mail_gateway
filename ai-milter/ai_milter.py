"""AI Milter: lớp lọc thứ hai của Mail Gateway (mục 2.2.4, 2.4).

Tên tệp là ai_milter.py, không đặt milter.py vì sẽ trùng tên module C "milter"
của thư viện pymilter.

Postfix gọi milter này sau OpenDMARC (smtpd_milters trong gateway/postfix/main.cf).
Với mỗi thư, ở bước kết thúc thư (eom), milter:
  1. trích và chuẩn hóa URL (url_extract.py)                         CN3
  2. gửi danh sách URL tới AI Service, POST /predict, chờ tối đa 2 s   CN4
  3. so điểm cao nhất với T1, T2 -> ALLOW / QUARANTINE / BLOCK          CN5
     AI Service lỗi hoặc quá hạn -> luật dự phòng (fallback.py)       PCN4
  4. ghi một dòng JSON vào /var/log/ai-milter/decisions.jsonl           CN7
"""
import io
import json
import os
import socket
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

import Milter

import fallback
from url_extract import extract_urls

LISTEN = os.environ.get("MILTER_SOCKET", "inet:9900@0.0.0.0")
AI_URL = os.environ.get("AI_SERVICE_URL", "http://172.16.10.12:8000/predict")
AI_TIMEOUT = float(os.environ.get("AI_TIMEOUT", "2"))
LOG_FILE = os.environ.get("DECISION_LOG", "/var/log/ai-milter/decisions.jsonl")

_log_lock = threading.Lock()


def write_log(record):
    line = json.dumps(record, ensure_ascii=False)
    with _log_lock, open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)  # cũng in ra docker logs ai-milter


def ask_ai(urls):
    """Gọi AI Service. Trả về (max_score, t1, t2). Ném lỗi nếu AI Service lỗi hoặc quá hạn."""
    data = json.dumps({"urls": urls}).encode()
    req = urllib.request.Request(AI_URL, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=AI_TIMEOUT) as resp:
        body = json.load(resp)
    return float(body["max_score"]), float(body["t1"]), float(body["t2"])


def ai_error_reason(exc):
    """Chuỗi ngắn ghi vào trường ai_status khi phải dùng luật dự phòng."""
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "timeout"
    if isinstance(exc, urllib.error.URLError):
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            return "timeout"
        return f"error: {exc.reason}"
    return f"error: {type(exc).__name__}: {exc}"


class AIMilter(Milter.Base):
    def __init__(self):
        self.reset()

    def reset(self):
        self.mail_from = ""
        self.rcpts = []
        self.subject = ""
        self.buf = io.BytesIO()

    @Milter.noreply
    def connect(self, hostname, family, hostaddr):
        return Milter.CONTINUE

    def envfrom(self, mailfrom, *args):
        self.reset()
        self.mail_from = mailfrom.strip("<>")
        return Milter.CONTINUE

    def envrcpt(self, to, *args):
        self.rcpts.append(to.strip("<>"))
        return Milter.CONTINUE

    def header(self, name, value):
        if isinstance(value, bytes):
            value = value.decode("utf-8", errors="replace")
        if name.lower() == "subject":
            self.subject = value
        self.buf.write(f"{name}: {value}\r\n".encode("utf-8", errors="surrogateescape"))
        return Milter.CONTINUE

    def eoh(self):
        self.buf.write(b"\r\n")
        return Milter.CONTINUE

    def body(self, chunk):
        self.buf.write(chunk)
        return Milter.CONTINUE

    def eom(self):
        start = time.monotonic()
        queue_id = self.getsymval("i") or ""
        try:
            urls = extract_urls(self.buf.getvalue())
        except Exception as exc:  # thư hỏng cấu trúc MIME: không trích được URL
            urls = []
            print(f"[{queue_id}] không đọc được thư: {exc}", flush=True)

        max_score = None
        if not urls:
            # Thư không có URL nhận điểm 0, luôn cho qua ở lớp này
            max_score, verdict, ai_status = 0.0, "allow", "no_url"
        else:
            try:
                max_score, t1, t2 = ask_ai(urls)
                ai_status = "ok"
                verdict = "block" if max_score >= t2 else "quarantine" if max_score >= t1 else "allow"
            except Exception as exc:
                ai_status = ai_error_reason(exc)
                hits = [r for r in map(fallback.match, urls) if r]
                verdict = "quarantine" if hits else "allow"
                if hits:
                    ai_status += f"; fallback={hits[0]}"

        if verdict == "block":
            self.setreply("550", "5.7.1", "Message rejected: phishing URL detected")
            result = Milter.REJECT
        else:
            score_txt = f"{max_score:.4f}" if max_score is not None else "n/a"
            if ai_status.startswith(("ok", "no_url")):
                header_verdict = verdict
            else:
                header_verdict = "quarantine" if verdict == "quarantine" else "ai-unavailable"
            self.addheader("X-Phishing-Score", score_txt)
            self.addheader("X-Phishing-Verdict", header_verdict)
            if verdict == "quarantine":
                self.quarantine(f"AI Milter: score {score_txt}")
            result = Milter.ACCEPT

        write_log({
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "queue_id": queue_id,
            "from": self.mail_from,
            "to": self.rcpts,
            "subject": self.subject,
            "urls": urls,
            "max_score": round(max_score, 6) if max_score is not None else None,
            "verdict": verdict,
            "ai_status": ai_status,
            "latency_ms": round((time.monotonic() - start) * 1000, 1),
        })
        return result

    def abort(self):
        self.reset()
        return Milter.CONTINUE

    def close(self):
        return Milter.CONTINUE


def main():
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    Milter.factory = AIMilter
    # Báo cho Postfix các thao tác milter dùng: thêm tiêu đề, cách ly
    Milter.set_flags(Milter.ADDHDRS | Milter.QUARANTINE)
    print(f"AI Milter lắng nghe tại {LISTEN}, AI Service: {AI_URL}, timeout {AI_TIMEOUT}s", flush=True)
    Milter.runmilter("ai-milter", LISTEN, timeout=60)


if __name__ == "__main__":
    main()
