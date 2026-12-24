# syntax=docker/dockerfile:1

FROM python:3.12.10-slim-bookworm AS base

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

RUN groupadd --gid 1000 app \
    && useradd --uid 1000 --gid 1000 --create-home --shell /usr/sbin/nologin app

WORKDIR /app

COPY requirements.txt requirements.lock.txt ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system --requirement requirements.lock.txt

COPY app ./app

RUN find /app/app -type f -exec chmod 644 {} + \
    && mkdir -p /var/log/lenivins \
    && chown -R app:app /app /var/log/lenivins

USER app

FROM base AS test

USER root

COPY requirements-dev.txt ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system --requirement requirements-dev.txt

COPY pytest.ini ./
COPY tests ./tests
RUN find /app/tests -type f -exec chmod 644 {} + \
    && chown -R app:app /app/tests

ENV PYTHONPATH=/app

USER app

CMD ["pytest", "-q"]

FROM base AS runtime

CMD ["python", "-m", "app.main"]
