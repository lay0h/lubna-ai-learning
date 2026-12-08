# VI-01 local integration

Open http://127.0.0.1:8771/ with the local synthetic student and choose **عالم الرؤية → بعيون الذكاء الاصطناعي**. VI-01 follows the original five experiments from T06 worktree commit `ac72243`. The React overlay uses a single host-supplied customized avatar and authored Arabic messages. The teammate worktree was read only.

## Roadmap

| Station | Canonical ID | Local access |
| --- | --- | --- |
| VI-01 بعيون الذكاء الاصطناعي | `how-ai-sees` | Existing school and classroom membership and published prerequisite rules |
| VI-02 سر الأنماط | `how-ai-recognises` | Pending T05/T07 |
| VI-03 درّب نموذجك | `vi-train-model` | Reserved alias, pending T07 |
| VI-04 حقق في الخطأ | `why-ai-makes-mistakes` | Pending T08 |
| VI-05 مهمة مستكشف الرؤية | `vi-vision-mission` | Reserved alias, pending T15 and T16 |

The UI aliases do not update published access rules. A new VI-01 entry pins release 1.1.0; existing 1.0.0 Colour Lab rows keep their original scenes, scoring and history. A future approved migration or explicit restart policy is needed to offer the new sequence to those accounts.

## Evidence and review

The existing T03 endpoints and tables record transitions, item submissions and hints. The existing `visual_plan` field from `0006_t03` pins asset assignments from canonical onboarding interests. The option bank and answer keys stay server-side. The client receives image bytes through the authenticated bridge, so there are no public filenames or answer manifests. The resolution picture remains discoverable visually as intended. A screen reader can follow the dimensions and pixel counts, and the visual guess is optional. An equivalent nonvisual guessing activity still needs instructional review.

The warmup is an ungraded submission. RGB targets, guess at selected resolution and the three original skill-check items have server-validated feedback and append-only evidence. Retries, hints and completion do not grant mastery. Three correct skill-check responses produce a server-calculated Pixel Vision candidate. An authorized reward service is still required to grant a durable badge.

The extracted package remains under `curriculum/drafts/vi-01`. It has 12 knowledge chunks, 6 misconception signals and 24 scenario items. Objective mapping is `digital_image → VI-01`, `rgb → VI-02`, and `resolution → VI-03`. Review overlaps before independent sampling. The original pixel question overlaps with `pixel_mosaic` and `digital_tiles`. The three-color experiments overlap with `yellow_light`, `cyan_light` and `white_lamp`. The original resolution items overlap with `resolution_guess` and `compare_sizes`. Review `image_numeric` with `machine_input` and `same_origin` with `fixed_source` for shared answer cues. The package is offline review material and has no live RAG index or new independent assessment.

## Reproduction

Follow the browser build and synthetic local database setup in [Discovery local preview](DISCOVERY_LOCAL_PREVIEW.md). Use the dedicated loopback database at revision `0006_t03`. From the backend directory, enable the local student rollout and reuse the development-only settings already configured for that database.

```powershell
$env:LUBNA_VISION_STUDENT_FLOW = 'true'
$env:LUBNA_DISCOVERY_STUDENT_FLOW = 'true'
$env:LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE = 'true'
$env:LUBNA_FLUTTER_WEB_DIR = (Resolve-Path '../apps/student/build/web').Path
.venv/runtime/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8771
```

From `apps/student/hybrid`, set `LABNA_VISION_FIXTURE` to an ignored synthetic student fixture whose onboarding is complete and whose VI-01 progress is fresh, then run `node vision-student-test.mjs`.

## Verification

The pack validator passed all 24 scenarios, 16 image hashes and 40 resolution fixture dimensions. The 80 authored RGB samples matched the source images. All nine original T06 unit tests and all 17 targeted backend tests passed. The test database was disposable PostgreSQL. The Flutter web build and React type check/build passed. The compiled client contained no protected scenario or key markers.


The signed-in Edge walkthrough passed at 820 × 1180, including the five stations, companion frame, warmup, keyboard pixel navigation, all RGB targets, saved resolution and all three skill-check submissions. The general hybrid preview suite passed its 320 × 640 smoke check and timed out on an existing challenge-start click. Physical-device touch and screen-reader verification remain open.
