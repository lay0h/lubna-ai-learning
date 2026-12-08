# LUBNA | لُبنى

LUBNA is an Arabic-first AI literacy graduation project for children ages **9–12**,
starting with Grade 4. Students explore AI examples, practice responsible use,
investigate RGB colour, and take short assessments in a playful RTL learning
journey with a configurable mascot.

## Graduation candidate

| Status | Features |
| --- | --- |
| Integrated | T01 student registration and authentic student/teacher sessions. T02 Discover AI, Human vs AI and Responsible AI. T03 versioned lessons, server grading, saved progress and resume. T06 RGB practice, pixel and resolution exploration, and optional camera-free practice support. T13 adaptive estimates and next-step recommendations. T15 independent challenges with deterministic grading and replay-safe evidence. |
| Integrated, default off | T05 candidate dataset pipeline and T07/T08 authenticated CV training and model comparison. Real authenticated V1/V2 API acceptance and the persisted T08 comparison passed on PR #39 (latest PR-head run #48131076480). Per-asset source licenses and obligations are declared and validated; classroom release remains disabled pending separate private hosting, student-preview, privacy, accessibility and T18 rollout acceptance. |
| Research-only | T04 curriculum RAG and T14 adult camera-policy research. Learner tutoring and camera support are disabled. |
| Approval-gated or incomplete | Explorer Challenge, the remaining T06 assessment, full T09–T12 lesson activities, T16 persisted teacher approvals, and T17 live progress and final mission. T15 offers supplemental micro-challenges in other worlds. |

## How it works

- **Flutter and React** provide the Arabic entry screens, mascot, world map and
  lesson interface. The sandboxed renderer uses a dedicated bridge to the
  authenticated application. Flutter retains the session and request handling.
- **FastAPI, PostgreSQL and Alembic** enforce school, classroom and membership
  scope. T03 stores attempts, hints and progress. T13 reads scoped evidence
  and applies Bayesian Knowledge Tracing (BKT) with disclosed provisional
  parameters. A recommendation does not grant access to a locked lesson.
- **T15** uses a versioned authored bank and optional generation constrained
  by trusted facts. The server validates proposals and grades against private
  keys. Retries, hints, guided practice and replayed evidence do not create
  independent mastery observations.
- **T07/T08** validate training image IDs against a pinned T05 manifest. They
  train on selected examples, evaluate fixed held-out data and compare
  completed runs with matching evaluation identities. Model metrics stay
  separate from student mastery.

See the [API contracts](docs/API_CONTRACTS.md) and [T18 QA record](docs/T18_RELEASE_CANDIDATE.md).

## Evidence and notebooks

The [T05/T07/T08 evidence report](docs/T05_T07_T08_REAL_ACCEPTANCE_EVIDENCE.md) records both the earlier offline experiments and the completed authenticated real-data API acceptance on PR #39. The run rebuilt the pinned T05 candidate, trained V1/V2 through the student API, and persisted the T08 comparison in PostgreSQL. The CV feature remains default-off and the top-level classroom-release flag remains false. This is a product rollout gate, distinct from the per-asset source-license declarations.

See the [graduation evidence and runtime index](docs/T18_GRADUATION_CONSOLIDATION.md) for artifact provenance, reproduction and release gates.

