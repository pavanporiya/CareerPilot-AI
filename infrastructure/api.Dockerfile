FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers DATA_DIR=/var/lib/pilot TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
WORKDIR /srv
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt && python -m playwright install --with-deps chromium && apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng fonts-dejavu-core && useradd --create-home pilot && mkdir /var/lib/pilot && chown pilot /var/lib/pilot
COPY backend backend
COPY migrations migrations
COPY alembic.ini .
USER pilot
CMD ["python","-m","uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8075","--no-access-log"]
