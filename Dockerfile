# syntax=docker/dockerfile:1
# ---- Stage 1: build React frontend ----
FROM node:22-alpine AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: FastAPI + static frontend (tanpa torch/sentence-transformers) ----
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY data ./data
COPY --from=frontend-build /build/dist ./static
ENV FRONTEND_DIST=/app/static TOPIK_DATA_DIR=/app/data PYTHONUNBUFFERED=1
# Pakai $PORT bila platform (Render/Railway) menyediakannya, default 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
