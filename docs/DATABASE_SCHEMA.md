# Database schema

## T01 — Student and classroom access

The initial T01 migration defines a private `lubna` schema. The PostgreSQL deployment and shared contracts are pending T18 confirmation.

| Tables | Data and constraints |
| --- | --- |
| `schools`, `accounts`, `classrooms` | UUID identifiers, school-scoped classrooms and usernames, and student or teacher roles. Both roles use usernames and Argon2id password hashes. Teacher accounts are pre-provisioned through an approved workflow. Student records require neither email nor phone. |
| `classroom_enrollment_codes` | Shared classroom codes with a stored digest, expiry, and revocation timestamp. Multiple students can enroll with the same valid code. Revocation stops new enrollment. Existing memberships are managed separately. |
| `classroom_memberships` | School- and classroom-scoped account membership with a join date and optional end date. Composite foreign keys verify the school, role, and optional enrollment code's classroom. Partial unique indexes permit one active classroom per student and multiple active classrooms per teacher. |
| `sessions` | An opaque token digest, issuance, expiry, and revocation, scoped to one membership. Account, role, and classroom derive from that membership. |
| `auth_rate_buckets` | Keyed digests of authentication rate-limit subjects, minute window starts, and attempt counts. PostgreSQL updates each counter atomically across API workers. |
| `student_profiles`, `student_avatar_accessories`, `student_interests` | Student-only profile with white avatar defaults, colors, flight preference, optional preferred activity, onboarding completion, and a version for future concurrent writes. Child tables store unique catalog keys for accessories and interests. Skipped questions are represented by no interest rows and a null preferred activity. |

See [the T01 backend guide](../backend/README.md) for migration verification and pending decisions.

## Cross-track data

Proposed entities include classroom membership, lessons and rubric versions, activity attempts/results, skill profiles, teacher bounds, and approvals. Keep outcome, mastery, and unlock records distinct. Confirm identifiers, classroom isolation, retention, and migrations before adding schema files.

Child camera frames and video are outside the persistence model. Any proposed engagement metadata requires a privacy review and minimization decision.
