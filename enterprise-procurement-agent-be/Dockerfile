FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DATABASE_URL=sqlite:////app/data/procurement.db

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

RUN useradd --system --uid 10001 --home-dir /app app \
    && mkdir -p /app/data \
    && chown app:app /app/data
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app migrations ./migrations
COPY --chown=app:app app ./app

# SQLite data lives here when DATABASE_URL is left at its default. Mount a volume to keep it.
VOLUME ["/app/data"]

USER app
EXPOSE 8000
# Migrations run at startup unless AUTO_MIGRATE=false; then run `python -m app.manage migrate`
# once per release. Behind a reverse proxy, set FORWARDED_ALLOW_IPS to the proxy's address.

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=6 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
