"""Gunicorn settings. Values that depend on the server come from the environment."""

import os

bind = "0.0.0.0:8000"
worker_class = "gthread"
workers = int(os.environ.get("WEB_CONCURRENCY") or 3)
threads = int(os.environ.get("WEB_THREADS") or 4)
# Loaded once and shared, so every worker has the same settings.
preload_app = True
timeout = 30
graceful_timeout = 20
keepalive = 5
worker_tmp_dir = "/dev/shm"  # noqa: S108

errorlog = "-"
accesslog = "-"
# %(U)s is the path without the query string, which can hold personal data.
access_log_format = "%(m)s %(U)s %(s)s %(b)sB %(M)sms"