| Track | Artifact and evidence type |
| --- | --- |
| T05 dataset and EDA | [Original validated Colab notebook](datasets/t05/T05_Dataset_Library_V2_Validated.ipynb) · [Manifest contract](datasets/t05/dataset_contract.json) · [Sources and attribution](datasets/t05/README.md#dataset-sources--attribution). The candidate contains 3,320 images across 10 classes, split into 2,324 train / 498 validation / 498 test. The notebook reconstructs the prepared workspace from pinned sources and verifies its manifest and split identities. |
| T07 CV | [Training method and runner](docs/T07_CV_MODEL_TRAINING.md#reproducible-fruits-and-sports-balls-held-out-evaluation) · [Archived held-out evaluation](ai/computer-vision/reports/t07-held-out-evaluation.json). Frozen ImageNet MobileNetV2 features from 224×224 RGB inputs, StandardScaler and logistic regression. Fruits 63.56% accuracy / 0.6264 macro F1 (225 examples), Sports Balls 79.17% / 0.7815 (48). The report includes per-class metrics and confusion matrices. |
| T08 model comparison | [Versioned method and evidence](docs/T08_DATA_QUALITY_MODEL_IMPROVEMENT.md). Archived Colab comparisons are validation-only. The candidate API has automated contract tests, and a separate GitHub Actions run completed authenticated V1/V2 training with the rebuilt T05 candidate and persisted the T08 comparison in PostgreSQL. |
| T13 BKT | [Adaptive learning notebook](notebooks/T13_Adaptive_Learning_Demo.ipynb) · [Evaluation report](docs/T13_T15_EVALUATION_REPORT.md). Synthetic event histories test evidence eligibility, replay protection, and recommendation changes. They do not establish calibrated mastery or learning gains. |
| T15 generation and items | [Generation evaluation notebook](notebooks/T15_Generation_Quality_Evaluation.ipynb) · [Reproduction and item-quality method](docs/T15_GENERATION_EVALUATION.md). Archived hosted results predate the item revision. Post-revision metrics come from deterministic fixtures, with human review pending. |
| T04 RAG | [Reviewed research notebook](notebooks/LABNA_RAG_T04_Reviewed.ipynb). Archived retrieval and generation experiments, including their recorded limitations. The authenticated tutoring runtime and curriculum approval remain pending. |
| T14 engagement | [Adult calibration notebook](research/t14/LABNA_Image_detection.ipynb) · [Research handoff](docs/T14_CV_ENGAGEMENT_HANDOFF.md). The final calibration matched 34/36 adult trials on the calibration dataset. This is same-dataset research, with independent validation and classroom acceptance pending. |

The dataset sources are Fruits-360, Rapidata's curated Animals-10, and
Sports-Balls. Their source-declared licenses are CC BY-SA 4.0, GPL-2.0, and
CC0 1.0, respectively. The pinned T05 licensing manifest records each asset's
source, license URL, attribution and obligations. Preserve each source's terms
when copying or redistributing; the combined collection has no single blanket
license. Classroom deployment remains gated by the separate product rollout
controls.
Keep the prepared workspace private. [Dataset attribution](datasets/t05/README.md#dataset-sources--attribution)

## Run the signed-in candidate locally

Use Node 22, Flutter 3.50.1, Python 3.13 with uv, and disposable local PostgreSQL.
Create a database named `lubna_dev_graduation`. Configure
`LUBNA_DATABASE_URL`, `LUBNA_MIGRATION_DATABASE_URL`, and a fresh private
`LUBNA_T01_SECRET_KEY` using the [backend setup](backend/README.md#synthetic-local-demo).
Keep secrets and printed synthetic credentials out of Git. For local PowerShell:

```powershell
git switch integration/final-release-candidate
npm.cmd --prefix apps/student/hybrid ci
npm.cmd --prefix apps/student/hybrid run build
Push-Location apps/student
flutter pub get
flutter build web --dart-define=T03_HYBRID=true --dart-define=T01_SCHOOL_SLUG=synthetic
Pop-Location
Set-Location backend
uv sync --locked --python 3.13
uv run --locked alembic upgrade head
uv run --locked python -m app.services.seed
$env:LUBNA_T15_PROVIDER = 'bank'
$env:LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE = 'true'
$env:LUBNA_FLUTTER_WEB_DIR = (Resolve-Path '../apps/student/build/web').Path
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/` and use the seeded synthetic student credentials.
Bank mode makes no hosted generation requests. Follow the [T18 reproduction
checklist](docs/T18_RELEASE_CANDIDATE.md#reproduce-and-review) for automated
tests and the completed real-data acceptance run.

## Testing, privacy and limitations

The functional candidate passed **244 backend tests**, one Alembic head,
Flutter analysis and tests, Arabic responsive and keyboard checks, and a
signed-in Flutter → React → FastAPI → PostgreSQL browser smoke. The smoke
covered all T02 lessons, RGB practice and hints, reload/resume, teacher
sign-in and a locked Detective lesson. The assessment and CV bridge tests
use synthetic inputs. [Release-candidate CI](https://github.com/lay0h/lubna-ai-learning/actions/runs/48104374042) · [Current T07 validation](https://github.com/lay0h/lubna-ai-learning/actions/runs/48120156012) · [Real T05/T07/T08 API acceptance](https://github.com/lay0h/lubna-ai-learning/actions/runs/48121924543)

The standard journey requests neither camera nor microphone access. Private
keys and raw learner histories stay on the server. Engagement signals, lesson
completion and model metrics carry no academic mastery authority. Use
synthetic accounts for QA. Native-device accessibility and a deployed
classroom pilot remain unverified. [Privacy and safety](docs/PRIVACY_AND_SAFETY.md)
