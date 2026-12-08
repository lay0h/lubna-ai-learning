# T14 — Optional Engagement Support / Adult CV Feasibility

Related issue: [#14](https://github.com/lay0h/lubna-ai-learning/issues/14). Research source: `feature/t14-cv-engagement-support` at `e6166e1ffe0ea0cc98daff1a6a47beb1e6e3165e`. Full Journey Preview reviewed at `6f8d0d9afe261971d987c5de302e5771c1a33a08`. The preview does not contain an implemented T14 shared lesson-shell integration. This handoff is a research/reference implementation, not a child-camera deployment.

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

## Verification and remaining gates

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
