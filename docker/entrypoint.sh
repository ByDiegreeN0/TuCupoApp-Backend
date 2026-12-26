#!/bin/sh
# Applies pending migrations and then starts the command of the container.
set -e

# Without the time limit of the requests: a migration can take longer.
POSTGRES_STATEMENT_TIMEOUT_MS=0 python manage.py migrate --noinput

exec "$@"
