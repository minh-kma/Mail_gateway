# Build context là thư mục gốc dự án để chép được common/urlnorm.py.
FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-milter \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY common/urlnorm.py ai-milter/ai_milter.py ai-milter/url_extract.py ai-milter/fallback.py ai-milter/thong_ke.py ai-milter/blocklist.txt ai-milter/entrypoint.sh ./
# sed: bỏ ký tự CR nếu tệp bị lưu kiểu xuống dòng Windows (CRLF)
RUN sed -i 's/\r$//' /app/entrypoint.sh /app/blocklist.txt \
 && chmod +x /app/entrypoint.sh \
 && useradd -r -U milter
EXPOSE 9900
ENTRYPOINT ["/app/entrypoint.sh"]
