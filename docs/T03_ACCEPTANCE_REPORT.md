# T03 acceptance report

T03 starts from T01 commit `5c9203b1d5353656aa2e533a1a6e10e257d3a3f3`. The review build keeps the approved Flutter shell, hybrid journeys, classroom-scoped sessions, and saved avatar configuration. Its two reference activities use the shared RTL shell. Source provenance and the local integration changes are recorded in the [adapter template](../curriculum/ACTIVITY_ADAPTER.md).

| Issue #3 requirement | Verification evidence |
| --- | --- |
| Versioned lessons, objectives, navigation, reusable activity interfaces | The release manifest defines both published routes and objective IDs. The typed adapter hydrates saved state, forwards answers and hints, uses validated feedback and supports cleanup and companion cues. TypeScript and Vite build passed. |
| RTL shell, resume and completion | Five Edge viewport checks covered Arabic RTL, keyboard selection and progression. Signed-in reload restored T02 work and T06's last target, saved RGB values and revealed hint. |
| Schema, stable IDs, versioned results and transitions | The FastAPI suite checked invalid RGB inputs, prerequisites, scene transitions, replay and revoked sessions. The result schema records attempt and hint IDs, outcomes, activity and lesson completion, mastery, and server timestamps. |
| Two distinct lab activities run in the same shell with valid persisted results | The signed-in browser run used the team's T02 renderer and T06 Colour Lab through the hybrid bridge against local PostgreSQL under a restricted runtime role. Colour Lab records completed practice with lesson completion false and mastery null, with no skill grant. |
| T01 integration, data scoping and no separate ML model | Flutter regression tests covered access, onboarding, session behavior and avatar restoration. Backend tests covered cross-role, cross-school and same-school membership isolation and restricted-role RLS. The slice runs without an ML service. |
| Team integration readiness | T13–T15 draft seams, T04 cues, T16 approval ownership, and T18 migration/permissions dependencies are described in the [integration guide](T03_LEARNING_ENGINE.md). |

## Test results and exclusions

- Flutter analyze passed. The default Flutter run reported 16 passed and two skipped. `test/e2e/live_t01_test.dart` requires `LUBNA_E2E_FIXTURE` or `LUBNA_E2E_FIXTURE_JSON`. `test/e2e/live_learning_test.dart` requires `LUBNA_T03_E2E_FIXTURE`. Both require an explicitly provisioned synthetic school and live API. They are skipped without those fixture variables. Keep any fixture outside the repository.
- FastAPI and PostgreSQL reported 15 passed against a disposable local database. The separate signed-in Edge test exercised registration, teacher sign-in, both reference activities, server-side feedback, and saved progress after reload.
- Browser viewport verification covered 320×640, 390×844, 820×1180, 1180×820 and 1440×900. The local frame is generated from source. Captures, bundle output, dependency caches and synthetic account data are excluded from the branch.

## Handoff gates

1. Run the [hybrid launch steps](T03_HYBRID_PROTOTYPE.md) and check both references with synthetic accounts.
2. T06 owners review the async adapter hooks and provenance. T13–T15 owners review the draft evidence boundaries and retention and delivery requirements. T04 owns further companion integration. T16 owns teacher approval decisions.
3. T18 reviews migration order `0003_t01` → `0004_t03` → `0005_t03`, private schema grants, RLS, backfill behavior and deployment sequencing. The additive migration records hints and reconciles previously completed Colour Lab flags while preserving attempts, progress and T01 profiles. Shared Supabase has not been migrated for this review.
4. On physical iPhone and iPad, verify native WebView startup and session restore, both orientations, RTL keyboard and VoiceOver, WebGL avatar rendering, reduced motion, touch sliders, and suspend/resume. The browser device frame verifies responsive layouts on desktop Edge.
