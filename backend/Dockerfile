# JUSTICE AI – API image (FastAPI + OCR + PDF)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/srv:/srv/backend
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-eng tesseract-ocr-urd fonts-dejavu-core curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY backend/requirements.txt backend/requirements-dev.txt backend/
RUN pip install -r backend/requirements-dev.txt

COPY backend backend
COPY ai_engine ai_engine
COPY document_processor document_processor
COPY legal_knowledge_base legal_knowledge_base
COPY tests tests
COPY pytest.ini .

RUN useradd --create-home --uid 10001 app && mkdir -p /srv/uploads && chown -R app:app /srv/uploads
USER app
WORKDIR /srv/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=5 CMD curl -fs http://localhost:8000/api/health || exit 1
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
