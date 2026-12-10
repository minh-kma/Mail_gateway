FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends dnsmasq-base \
 && rm -rf /var/lib/apt/lists/*
COPY lab.conf /etc/dnsmasq-lab.conf
# sed: bỏ ký tự CR nếu tệp bị lưu kiểu xuống dòng Windows (CRLF)
RUN sed -i 's/\r$//' /etc/dnsmasq-lab.conf
# -k: chạy foreground để container không thoát; log ra stderr để đọc bằng docker logs
CMD ["dnsmasq", "-k", "--conf-file=/etc/dnsmasq-lab.conf"]
