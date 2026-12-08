# API contracts

The implemented T01 access endpoints and their current request, session, profile, and error contracts are documented in the [backend guide](../backend/README.md#t01-endpoints). Deployment transport and cross-track conventions are pending T18 confirmation.

## T01 classroom identity

`GET /v1/schools/{school_slug}/auth/session` gives the client its account ID, role, active membership ID, classroom ID and name, and expiry. On the server, `access.authenticate` resolves a `Principal` from the request school and session credential. Its verified membership supplies `school_id`, `classroom_id`, `account_id`, and role. Revalidate the session and compare any requested classroom with the appropriate active membership before reading or writing scoped records.

| Track | T01 identity available to the consuming track |
| --- | --- |
| T03 | Student account and active classroom membership for the learning request. |
| T15 | The same verified school, classroom, and student identifiers for scoped activity data. |
| T16 | Teacher account and verified active classroom membership. Classroom switching checks the target membership and rotates the session. |

T18 still needs to approve the shared authorization dependency and identity representation, deployment origins and credential transport, reproducible runtime grants and RLS provisioning, and shared retention and audit conventions. Each consuming track owns its scoped authorization tests and workflow contracts. No consumer endpoints are defined by T01.

Proposed contract topics for Sprint 0. Confirm versioning, validation, authorization, and error conventions before selecting endpoints.

- Activity result includes an event ID, activity and objective IDs, rubric version, attempts, hints, and outcome evidence.
- Adaptation includes a bounded recommendation, reason, and any required approval state.
- Engagement support includes an approved hint or break signal. Keep raw camera frames local and transient.
- Teacher actions use classroom scope and record approval decisions.

Coordinate contract changes across T03 and T13–T18. Deduplication and version compatibility need acceptance tests.

The [T03 to T13 handoff](T03_T13_HANDOFF.md) documents the implemented server-side evidence reader, skill mappings, recommendation hook and synthetic fixtures.

## T13 adaptive learning

The student-scoped `GET /v1/schools/{school_slug}/learning/adaptive/skills/{skill_id}` endpoint returns the versioned skill estimate and instructional recommendation from the T03 evidence ledger. See the [T13 guide](T13_ADAPTIVE_LEARNING.md) for the supported skills, evidence rules, and sample response.

On the integration branch T13 reads the private T03 evidence snapshot and
converts complete graded events with `LearningEvent.t13_v1()`. The existing
T13 v1 allowlist and reference release still govern which T03 activities
contribute. The API combines that feed with persisted T15 events exactly once
per eligible challenge. Recommendations remain advisory and do not grant access
to curriculum content.

## T15 micro-challenges

T15's student-scoped challenge, attempt, hint, and reflection endpoints are documented in [T15 micro-challenges](T15_MICRO_CHALLENGES.md#api-and-provenance). The adaptive read endpoint consumes trusted T15 evidence in addition to supported T03 evidence. Teacher access and curriculum approval remain separate.

A V2-generated challenge has `template_version: "2"`. A bank fallback retains its original template version and sets the existing `fallback` flag. The assignment ID, rubric contract, answer submission and T13 scope are backward compatible. See the [T15 generation evaluation guide](T15_GENERATION_EVALUATION.md).

## Integrated journey and teacher decisions

The [team-testing guide](TEAM_TESTING.md) covers the five-world student flow, authoritative world approvals and the research modes. The [teacher dashboard contract](T16_TEACHER_DASHBOARD.md) describes classroom-scoped operations. The [Render setup](RENDER_DEPLOYMENT.md) documents the HTTPS synthetic school scope and publication gates.
