# T14 — Optional Engagement Support / Adult CV Feasibility

The original adult feasibility study is documented below. The integrated preview reuses the temporal engine and camera lifecycle reviewed in PR #31 at `f3fce70aac03a49c420bd1dda05d29fb0e2b91fa`. The notebook remains on `feature/t14-cv-engagement-support` at `e6166e1ffe0ea0cc98daff1a6a47beb1e6e3165e`. [Issue #14](https://github.com/lay0h/lubna-ai-learning/issues/14) · [PR #31](https://github.com/lay0h/lubna-ai-learning/pull/31)

## Integrated lesson support

The Flutter-hosted lesson shell offers «أبي مساعدة» inside active activities across the five worlds. The overlay uses the authenticated display name and saved 3D companion. Breaks and games leave the active lesson mounted and restore button focus on resume. Visual Intelligence pauses polling and displaying model results while the panel is open. The existing backend can finish a model run in flight. The game runs locally with two difficulty settings. Its outcomes and support choices stay in memory and have no academic API or storage fields.

The shared start button arms automatic support when the activity opens. A resumed checkpoint still offers student-requested support. In the adult research preview, a researcher who has opted in can select «شغّل الكاميرا لهالدرس» at a resumed checkpoint to start the camera explicitly without restarting the activity. If the browser blocks camera access, the preview directs the researcher to the site's permission settings. Two successful, voluntary hint requests can offer a break in activities that already expose hints. In the adult research preview, one newly sustained movement is sufficient to offer support. The existing thresholds remain 1.4 seconds for mouth opening, 0.8 seconds for bilateral eye closure, and 1.6 seconds for the head-turn proxy. Face presence remains an observable research signal. The seven-minute cooldown begins when an automatic notification opens and persists between learning units within the same open journey. Cooldown events are discarded. A student can request support at any time in the active lesson, including during cooldown.

## Optional adult research setup

1. Launch the dedicated loopback Full Journey Preview according to the [stable checkpoint guide](STABLE_CHECKPOINT.md). Use a separate synthetic student account for a consenting adult researcher. Set `LUBNA_T14_ADULT_RESEARCH_STUDENT_ID` to that account's authenticated UUID for this local backend process. The server rejects this setting outside the loopback synthetic preview.
2. Build the hybrid bundle using `npm run build` from `apps/student/hybrid`. From `apps/student`, run the debug Flutter web build below. Point `LUBNA_FLUTTER_WEB_DIR` at the resulting absolute `build/t14-preview` directory.

   ```powershell
   flutter build web --debug --output build/t14-preview --dart-define=LABNA_FULL_JOURNEY_PREVIEW=true --dart-define=T01_SCHOOL_SLUG=synthetic-preview --dart-define=LABNA_T14_RESEARCH_CAMERA=true
   ```

3. Obtain the pinned runtime and model into the ignored workspace directory, then stage them into that build from the repository root.

   ```powershell
   $researchFiles = Join-Path (Get-Location) '.venv/runtime/t14-artifacts'
   New-Item -ItemType Directory -Force -Path $researchFiles | Out-Null
   npm.cmd install --prefix $researchFiles --no-save --ignore-scripts @mediapipe/tasks-vision@0.10.21
   $faceModel = Join-Path $researchFiles 'face_landmarker.task'
   Invoke-WebRequest 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task' -OutFile $faceModel
   node ai/engagement/stage-research-runtime.mjs (Join-Path $researchFiles 'node_modules/@mediapipe/tasks-vision') $faceModel
   ```

   The authorized account can select «السماح بالكاميرا» beside «خزانتي» and «إنجازاتي» on the map. The choice is held in memory while the journey stays open. The browser requests its own camera permission and loads the pinned local runtime and model only after the researcher presses Start inside a lesson. The browser parent owns capture. The sandboxed lesson receives status and the presence of a new qualifying trigger through a restricted versioned channel. Camera frames, landmarks and scores stay in memory in the parent. Closing the lesson, selecting «إيقاف الكاميرا», hiding the page or opening the support panel releases camera tracks. [MediaPipe Face Landmarker Web guide](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker?tab=Web)

4. To exercise the signed-in browser checks, run `node engagement-browser-test.mjs` from `apps/student/hybrid`. Set `LABNA_T14_ENROLLMENT_FIXTURE` to a local ignored JSON file with a synthetic enrollment `code` and `LABNA_T14_RESEARCH_FIXTURE` to the ignored JSON credentials for the authorized synthetic researcher. The test defaults to loopback port 8014.

Camera capture is browser-only in the adult research preview. Normal accounts and native WebViews have the camera-independent overlay. T18 still needs to coordinate deployment review. Independent adult validation, physical device verification, school authorization, and an approved parental consent and child assent process remain open.

## Integration verification

- Signed-in Edge testing opened a lesson in each of the five worlds. It verified the start gate, Arabic greeting, top modal, focus restoration, preserved practice selection, break and game, and absence of learning API requests while using support. This run used the optional `LABNA_T14_TEST_LIGHT_RENDERER=true` browser fixture. The separate hybrid viewport suite checked the 3D mascot and lesson completion across five viewport sizes.
- The signed-in adult research path loaded the pinned MediaPipe model using a synthetic browser camera. It exercised an injected qualifying trigger, cooldown suppression, pause and resume, reduced motion, permission denial and revocation, track shutdown on lesson exit, and same-origin model asset requests.
- The original 28 synthetic research checks and eight policy and game tests passed. The integration run also passed 97 backend tests and 22 Flutter tests. The two opt-in Flutter live tests were skipped in the standard Flutter suite. Flutter analysis reported no issues.

## Model and scope

