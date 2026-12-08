# Visual Intelligence and teacher dashboard preview

## Scope and integration evidence

| Experience | Implementation | Release dependency |
|---|---|---|
| VI-03 · درّب نموذجك | The hybrid lesson uses the original T07 pinned manifest, queued worker, MobileNetV2 feature extractor, and logistic classifier. It displays the authenticated training catalog, selected images, progress, cancellation, held-out results, and permitted examples of prediction errors. An owned, completed balanced run opens the independent questions. | The private T05 candidate workspace and the optional model runtime are required for an actual dataset run. Classroom release needs T05 and educator approval. |
| VI-04 · حقق في الخطأ | The same worker evaluates a balanced run and an unequal run. The selection keeps the baseline examples for unchanged classes. The comparison endpoint checks the dataset/category, model settings, and fingerprints of both fixed evaluation partitions. A comparison scoped to the learner opens the independent questions. | The lab uses the original T05 candidate. Classroom release requires the same approvals as VI-03. |
| VI-05 · مهمة مستكشف الرؤية | The mission uses four existing T15 cases on RGB, labelling, prediction errors, and class balance. The authored questions are presented individually with the learner's avatar. T03 stores each server-graded response and restores the checkpoint. | This fixed draft sequence needs educator review. T15's separate mastery policy and the student difficulty transition contract remain pending. |
| T16 · لوحة المعلّم | Overview, progression requests, students, bounds and assignments, and decision history use the existing active teacher-classroom session. Overview shows started students, mean completion, pending requests, repeat errors worth reviewing, per-world results, and the class wall. | T13 still needs to register production recommendations and consume decisions. The T15 owner supplies mastery once the scoring contract is approved. |
| T14 · optional engagement | The reference implementation was checked against its 28 synthetic tests. Learner sessions can complete the observed flows with the camera off. | The MediaPipe landmark thresholds are adult research. Learner camera use and an approved support signal contract require separate review. |

Selecting عالم الرؤية on the world map opens the saved station or starts VI-01. The sequence continues to VI-03, VI-04, and VI-05 through the existing completion action. VI-02 is still reserved in the curriculum and is omitted from the playable sequence while its content is pending. T03 still controls access, saved checkpoints, and completion. If the lab cannot load its training images, the synthetic preview can open the next available station without recording training, completion, or mastery for the unavailable lab.

Across the five worlds, the introduction belongs to the lesson or station. After it, the current experiment or challenge appears with the companion's contextual dialogue. A saved interaction restores the current scene or case directly.

## Student achievements

The **إنجازاتي** button on the integrated map reads the achievements summary from `GET /v1/schools/{school_slug}/learning/worlds`. The server derives each collectible from the unique completed-station records for the active classroom membership. The fixed journey requirements exclude the reserved VI-02 station. The page shows 10 light cubes per completed station, one level per three stations, a collectible for completing each world, and the explorer wristband for completing all five worlds.

The six illustrations are transparent Blender renders of the supplied Meshy models. The world collectibles belong to the gallery and celebration. The existing wardrobe continues to offer avatar customization and its station rewards. The achievements projection uses the existing T03 records, so it requires no schema migration.

## Source versions and evidence

