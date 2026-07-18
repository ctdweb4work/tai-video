FROM python:3.12-slim

# ffmpeg cần cho việc ghép video+audio và chuyển sang MP3
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY static ./static

ENV PORT=8000
EXPOSE 8000

# Render/host cấp biến PORT; dùng shell form để expand biến
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT}
