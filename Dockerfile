# JUSTICE AI - single service: React build + FastAPI (for Railway free plan)
FROM node:20-alpine AS webbuild
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/srv:/srv/backend
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-eng tesseract-ocr-urd fonts-dejavu-core curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY backend/requirements.txt backend/
RUN pip install -r backend/requirements.txt
COPY backend backend
COPY ai_engine ai_engine
COPY document_processor document_processor
COPY legal_knowledge_base legal_knowledge_base
COPY --from=webbuild /app/dist frontend/dist
RUN useradd --create-home --uid 10001 app && mkdir -p /srv/uploads /data && chown -R app:app /srv/uploads /data
USER app
WORKDIR /srv/backend
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
