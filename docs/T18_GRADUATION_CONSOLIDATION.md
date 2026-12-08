# Graduation evidence and runtime scope

Release review is tracked in [PR #34](https://github.com/lay0h/lubna-ai-learning/pull/34).
The verified Learning Worlds change is in [PR #36](https://github.com/lay0h/lubna-ai-learning/pull/36).
This practice-support branch stages a narrower reuse change on top of #36 for owner review.

## Stable component decisions

The inspected [Stable checkpoint](https://github.com/lay0h/lubna-ai-learning/commit/4772f4381d4e16c48c20eebad5459ce70dbe148d)
has a separate preview migration history. Its lesson routes can take the
`full_journey_preview` progression path. Keep the accepted T01/T03 server
gates and the existing Alembic history.

| Component | Staged or retained scope | Acceptance needed |
| --- | --- | --- |
| Discover AI | Three T03-published lessons and gated Explorer Challenge. | Explorer curriculum and authenticated evidence contract. |
| Visual Intelligence | Existing T03 RGB grading, persisted resume and pixel/resolution controls. Reuses the unmodified Stable `LessonProgress` view with server-confirmed RGB practice counts. | Draft resolution assessment approval. Real authenticated T05→T07→T08 API acceptance passed on PR #39; per-asset source-license declarations and obligations are validated. CV remains default-off pending private hosting, student-preview, privacy, accessibility and T18 rollout acceptance. |
| Language Lab, Detective and Prompt Lab | Catalog and prerequisite entries remain gated. Stable has corresponding full lesson routes, authored content and tests. | Approved packages and keys, published curriculum registration and exact T03 gating, classroom isolation and evidence acceptance. |
| Teacher Dashboard | Stable has a Flutter dashboard and classroom-scoped teacher routes. No teacher migration or role-policy change in this branch. | Dedicated migration on the candidate lineage, production-scoped catalog and approval persistence review. |
| Student progress | Stable provides a progress presentation component. Only the component is reused for the signed-in RGB practice path. | Full student dashboard, persisted cross-lab metrics and teacher/student end-to-end acceptance. |
| World navigation and media | Existing Flutter/React journey and the T06 resolution explorer retained. | Preview-only content and synthetic switches stay out of the release. |
| T04 tutor | Notebook retained. Stable API authenticates students but is registered in a synthetic preview. The service selects prewritten documents from draft packs and may send free text to a configured loopback model. | Educator-approved answer-key-free source registry, scope restrictions, review of Arabic prompts and refusals, privacy and abuse testing, authenticated acceptance. No release route is registered. |
| T14 engagement | Reuses the camera-independent policy in optional RGB practice controls. Explicit review returns the existing public lesson objective. An explicit break offers a prompt and a return-to-practice button. State is ephemeral; no media, timing signal, automated interruption, grading, progression or mastery writes. | Review this staged UI. Adult camera feasibility stays research-only. Child camera requires school/parent authorization, child assent, revocation, device and privacy acceptance. |

## Academic evidence

| Track | Pinned evidence | Reproduction and limitation |
| --- | --- | --- |
| T05 | [Original Dataset & EDA notebook](../datasets/t05/T05_Dataset_Library_V2_Validated.ipynb), [dataset contract](../datasets/t05/dataset_contract.json), [source licenses and attribution](../datasets/t05/README.md#dataset-sources--attribution) | The authoritative 3,320-image candidate was rebuilt from pinned public source revisions in [real API acceptance run #48121924543](https://github.com/lay0h/lubna-ai-learning/actions/runs/48121924543). It verified 2,324/498/498 split counts and manifest SHA-256 `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e`. Per-asset source-license declarations and obligations are recorded and validated; the top-level classroom-release flag remains false as a separate product rollout control. |
| T07 | [Training method and commands](T07_CV_MODEL_TRAINING.md#reproducible-fruits-and-sports-balls-held-out-evaluation), [archived held-out evaluation](../ai/computer-vision/reports/t07-held-out-evaluation.json) | Fixed splits, frozen MobileNetV2 and logistic regression. Authenticated API V1/V2 runs passed with distinct run IDs, saved model checksums, and matching held-out fingerprints in run #48121924543. |
| T08 | [Comparison method](T08_DATA_QUALITY_MODEL_IMPROVEMENT.md), [offline V1/V2 and artifact checksums](https://github.com/lay0h/lubna-ai-learning/pull/35) | The V1/V2 Fruits API runs use identical validation/test fingerprints. T08 comparison `30c68287-b4f4-42cc-9e1d-c48a9267689f` was created through the authenticated API and persisted in PostgreSQL; its measured deltas are recorded in the [real acceptance evidence](T05_T07_T08_REAL_ACCEPTANCE_EVIDENCE.md). |
| T13 | [BKT notebook](../notebooks/T13_Adaptive_Learning_Demo.ipynb), [evaluation report](T13_T15_EVALUATION_REPORT.md) | Synthetic eligibility, replay and recommendation checks. T07 reuses the existing `t13-label-quality` and `t13-prediction-errors` independent-assessment skills; final rubric/evidence sign-off remains with the T13/T15 owner. T08 concepts `class_balance` and `data_quality_improvement` are not new T13 skill IDs; their mapping requires owner approval. CV metrics and training completion never update BKT. |
| T15 | [Generation notebook](../notebooks/T15_Generation_Quality_Evaluation.ipynb), [evaluation method](T15_GENERATION_EVALUATION.md) | Archived hosted generations and post-revision deterministic fixtures cover different runs. Bank-mode CI uses no paid calls. |
| T04 | [Reviewed RAG notebook](../notebooks/LABNA_RAG_T04_Reviewed.ipynb), [research PR](https://github.com/lay0h/lubna-ai-learning/pull/33) | Historical notebook outputs and errors remain archived. Deterministic Stable retrieval and refusal checks are separate from actual model execution. |
| T14 | [Adult feasibility notebook](../research/t14/LABNA_Image_detection.ipynb), [research handoff](T14_CV_ENGAGEMENT_HANDOFF.md), [research PR](https://github.com/lay0h/lubna-ai-learning/pull/31) | Same-dataset adult calibration and synthetic camera-lifecycle tests. No child camera evaluation. |

Use the [README](../README.md#run-the-signed-in-candidate-locally) for the signed-in
build and [the release QA note](T18_RELEASE_CANDIDATE.md#reproduce-and-review)
for disposable PostgreSQL, exact CI, and the authorized real-data recipe.
The [track closure matrix](T18_RELEASE_CANDIDATE.md#track-closure-matrix)
remains subject to individual owner acceptance.
