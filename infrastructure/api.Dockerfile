FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers DATA_DIR=/var/lib/pilot TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
WORKDIR /srv
# Playwright's bundled Node needs libatomic to start, even with --with-deps.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 tesseract-ocr-eng fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt \
    && python -m playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home pilot \
    && mkdir /var/lib/pilot \
    && chown pilot /var/lib/pilot
COPY backend backend
COPY migrations migrations
COPY alembic.ini .
USER pilot
CMD ["sh","-c","alembic upgrade head && python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8075 --no-access-log"]
