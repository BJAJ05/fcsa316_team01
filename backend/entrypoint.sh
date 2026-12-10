#!/bin/sh
# Container start-up. With RUN_MIGRATIONS=1 the database schema is updated first
# (Docker Compose sets it; in Kubernetes a separate Job runs the migrations instead).
set -e

# Prometheus metrics (Lab 13): gunicorn's worker processes write their numbers to files in
# this folder and GET /metrics adds them up. Old files from a previous start are removed.
export PROMETHEUS_MULTIPROC_DIR="${PROMETHEUS_MULTIPROC_DIR:-/tmp/prometheus}"
rm -rf "$PROMETHEUS_MULTIPROC_DIR"
mkdir -p "$PROMETHEUS_MULTIPROC_DIR"

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
    python manage.py migrate --noinput
fi

# Replace this shell with the main process (gunicorn), so it receives stop signals directly.
exec "$@"
