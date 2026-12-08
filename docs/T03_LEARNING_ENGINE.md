# T03 curriculum and lesson engine

T03 is based on T01 commit `5c9203b`. It uses the same app, identity, school-scoped session, membership and PostgreSQL database. After real student sign-in or onboarding the learning map opens directly. Students can reach their existing profile and avatar editor through «ملفي». LABNA uses the student's saved body, light, glow, visor and accessories in the map and lesson shell.

## Content sources and decisions

| Source | How this release uses it |
| --- | --- |
| `README_Discover AI.md` | Preserves the opening companion line, everyday discovery question, and caution that products may use different technologies. The approved T02 reference adapter imports the branch's eight binary examples, item IDs, feedback, objective DA-01 and draft rubric `da-around-1`. |
| `Visual_Intelligence_Grade4_Technical_Guide.md` | Preserves Colour Lab's light-mixing interaction. The T06 reference uses yellow, cyan and white with three 0–255 channels and its published ±5 practice tolerance. Completion of Colour Lab does not grant the full Vision skill. |
| `README_Lang.md` | Preserves Patterns, Context, Prediction and the named Detective locations. The secret case requires all four prior cases. The authored reference uses Arabic corpora, rules and evidence, with a distinct insufficient-evidence verdict. These nodes remain unfinished. |
| `02-LAYAN_DATA_LEARNING.md` | Tags Data & Learning as a strand across worlds. The ten competency stages live alongside the five worlds with an empty configurable mapping pending team approval. |

T02's source brief proposes a third “لست متأكداً” choice and broader assessment, while the approved branch activity has two choices and an existing threshold. Keep the reference behavior until the owner confirms a new version. The source brief supplies the Explorer Challenge outline, which remains unpublished. Layan proposes curated photo training while the Visual Intelligence guide proposes handwriting and drawing-based experiments. That decision affects later Vision activities, which remain with their owners. No new stories, answers, assessment thresholds or lab activities were added.

## Run and verify the unified app

Use the [hybrid launch guide](T03_HYBRID_PROTOTYPE.md) with a disposable local database migrated through `0005_t03`. Sign in through Flutter and open either Discovery or Vision. Both activities open inside the same RTL React lesson shell. The desktop device frame wraps the same signed-in application.

Use the device and orientation controls in the development frame to switch between iPad and iPhone. Browser captures are generated locally by the test commands in the [hybrid launch guide](T03_HYBRID_PROTOTYPE.md).

## World hub artwork

The portrait-first hub uses independent isometric diorama layers, a pastel background, a rising route, real RTL labels and hit targets, and the existing WebGL LABNA model. Activating a world animates the companion before opening its roadmap. The profile control returns to the approved T01 profile page. System and map motion settings bypass travel and zoom animation. The selected world and challenge stay in memory while navigating within the journey. Server progress determines availability and resume across sessions.

The five transparent WebP sprites in [the Flutter world assets](../apps/student/assets/worlds/) were made with the built-in image generator as original LABNA artwork. The shared prompt requested an isolated premium 3D toy-world render with rounded pearl ceramics, ambient occlusion, glass, a slightly elevated frontal isometric camera and an oval island base, with a transparent background and no characters, text or interface elements. The five subject prompts were a lavender smart-home city with a robot-head gate, a cyan optical laboratory with RGB experiments, a mint library and sentence machine, a peach detective campus with a sealed vault, and a pink invention studio with speech bubbles and idea bulbs.

The inner roadmap draws its own scrollable route, status labels in the existing curriculum order, and freestanding props. The full diorama sprites are used only in the hub. The built-in image generator produced one transparent isometric toy-prop atlas, split into five WebP assets in the same Flutter directory. The prompt specified a smartphone, smart-home device and beacon for Discovery, a lens and RGB cubes for Vision, a mint book and speech tokens for Language, a magnifier and stamped file for Detective, and a speech bubble, pencil and bulb for Prompt. It excluded terrain, buildings, characters and text. Checkpoint markers use existing approvals and prerequisites, including the secret-case gate, so the redesign adds no curriculum or migration.

