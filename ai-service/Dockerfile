# AI Service và bộ huấn luyện dùng chung image này (xem docker-compose.yml).
# Build context là thư mục gốc dự án để chép được common/urlnorm.py.
FROM python:3.11-slim-bookworm
WORKDIR /app
COPY ai-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common/urlnorm.py ai-service/lists.py ai-service/features.py ai-service/main.py ai-service/train.py ai-service/cham_diem.py ./
ENV MODEL_DIR=/model PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
