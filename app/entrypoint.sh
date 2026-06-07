#!/bin/sh
set -e

# Shared storage mount point (an emptyDir volume shared with the Nginx sidecar).
# We copy the application's static assets (css/js) into the shared volume so the
# Nginx container can serve them directly. This satisfies the "share public files
# through shared storage (not NFS)" requirement.
SHARED_STATIC_DIR="${SHARED_STATIC_DIR:-/shared/static}"

if [ -d "/app/static" ]; then
    echo "Copying static assets to shared volume at ${SHARED_STATIC_DIR} ..."
    mkdir -p "${SHARED_STATIC_DIR}"
    # Copy contents recursively. We intentionally do NOT preserve ownership or
    # timestamps (no `cp -a`/`-p`): the shared volume is group-writable via the
    # pod's fsGroup but not owned by the app user, so preserving times would
    # fail with EPERM. Plain content copy is all Nginx needs.
    cp -r /app/static/. "${SHARED_STATIC_DIR}/"
fi

echo "Starting Gunicorn ..."
exec gunicorn --bind 0.0.0.0:"${PORT:-8080}" --workers "${GUNICORN_WORKERS:-2}" app:app
