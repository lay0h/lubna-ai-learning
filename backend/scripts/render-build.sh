#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
school_slug=${LUBNA_HOSTED_DEMO_SCHOOL_SLUG:?Set the dedicated hosted demo school slug.}
hosted_team=${LUBNA_HOSTED_TEAM_TESTING:-false}
# Keep runtime credentials out of build subprocesses and frontend assets.
unset LUBNA_DATABASE_URL LUBNA_MIGRATION_DATABASE_URL LUBNA_T01_SECRET_KEY LUBNA_T15_API_KEY
unset LUBNA_HOSTED_TEAM_ACCESS_PASSWORD LUBNA_T04_HOSTED_API_KEY
unset LUBNA_T04_HOSTED_MODE LUBNA_T04_REVIEWED_RAG_OPENAI_KEY
unset LUBNA_T04_REVIEWED_RAG_DIR LUBNA_T04_REVIEWED_RAG_PROVIDER LUBNA_T04_REVIEWED_RAG_STUDENT_ID
unset LUBNA_T04_REVIEWED_RAG_EXTERNAL_AUTHORIZED LUBNA_T04_REVIEWED_RAG_HOSTED_CORPUS_SHA256
unset LUBNA_T04_REVIEWED_RAG_HOSTED_QUESTIONS
unset LUBNA_CV_STORAGE_PUBLISHABLE_KEY LUBNA_CV_STORAGE_EMAIL LUBNA_CV_STORAGE_PASSWORD

python -m pip install --disable-pip-version-check 'uv==0.13.13'
(
  cd backend
  python -m uv sync --locked --no-dev --no-python-downloads --python "$(command -v python)"
  if [[ "$hosted_team" == true ]]; then
    python -m uv pip install --python .venv/bin/python -r ../ai/computer-vision/requirements.txt
    python -m uv pip check --python .venv/bin/python
    .venv/bin/python - <<'PY'
import hashlib
from pathlib import Path
from urllib.request import urlopen

from app.api.language_lab import tokenizer
from app.services.tutor import corpus

tokenizer()
if not corpus():
    raise SystemExit("The T04 source corpus is empty.")

# Match the reviewed Keras MobileNetV2 ImageNet backbone loaded by T07.
name = "mobilenet_v2_weights_tf_dim_ordering_tf_kernels_1.0_224_no_top.h5"
source = "https://storage.googleapis.com/tensorflow/keras-applications/mobilenet_v2/" + name
expected_size = 9_406_464
expected_hash = "f8aff69536bd77a692c594f559c798c19bf7f3f36668fc9fa00b21c6aab4797c"
cached_weights = Path(".venv/labna-keras/models") / name
cached_weights.parent.mkdir(parents=True, exist_ok=True)
with urlopen(source, timeout=45) as response:
    payload = response.read(expected_size + 1)
if len(payload) != expected_size or hashlib.sha256(payload).hexdigest() != expected_hash:
    raise SystemExit("The official MobileNetV2 weights did not match the pinned digest.")
cached_weights.write_bytes(payload)
print("Verified the Arabic tokenizer, tutor sources, and pinned MobileNetV2 weights.")
PY
  fi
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
test ! -e build/hosted-classroom/t14-runtime
