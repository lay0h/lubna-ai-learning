#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
: "${LUBNA_HOSTED_DEMO_SCHOOL_SLUG:?Set the dedicated hosted demo school slug.}"
: "${LUBNA_DATABASE_URL:?Set the restricted PostgreSQL runtime connection.}"
: "${LUBNA_T01_SECRET_KEY:?Set the private session signing key.}"
: "${PORT:?Render must provide its service port.}"
export LUBNA_HOSTED_DEMO_ORIGIN="${LUBNA_HOSTED_DEMO_ORIGIN:-${RENDER_EXTERNAL_URL:?Set the canonical HTTPS origin.}}"
export LUBNA_FLUTTER_WEB_DIR="$PWD/apps/student/build/hosted-classroom"

if [[ "${LUBNA_HOSTED_TEAM_TESTING:-false}" == true ]]; then
  : "${LUBNA_HOSTED_TEAM_ACCESS_PASSWORD:?Set the private team access password.}"
  : "${LUBNA_CV_STORAGE_PROJECT_URL:?Set the Supabase project HTTPS origin.}"
  : "${LUBNA_CV_STORAGE_PUBLISHABLE_KEY:?Set the Supabase publishable key.}"
  : "${LUBNA_CV_STORAGE_EMAIL:?Set the dedicated CV storage account email.}"
  : "${LUBNA_CV_STORAGE_PASSWORD:?Set the dedicated CV storage account password.}"
  case "${LUBNA_T04_HOSTED_MODE:-disabled}" in
    provider)
      : "${LUBNA_T04_HOSTED_URL:?Set the hosted tutor chat completions endpoint.}"
      : "${LUBNA_T04_HOSTED_MODEL:?Set the hosted tutor model.}"
      : "${LUBNA_T04_HOSTED_API_KEY:?Set the hosted tutor API key.}"
      ;;
    disabled|retrieval)
      unset LUBNA_T04_HOSTED_URL LUBNA_T04_HOSTED_MODEL LUBNA_T04_HOSTED_API_KEY
      ;;
    reviewed)
      unset LUBNA_T04_HOSTED_URL LUBNA_T04_HOSTED_MODEL LUBNA_T04_HOSTED_API_KEY
      : "${LUBNA_T04_REVIEWED_RAG_OPENAI_KEY:?Set the restricted OpenAI project key.}"
      if [[ -z "${LUBNA_T04_REVIEWED_RAG_DIR:-}" ]]; then
        : "${LUBNA_T04_REVIEWED_RAG_STORAGE_EMAIL:?Set the dedicated private T04 Storage reader.}"
        : "${LUBNA_T04_REVIEWED_RAG_STORAGE_PASSWORD:?Set the private T04 Storage reader password.}"
      fi
      ;;
    *)
      printf '%s\n' 'Set LUBNA_T04_HOSTED_MODE to disabled, provider, retrieval, or reviewed.' >&2
      exit 1
      ;;
  esac
  # Match the one-worker CPU profile used to size hosted CV training.
  export TF_NUM_INTRAOP_THREADS=1 TF_NUM_INTEROP_THREADS=1
  export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
  export KERAS_HOME="$PWD/backend/.venv/labna-keras"
  weights="$KERAS_HOME/models/mobilenet_v2_weights_tf_dim_ordering_tf_kernels_1.0_224_no_top.h5"
  if ! test -s "$weights"; then
    printf '%s\n' 'Build with LUBNA_HOSTED_TEAM_TESTING=true before starting private team testing.' >&2
    exit 1
  fi
  umask 077
  cv_workspace="$(mktemp -d /tmp/labna-cv.XXXXXXXX)"
  export LUBNA_CV_DATASET_ROOT="$cv_workspace/dataset"
  export LUBNA_CV_MODEL_DIR="$cv_workspace/models"
  mkdir "$LUBNA_CV_DATASET_ROOT" "$LUBNA_CV_MODEL_DIR"
  export LUBNA_CV_RUNTIME_BUDGET_SECONDS="${LUBNA_CV_RUNTIME_BUDGET_SECONDS:-480}"
fi

if [[ "${LUBNA_T14_HOSTED_CAMERA:-false}" == true ]]; then
  : "${LUBNA_T14_HOSTED_ADULT_RESEARCH_STUDENT_ID:?Set the exact authorized adult student ID.}"
  export LUBNA_T14_HOSTED_RUNTIME_DIR="$PWD/apps/student/build/hosted-t14-research"
fi

cd backend
exec .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" \
  --workers 1 --no-proxy-headers --no-access-log