V1 used BlazeFace. V2 uses pretrained MediaPipe Face Landmarker (478 landmarks and 52 blendshape coefficients) with a temporal-rule engine, not additional model training. The adult V2.2 browser experiment loads MediaPipe Tasks Vision 0.10.21 and Face Landmarker float16/1, runs inference locally and lets consenting adults keep or discard five-second trials. The calibration HTML was reviewed from the existing private file, not imported into the production app. External CDN model/runtime loading requires separate dependency, privacy and deployment review.

Observable research features: face detected, jaw opening coefficient, bilateral eyelid closure coefficients and a rough 2D head-turn proxy based on cheek/nose landmark offsets. These are not emotion, fatigue, attention, gaze, identity, ability or educational mastery estimates. The movement flags remain adult-research diagnostics; do not use them as automatic learner support triggers. In particular, a missing face does not imply disengagement.

## Recorded calibration results

Source: `research/t14/LABNA_Image_detection.ipynb`, stored outputs. 36 adult trials, 1,800 frames, seven intended action labels (neutral, talk, smile, mouth, eyes, turn, absent); six talk trials and five per other label. Reported mean inference latency: 42.78 ms in the recorded environment.

| Configuration | Mouth threshold | Eye threshold | Turn duration | Trial exact-match |
|---|---:|---:|---:|---:|
| Baseline | .55 | .65 | 1800 ms | 30/36 = 83.33% |
| Candidate | .45 | .55 | 1800 ms | 33/36 = 91.67% |
| Final | .45 | .65 | 1600 ms | 34/36 = 94.44% |

Fixed rules: mouth 1400 ms, bilateral eyes 800 ms, absolute turn proxy .22, absence 3000 ms, maximum consecutive frame gap 450 ms. Reversed timestamps reset the live rule timers.

| Observable flag | TP | FP | FN | TN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sustained mouth opening | 5 | 0 | 0 | 31 | 1 | 1 | 1 |
| Bilateral eye closure | 5 | 0 | 0 | 31 | 1 | 1 | 1 |
| Head-turn proxy | 3 | 0 | 2 | 31 | 1 | .60 | .75 |
| Explicit face absence | 5 | 0 | 0 | 31 | 1 | 1 | 1 |

The counts are derived from the saved trial totals and per-signal metrics. Macro precision 100%, recall 90%, F1 93.75%. No false positives were reported in these calibration trials; that is not evidence of a zero false-prompt rate in actual lessons.

These are same-dataset calibration results, not held-out testing, independent model accuracy, or child validation. Participant count and participant-level split are not established in the notebook. The required local CSV files were not available in the checked repository or file search, so the original empirical replay was not rerun. The reviewed notebook no longer displays individual trial/frame rows, retaining aggregate outputs. Do not commit raw adult feature traces, names, video, images or landmarks. The original commit remains unchanged in history.

## Configuration reconciliation

The notebook's early MotionEngine uses the baseline CONFIG; the later replay uses explicit baseline/candidate/final configurations. The adult V2.2 browser HTML runs the baseline and candidate, not the notebook's final configuration. Therefore the reported final 94.44% must not be attributed to the existing browser demo. The new reference engine explicitly implements the final calibrated configuration for future adult-only validation.

## Reference implementation

`ai/engagement/engagement-policy.mjs` separates:
- AdultMotionEngine: local ephemeral observable signals with finite-value checks, consecutive durations, gap/reversal reset and unknown-input handling.
- AdultCameraSession: camera defaults off; an explicit adult research consent flag and separate start action are required; video only, revocation stops tracks, delayed permission grants after disable are discarded, background and ended-track handling. Browser adapter must call setForeground on visibility/page lifecycle and disable on unmount. This is not a server parental-authorization implementation, and is not wired into learner routes.
- supportSuggestion: only explicit hint/break requests or a proposed ten-minute elapsed-session reminder in allowed teaching/practice modes; optional and dismissible, no camera input, no grade/progression output. Ten minutes is a proposed UX default, not a validated threshold. Independent assessment/investigation modes receive no automatic prompt or hint; an explicit learner-controlled break remains a separate UI responsibility.

The support contract passes only the kind and Arabic prompt text; no raw observation, camera status, identity, grades or ability inference. Nothing in this module uploads or stores video or feature traces. No claim is made about network behavior of the complete application until integration tests pass.

## Original research verification and review gates

28 synthetic checks passed when the exact committed class/function definitions and check functions were exercised in a JavaScript execution environment, with simulated timestamps, feature vectors and mocked media streams. This is not a physical webcam test, browser permission test or repository CI run.

Run the standalone regression file from repository root:
```sh
node ai/engagement/engagement-policy.test.mjs
```

Before child deployment or issue closure:
1. Keep research camera disabled for learners; obtain school/parent authorization and separate child assent/opt-in under a reviewed policy before any authorized child pilot. Do not treat the adult self-consent flag as parental authorization.
2. Integrate the camera-independent support contract through the T03 shared lesson shell in every lab, with T04 receiving only approved hint/break suggestions and T18 coordinating the integration.
3. Verify camera-off equivalence across all five worlds, explicit opt-in, denial, revocation, route unmount, hidden tab, pending permission, model failures, browser/device coverage and immediate track stop. No forced participation or academic consequences.
4. Conduct authorized independent adult validation, with participant-disjoint holdout where feasible, and measure real false prompts and latency. Validate the selected final configuration on the browser/device matrix.
5. Inspect network traffic and storage end-to-end; never upload/store learner images, video, landmarks or raw movement scores. Verify no support signal affects grading, mastery, difficulty or progression.
6. Teacher/educator and privacy review of optional Arabic prompts and consent controls. Do not claim production readiness.

The draft PR is based on the existing T14 research branch and targets graduation integration, with only T14-specific changes. The source branch is behind the integration base; T18 must reconcile it before merge. No merge or issue closure is requested.
