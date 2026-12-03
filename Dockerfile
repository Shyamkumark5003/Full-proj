FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/home/appuser

RUN useradd --create-home appuser \
    && mkdir -p /home/appuser/.cache/fastembed /srv/app \
    && chown -R appuser:appuser /home/appuser /srv/app

WORKDIR /srv/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser scripts ./scripts
COPY --chown=appuser:appuser sql ./sql
COPY --chown=appuser:appuser data ./data
COPY --chown=appuser:appuser eval ./eval

USER appuser
EXPOSE 8010

# Create missing tables, load the policies when the library is empty, then start the service.
CMD ["sh", "-c", "python scripts/prepare_database.py && uvicorn app.main:app --host 0.0.0.0 --port 8010"]
