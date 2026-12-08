#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
: "${LUBNA_HOSTED_DEMO_SCHOOL_SLUG:?Set the dedicated hosted demo school slug.}"
: "${LUBNA_DATABASE_URL:?Set the restricted PostgreSQL runtime connection.}"
: "${LUBNA_T01_SECRET_KEY:?Set the private session signing key.}"
: "${PORT:?Render must provide its service port.}"
export LUBNA_HOSTED_DEMO_ORIGIN="${LUBNA_HOSTED_DEMO_ORIGIN:-${RENDER_EXTERNAL_URL:?Set the canonical HTTPS origin.}}"
export LUBNA_FLUTTER_WEB_DIR="$PWD/apps/student/build/hosted-classroom"

cd backend
exec .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" \
  --workers 1 --no-proxy-headers --no-access-log