Run `flutter analyze --no-pub` and `flutter test --no-pub` from the Flutter app. Set `LUBNA_T03_E2E_FIXTURE` to a local synthetic fixture file using the existing T01 fixture fields. The T03 test uses the seeded `student` account. In the backend run Ruff and `pytest` with a disposable loopback database named `lubna_test_…`. The integration suite validates PostgreSQL migration metadata, both lesson results, revision checks, replay safety, session restoration and role/school isolation.

## APIs and ownership

Routes are relative to `/v1/schools/{school_slug}/learning`. T01 authenticates cookie and bearer traffic, validates origin for cookie writes and resolves an active student membership on the server.

| Route | Contract |
| --- | --- |
| `GET /worlds` | Catalog and node status for the active membership. |
| `POST /lessons/{lesson_key}/start` | Starts or returns a pinned version. Checked against catalog publication, prerequisites, and configured approval gates. |
| `GET /progress/{id}` | Current revision, scene, submitted and correct item IDs, completion, mastery and public activity manifest. |
| `PATCH /progress/{id}/checkpoint` | `{scene, revision}`. Only adjacent authored scenes can be entered. Required active work blocks moving forward. |
| `POST /progress/{id}/attempts` | `{event, revision, item, answer}`. The UUID identifies an idempotent submission. Answers are an option ID or three integer channels. Returns feedback, correctness and current progress. |
| `POST /progress/{id}/hints` | `{event, revision, item}`. Reveals the next authored hint and records a timestamped hint event. The same event replays the same reveal. |
| `GET /progress/{id}/result` | Version 1 result snapshot. The contract contains the pinned curriculum, stable world, lesson, activity and objective IDs, a server timestamp, attempts with responses and correctness, and explicit hint events. |

Publish future versions in separate immutable manifests and keep old versions registered while progress refers to them. The result separates `activityCompleted`, `lessonCompleted` and nullable `mastery`. Colour Lab yields `evidenceKind: "practice"`, can complete the activity, and leaves lesson completion false and mastery null. It grants no Pixel Vision skill. Configured major approvals stay locked until T16 provides verified decisions. This release publishes one reference activity per lesson.

### Track interfaces

- **T04** receives authored scene dialogue with a phase and activity cue. The current adapter is on-screen text and the existing companion renderer. A future provider can supply voice and animation using approved line IDs.
- **T13** can use the versioned server evidence as input to recommendations once a purpose-scoped consumer contract is approved. Recommendations cannot change lesson state.
- **T14** can propose bounded presentation cues. The slice works with cameras off and stores no camera, sensor or inferred engagement data.
- **T15** can consume attempt outcomes and hint usage. Practice completion is evidence only and cannot become a mastery claim without a separate approved assessment rule. The current result endpoint is self-scoped. Service-to-service authorization, retention, delivery semantics and shared downstream DTOs remain subject to team approval.
- **T16** supplies a scope-verified decision for a teacher-controlled major transition. No approval decision is simulated in the API.
- **AI Tutor** is represented by nullable `integration.tutorTrack`. Future guidance receives approved context and bounded tools. T03 owns facts, scoring, progression and authorization. There is no model or network tutor in this slice.

### Migration coordination

`0004_t03` follows `0003_t01`. It creates membership-scoped progress and replay-safe attempts with school RLS. `0005_t03` adds replay-safe hint events with the same school RLS and reconciles legacy Colour Lab lesson flags without removing attempts or altering T01 profiles. The runtime role needs `SELECT, INSERT, UPDATE` on lesson progress and `SELECT, INSERT` on attempts and hints. PostgreSQL enforces school scope. FastAPI additionally checks classroom and membership for every progress and evidence route. T18 must confirm grants, role ownership, retention, API contracts, and deployment sequencing before shared migration. Only disposable local databases were migrated.

See the [activity adapter template](../curriculum/ACTIVITY_ADAPTER.md).
