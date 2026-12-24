FROM python:3.12.10-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --gid 1000 app \
    && useradd --uid 1000 --gid 1000 --create-home --shell /usr/sbin/nologin app

WORKDIR /app

COPY requirements.txt requirements.lock.txt ./
RUN pip install --no-cache-dir --requirement requirements.lock.txt

COPY app ./app
RUN find /app/app -type f -exec chmod 644 {} +

RUN mkdir -p /var/log/lenivins \
    && chown -R app:app /app /var/log/lenivins

USER app

CMD ["python", "-m", "app.main"]

FROM base AS test

USER root

COPY requirements-dev.txt ./
RUN pip install --no-cache-dir --requirement requirements-dev.txt

COPY pytest.ini ./
COPY tests ./tests
RUN find /app/tests -type f -exec chmod 644 {} + && chown -R app:app /app/tests

ENV PYTHONPATH=/app

USER app

CMD ["pytest", "-q"]

FROM base AS runtime
