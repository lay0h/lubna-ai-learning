#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
school_slug=${LUBNA_HOSTED_DEMO_SCHOOL_SLUG:?Set the dedicated hosted demo school slug.}
# Build subprocesses do not need runtime database or signing credentials.
unset LUBNA_DATABASE_URL LUBNA_MIGRATION_DATABASE_URL LUBNA_T01_SECRET_KEY LUBNA_T15_API_KEY

python -m pip install --disable-pip-version-check 'uv==0.13.13'
(
  cd backend
  python -m uv sync --locked --no-dev --no-python-downloads --python "$(command -v python)"
)

(
  cd apps/student/hybrid
  npm ci --include=dev
  npm run build
)

flutter_version=3.50.1
flutter_sdk="$(mktemp -d)/flutter"
git clone --depth 1 --branch "$flutter_version" https://github.com/flutter/flutter.git "$flutter_sdk"

cd apps/student
"$flutter_sdk/bin/flutter" config --no-analytics
"$flutter_sdk/bin/flutter" pub get --enforce-lockfile
"$flutter_sdk/bin/flutter" build web --release --no-pub --no-web-resources-cdn \
  --output build/hosted-classroom \
  --dart-define=T03_HYBRID=true \
  --dart-define="T01_SCHOOL_SLUG=$school_slug"
test -s build/hosted-classroom/index.html
test -s build/hosted-classroom/assets/assets/worlds/hybrid_experience.html
