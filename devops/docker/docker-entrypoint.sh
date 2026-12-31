#!/bin/sh
set -e

# ==============================================================================
# Automated Performance Testing Framework - Backend Docker Entrypoint
# ==============================================================================

echo "=========================================================="
echo " Starting Automated Performance Testing Framework Backend "
echo "=========================================================="

# 1. Wait for MySQL Database to be reachable
if [ "$DB_ENGINE" = "django.db.backends.mysql" ] || [ -n "$DB_HOST" ]; then
    DB_HOST_VAL=${DB_HOST:-db}
    DB_PORT_VAL=${DB_PORT:-3306}
    echo "Waiting for MySQL database at ${DB_HOST_VAL}:${DB_PORT_VAL}..."

    # Use python socket check to wait for DB
    python - <<END
import socket
import time
import sys

host = "${DB_HOST_VAL}"
port = int("${DB_PORT_VAL}")
timeout = 60
start = time.time()

while True:
    try:
        with socket.create_connection((host, port), timeout=2):
            print(f" Database is reachable at {host}:{port}!")
            sys.exit(0)
    except (socket.error, socket.timeout):
        if time.time() - start > timeout:
            print(f" Timed out waiting for database at {host}:{port} after {timeout} seconds.")
            sys.exit(1)
        print(f"Database {host}:{port} is not ready yet, sleeping 2s...")
        time.sleep(2)
END
fi

# 2. Ensure JMeter storage directory exists and has appropriate permissions
echo "Ensuring JMeter execution storage directories exist..."
mkdir -p /app/storage/executions
chmod -R 777 /app/storage

# 3. Verify JMeter and Java installation
echo "Checking JMeter binary status..."
if command -v jmeter >/dev/null 2>&1; then
    echo "JMeter is installed at: $(which jmeter)"
    jmeter --version | head -n 1 || true
else
    echo "WARNING: jmeter command not found on PATH! Checking JMETER_BIN: ${JMETER_BIN}"
fi

# 4. Apply Database Migrations
echo "Applying database migrations..."
python manage.py migrate --noinput

# 5. Populate initial seed data only in debug/local mode or when explicitly requested
if [ "${DJANGO_DEBUG}" = "True" ] || [ "${DJANGO_DEBUG}" = "true" ] || [ "${AUTO_SEED_DATA}" = "True" ]; then
    echo "Checking and seeding initial framework data..."
    python manage.py seed_data || echo "Seed data step completed or skipped."
else
    echo "Production mode (DJANGO_DEBUG=${DJANGO_DEBUG}): skipping automatic demo seed_data."
fi

# 6. Execute the main container command
echo "Starting Django Application Server..."
exec "$@"
