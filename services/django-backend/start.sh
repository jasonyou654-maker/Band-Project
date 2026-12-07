#!/bin/sh
set -eu

if [ -n "${DJANGO_DATA_DIR:-}" ]; then
    mkdir -p "$DJANGO_DATA_DIR"
fi
python manage.py migrate --noinput
exec gunicorn studio17.wsgi:application --bind "0.0.0.0:${PORT:-8000}"
