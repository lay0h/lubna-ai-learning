# Discover AI local development preview

Open http://127.0.0.1:8770/ and sign in as the seeded synthetic student. In the existing student journey, open **عالم الاكتشاف** and select a stage under **معاينة المطوّر المحلية**. In each stage, **أدوات المعاينة** offers teaching-scene navigation, a fresh plan with changed interests, and resume. The existing published stations remain separate and use the original T03 adapters. The local seed fixture is in backend/.venv/discovery-fixture.json for the running review instance.

## Launch

Use a disposable loopback PostgreSQL database with a name beginning with lubna_dev_. Follow the [existing backend setup and synthetic seed instructions](../backend/README.md#synthetic-local-demo). Keep the generated development secret and synthetic password in ignored local storage.

From the repository root:

```powershell
cd apps/student/hybrid
npm.cmd ci
npm.cmd run build
cd ..
flutter pub get
flutter build web --no-web-resources-cdn --dart-define=T03_HYBRID=true --dart-define=T01_SCHOOL_SLUG=synthetic --dart-define=LABNA_DISCOVERY_PREVIEW=true
cd ../../backend
$env:PYTHONUTF8 = '1'
$env:LUBNA_DISCOVERY_PREVIEW = 'true'
$env:LUBNA_DISCOVERY_PREVIEW_STATE = Join-Path (Resolve-Path '.venv').Path 'discovery-state.json'
$env:LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE = 'true'
$env:LUBNA_FLUTTER_WEB_DIR = (Resolve-Path '../apps/student/build/web').Path
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8770
```

The API and Flutter build flags both default to off. The preview router is not registered without the server flag. A loopback database, loopback requests and an authenticated student membership are required. For this file-backed preview, run a single worker and use an ignored file path. The file retains synthetic preview checkpoints across browser and server restarts and contains protected material. It must stay on the review machine. With no state file configured, checkpoints survive browser reloads during the current server process.

## Runtime protocol and limits

Flutter keeps the existing authenticated learning gateway and exposes a named Discovery command over the existing narrow message port. The server registers a dedicated version 1 development endpoint under the school-scoped learning API. Start pins the exact draft, selected stimuli and opaque option order. Resume returns the current assigned step. Answer and checkpoint mutations require a current revision and UUID. Identical answer replays return the saved result and conflicting replays fail. Changing preview interests generates a new plan only on reset. No endpoint writes published lesson progress, emits approved mastery evidence or unlocks a world.

DA-02 selects five introductory, two intermediate and one advanced item, including four who-can and four situation items. The plan covers all six concepts and all three who-can categories and uses at most four interest matches. DA-03 selects six teaching stories and eight practice scenarios within the package caps. DA-04 persists assigned exposures across resets. Action options and reason options are mutually staged. Scoring remains internal, and targeted reassessment requires a fresh item of the same strand and subskill. Inventory exhaustion remains explicit. The protected [mastery review](../curriculum/drafts/MASTERY_CONTENT_REVIEW.md) lists unresolved content overlaps.

The preview uses authored dialogue, limited formative fallbacks and existing companion cues. Tutor, retrieval, speech and generated dialogue are outside the preview. A wrong choice can receive a neutral explanation but does not establish a misconception. The UI uses temporary scene props, text and simple interactive comparisons. Final scene animation, support routing based on corroborated evidence, owner-approved scoring rules, T15 evidence mapping, T16 teacher authorization and publication are separate decisions. Existing T02 and T06 runtime implementations remain on the published path.

### DA-01 short visual overlay

The local DA-01 entry pins draft version **1.1.0-draft.da01.visual.1** in its own preview namespace. The previous DA-01 preview records stay intact. The canonical lesson, original banks, adaptive policies and RAG projection remain source material for later reviewed support and reassessment. The short preview guides students through the introduction, three comparisons, one six-card practice grid and four assessment questions.

The 14 illustrations are bundled as image assets for the sandbox. Practice submits opaque card IDs as one set. The preview checkpoint retains per-card evidence and returns feedback after submission. Assessment shows one question at a time without answer feedback or mastery credit. Before approval, review coverage with T15. The bus prediction resembles the existing daily-bus practice family, and the fixed star-counting rule is close to formative item f-08. These questions remain provisional until that review is complete.

Set **LABNA_DA01_ONLY=1** when running the signed-in browser test to capture the four DA-01 sections at iPad size. The 3–5 minute target requires observation with learners.

The short-overlay verification passed the signed-in browser journey, including an incorrect selection, retry, the mobile practice grid, and all four assessment questions. The disposable PostgreSQL regression run passed 12 tests. The DA-01 curriculum validator, Discovery import validator and normal journey browser checks also passed.

### DA-02 short visual overlay

DA-02 pins draft version **1.1.0-draft.da02.visual.1** in a separate local preview namespace. Three comparisons, one interest interaction, three visual practice cards and four challenge questions replace the longer default preview sequence. The student's saved interests supply the eligible list when present. Preview overrides and in-lesson choices never update their saved profile. Without saved interests, لَبِنة uses a choice made in the activity.

The eight supplied illustrations have lightweight display copies in the draft. The original ZIP files were extracted under the ignored local-reference directory. Only image files are bundled. The active question and opaque options come from the server. The original bank, rubrics, misconception policy, tutor corpus and previous preview checkpoints remain intact. The short activity has no approved mastery threshold.

Set **LABNA_DA02_ONLY=1** for the signed-in browser walkthrough and optional iPad captures. The [new lesson copy](../curriculum/drafts/da-02/short-visual/lesson.json) contains the exact sequence and Arabic text.

### DA-03 short visual overlay

DA-03 uses **1.1.0-draft.da03.visual.1** in its own local preview namespace. The [authored draft](../curriculum/drafts/da-03/short-visual/visual-lesson.draft.json) supplies the exact Arabic introduction, three paired comparisons, shared three-choice practice round, trusted-adult closing and four challenge questions. All illustrations are static, with authored captions as text alternatives. Practice explanations are available after submission. The challenge delivers one question at a time and records responses by concept on the server. It gives no hints, answer feedback, approved mastery or unlock credit.

The original scenarios, progress, assessment banks, RAG and adaptive policies remain in place. The server reads the overlay's answer key from the protected server-review folder. The frontend bundles only the supplied image files. The visuals include low-resolution draft crops. Educational independence, scoring, and coverage remain subject to T02/T15 review and separate T16 progression approval. Review whether the short unsafe-message scenario adds independent evidence beyond the original secrecy and trusted-adult cases.

Set **LABNA_DA03_ONLY=1** for the signed-in walkthrough and optional iPad screenshots. DA-03 changes add the extracted overlay under curriculum/drafts/da-03/short-visual and the da03-visual.tsx renderer. The accompanying edits are in discovery_preview.py, discovery-preview.tsx, style.css, discovery-preview-test.mjs, test_discovery_preview.py and this guide.

The DA-03 signed-in walkthrough passed with practice retry, optional explanation, challenge resume and reset. It checked the practice layout at phone, iPad and desktop widths. All 14 backend tests passed against disposable PostgreSQL, including existing membership, RLS and route-exclusion tests. The authored archive files remain byte-identical. The frontend build check found no protected answer identifiers or rationale text.

### DA-04 short Explorer Challenge

Open **عالم الاكتشاف → معاينة المطوّر المحلية → تحدي المستكشف**. The overlay pins **1.1.0-draft.da04.visual.1**. A full attempt still draws six unseen scenarios across the six original strands. Each uses explicit action confirmation and then reason confirmation in the same card. The item stays on screen, and the server provides reason choices only after saving the action. A saved in-progress legacy attempt can finish in its pinned version before reset starts the new overlay. Both versions share the existing exposure ledger and the unchanged server scoring keys.

Six original items have matched illustrations. Their bytes and accessible descriptions are delivered with the authorized active item. The remaining 30 use the text card, and image availability does not affect selection or reassessment. No fixed storyboard route is exposed. The developer-only completion shows the authored closing without scoring feedback, approved mastery or unlock credit. Same-subskill reassessment still requires fresh material. Exhaustion requires teacher review rather than recycling exposed evidence.

The handoff, manifest, PNG crops and protected copy overrides are in [the extracted draft](../curriculum/drafts/da-04/short-visual/). The original 36 items, 216 option IDs and their 72 key links were checked. The short wording retains the intended scoring association, including the renamed devices in recognition items. Educator review of distractors and semantic independence, the 4–6 minute target, and the suitability of the draft crops remain open.

Changes for DA-04 are the extracted overlay, backend/app/api/discovery_preview.py, backend/tests/test_discovery_preview.py, apps/student/hybrid/src/da04-visual.tsx, apps/student/hybrid/src/discovery-preview.tsx, apps/student/hybrid/src/style.css, apps/student/hybrid/discovery-preview-test.mjs, and this guide. Set **LABNA_DA04_ONLY=1** for the signed-in browser walkthrough. The local synthetic review account fixture is backend/.venv/explorer-fixture.json.

The signed-in browser completed a text-only random round and a mixed round. It checked the locked action and resumed reason in the same card, all six scenarios, and phone, iPad and desktop layout. The synthetic review account was then reset to the introduction. All 15 backend tests passed on disposable PostgreSQL. The original bank validator and import validator passed, and the frontend bundle contains neither DA-04 assessment records nor the item illustration files.

## Verification

Run the DA-01 and Discovery import validators from the repository root. Run the three package validators from their extracted directories or via the commands in the [import review](../curriculum/drafts/DISCOVERY_IMPORT_REVIEW.md). From backend, run the Discovery and T03 pytest modules with an empty disposable loopback test database. From apps/student/hybrid, run npm test and node discovery-preview-test.mjs. The latter reads a synthetic seed fixture from the path in LABNA_DISCOVERY_FIXTURE. Set LABNA_DISCOVERY_TEST_ORIGIN to the loopback URL and LABNA_DISCOVERY_CAPTURES to an ignored screenshot output directory.

The curriculum validators passed. The backend Discovery and T03 test run passed 11 tests on disposable PostgreSQL. The signed-in browser run completed all four stages and exercised the DA-03 branches and DA-04 reason-stage resume at phone, iPad and desktop viewport sizes. The two Flutter learning-navigation widget tests passed. Browser screenshots are in the ignored backend/.venv/discovery-captures folder.

## Modified source

- Backend — app/api/discovery_preview.py, app/config.py, app/main.py, tests/test_discovery_preview.py.
- Flutter host — apps/student/lib/hybrid/hybrid_experience.dart.
- Hybrid frontend — src/activity-adapter.tsx, src/discovery-preview.tsx, src/main.tsx, src/style.css, discovery-preview-test.mjs and preview-test.mjs under apps/student/hybrid.
- Review — this guide and curriculum/drafts/MASTERY_CONTENT_REVIEW.md. The authored packages and published release were preserved.