- T05/T07/T08 reuse comes from the [team integration branch at e4655a2](https://github.com/lay0h/lubna-ai-learning/tree/e4655a2af9990e6d5f2ef4d598adba5d8eab7720). The dataset manifest remains pinned to `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e`.
- The [T05 notebook at fe02c6f](https://github.com/lay0h/lubna-ai-learning/blob/fe02c6f/datasets/t05/T05_Dataset_Library_V2_Validated.ipynb) documents reproduction from the pinned public sources. Its verification cell checks the exact manifest and train, validation, and test fingerprints before the dataset can be used with the local preview.
- The server-only bank records its source, [T15 at a00bf95](https://github.com/lay0h/lubna-ai-learning/tree/a00bf9582ebbc8fed462f291a5951311f20d4cd2). The new release stores original case IDs and objectives with the approved T03 attempt schema. A recorded model observation is practice with a null grade. Independent questions record a server grade before advancing. Station completion and mastery remain separate.
- The [T13 handoff](T03_T13_HANDOFF.md) describes the evidence and recommendation interfaces. The draft vision activities project through the same evidence reader. Difficulty metadata stays unset until the owners approve it. A learner seeing the same underlying assessment in a later assessment track requires that track's exposure and independence rules.
- T16's review indicators count at least two distinct first independent incorrect responses to a lesson. This local reporting rule produces a review cue only. Existing server-owned mastery outcomes retain their original semantics. [T16 dashboard documentation](T16_TEACHER_DASHBOARD.md).
- T14's calibrated signals were checked against the [reference branch at f3fce70](https://github.com/lay0h/lubna-ai-learning/tree/f3fce70aac03a49c420bd1dda05d29fb0e2b91fa). Camera input is outside every CV training, grading, and progression request.

## Local preview

Build the hybrid bundle and the two Flutter web builds from `apps/student`.

```powershell
npm.cmd --prefix hybrid run build
flutter build web --debug --no-pub --no-web-resources-cdn --output build/vi-journey-preview --dart-define=LABNA_FULL_JOURNEY_PREVIEW=true --dart-define=T01_SCHOOL_SLUG=synthetic-preview
flutter build web --debug --no-pub --no-web-resources-cdn --output build/t16-classroom-review --dart-define=T03_HYBRID=true --dart-define=T01_SCHOOL_SLUG=synthetic-teacher
```

The student preview uses the reserved `synthetic-preview` school on a dedicated loopback PostgreSQL database. The teacher preview uses the normal role and classroom checks on a separate synthetic school. Existing login details for this workstation are in the ignored `.venv/runtime/vi-student.local.json` and `.venv/runtime/t16-teacher.local.json`.

From `backend/`, load the restricted runtime and migration connections for the dedicated local database, apply the reviewed local chain, and give the existing local runtime role its T01 grants.

```powershell
python -m alembic upgrade head
python -m scripts.grant_local_vision_preview_runtime
$env:LUBNA_FULL_JOURNEY_PREVIEW='true'
$env:LUBNA_VISION_STUDENT_FLOW='true'
$env:LUBNA_VISION_MISSION_PREVIEW='true'
$env:LUBNA_CV_STUDENT_ENABLED='true'
$env:LUBNA_CV_INTERNAL_PREVIEW_ENABLED='true'
$env:LUBNA_FLUTTER_WEB_DIR=(Resolve-Path '../apps/student/build/vi-journey-preview').Path
python -m uvicorn app.main:app --host 127.0.0.1 --port 8007 --no-access-log
```

For the teacher preview, use the local T16 database and its synthetic teacher school. Apply the `0008_t16` migration if the teacher table is pending. The teacher backend uses `LUBNA_FULL_JOURNEY_PREVIEW=false`, `LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE=true`, and `LUBNA_FLUTTER_WEB_DIR` pointing at `build/t16-classroom-review`. Serve it on loopback port `8008`.

The verified T05 workspace has `manifests/dataset_contract.json`, `manifests/dataset_manifest.csv` and the prepared JPEGs under `data/splits/`. Configure its absolute path as `LUBNA_CV_DATASET_ROOT` and use a separate private non-repository path for `LUBNA_CV_MODEL_DIR`. Use a Python 3.13 environment with the backend and [the optional computer-vision requirements](../ai/computer-vision/requirements.txt) for the model worker. Run the internal CV backend as a single worker so background jobs and cancellation share one queue. The local replay verified all 3,320 images and matched the reference manifest and partition hashes before mounting the candidate.

## Storage and verification

`0009_t07_t08` follows the unified `0008_t16` revision. This additive migration adds the existing T07/T08 training and comparison tables with forced RLS. A CV transaction binds the synthetic school and exact active student membership. The runtime role can select and insert both tables and update worker-related fields on runs. Candidate data and model artifacts are stored in private directories. The review database contains synthetic application records.

`test_vision_station_integration.py` exercises the preview through authenticated endpoints and a restricted PostgreSQL role, with a synthetic dataset fixture and a controlled training worker. It verifies private image responses, ownership, cancellation, fixed evaluation partitions, idempotent submission, guarded checkpoints, independent attempt history, isolation, and forced RLS.

- Backend suite: 93 passed against local PostgreSQL. The CV integration test checks authenticated training and prediction image responses using a synthetic JPEG, and same-partition run comparison using a test worker.
- Flutter: analysis passed. 22 tests passed and two opt-in live tests were skipped by the Flutter suite.
- Hybrid: type-check and build passed. The authenticated browser run verified the one-time introductions and activity transitions across the five worlds, direct VI-01 entry, synthetic-only recovery when training images are unavailable, and mission grading, resume and completion at phone and iPad sizes.
- With the original T05 candidate, a signed-in learner selected 30 images in VI-03, reloaded while the MobileNetV2 worker trained, resumed the run, and finished the independent questions. VI-04 reused that baseline and trained a second model with unequal sample counts. The browser showed both held-out results and the server recorded the independent answers. The two oversized catalog images are served as bounded thumbnails after source checksum verification.
- The teacher dashboard preview previously verified its five sections and authorized classroom switching.
- The optional physical-frame preview is at `/device-frame.html` when served by copying the existing `hybrid/device-frame.html` file into the corresponding Flutter build directory. Phone and iPad checks used browser viewport sizing. Physical iOS verification is pending.
