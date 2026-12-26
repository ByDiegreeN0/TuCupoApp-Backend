# syntax=docker/dockerfile:1

# --- Base image ---
FROM python:3.14.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# --- Dependencies, in a layer of their own: reinstalled only when they change ---
FROM base AS builder

RUN python -m venv /opt/venv

COPY requirements.txt ./
COPY requirements/base.txt requirements/base.txt

RUN pip install --no-cache-dir --disable-pip-version-check --require-hashes \
    -r requirements.txt

# --- Tests and lint. Never published ---
FROM builder AS test

# For the tests that start the whole server.
RUN apt-get update && apt-get install -y --no-install-recommends nginx && rm -rf /var/lib/apt/lists/*

COPY requirements/dev.txt requirements/dev.txt

RUN pip install --no-cache-dir --disable-pip-version-check --require-hashes \
    -r requirements/dev.txt

COPY . .

CMD ["pytest", "-n", "auto", "--maxprocesses", "8"]

# --- What actually runs ---
FROM base AS runtime

# Gunicorn keeps its control socket in the home folder.
RUN useradd --system --uid 10001 --user-group --no-create-home app \
    && install -d -o app -g app /app/media \
    && install -d -o app -g app /home/app

COPY --from=builder /opt/venv /opt/venv

COPY manage.py gunicorn.conf.py ./
COPY docker/entrypoint.sh docker/entrypoint.sh
COPY config config
COPY apps apps

# Development mode only for this step: collecting files needs no secrets.
RUN chmod +x docker/entrypoint.sh \
    && APP_ENV=development python manage.py collectstatic --noinput

USER app

VOLUME /app/media

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --start-interval=2s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

ENTRYPOINT ["/app/docker/entrypoint.sh"]

CMD ["gunicorn", "config.wsgi:application"]
