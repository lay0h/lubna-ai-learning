# LUBNA backend

The T01 API uses FastAPI, SQLAlchemy, Alembic, PostgreSQL, and Argon2id. The dedicated Supabase development project uses a restricted database runtime role and school-scoped row-level security. The API also enforces classroom membership and role on the server.

## Local setup

From `backend/`, use Python 3.13 and uv:

```sh
uv sync --locked --python 3.13
uv run --locked uvicorn app.main:app --reload
uv run --locked pytest
uv run --locked alembic upgrade head --sql
```

The liveness endpoint and offline migration rendering require no database. The configuration reads environment variables or the repository-root `.env` file. The [example environment file](../.env.example) contains variable names without credentials.

- `LUBNA_DATABASE_URL` is the application connection. Use a least-privileged runtime role after grants and authorization policies have been reviewed.
- `LUBNA_MIGRATION_DATABASE_URL` is the explicit Alembic connection. The initial revision creates the private `lubna` schema and Alembic tracks revisions in `public.lubna_alembic_version`. Alembic autogeneration is restricted to the `lubna` schema.
- `LUBNA_T01_SECRET_KEY` is a randomly generated secret of at least 32 bytes used to digest enrollment codes and rate-limit identifiers. Keep it out of logs and Git. Rotating it requires reissuing enrollment codes.
- `LUBNA_SESSION_TTL_SECONDS`, `LUBNA_AUTH_IP_LIMIT`, and `LUBNA_AUTH_IDENTITY_LIMIT` configure the default 30-minute session lifetime and the 60-per-IP and 10-per-school-username authentication attempt limits per minute.

For Supabase, use a TLS-verified connection and a direct connection or session pooler for migrations. Keep `lubna` outside the schemas exposed by the Data API. Credentials belong in the deployment secret store.

The development grants and policies are configured separately from Alembic. The runtime role must have no schema creation or RLS bypass privileges. Each API database transaction sets `lubna.school_slug` locally. RLS uses that value to scope school-owned rows, while the API binds the caller to the school and verifies role and classroom access. Transactions without a school scope see no school-owned rows. The rate-limit table uses global keyed digests and is accessible only to the backend role. Supabase client roles have no access to the `lubna` schema. Reproduce and verify these controls before provisioning another environment.

## Synthetic local demo

Create a disposable loopback PostgreSQL database named `lubna_dev_…`. Point both database URLs at it, set the T01 key, and run:

```sh
uv run --locked alembic upgrade head
uv run --locked python -m app.services.seed
uv run --locked uvicorn app.main:app
```

The seed command prints generated demo credentials and a shared code once. The school slug is `synthetic`, and the usernames are `student` and `teacher`. The teacher has two classrooms, and the code enrolls students in the first classroom for 24 hours. The seed command accepts only an explicit loopback URL and a development or test database name.

## T01 endpoints

Open Swagger at `http://127.0.0.1:8000/docs`. The routes below are relative to `/v1/schools/{school_slug}`. Browser requests use a same-origin HttpOnly cookie. Native and command-line clients receive a bearer token and replace it after switching classrooms.

| Method and route | Request | Result |
| --- | --- | --- |
| `POST /auth/student/register` | `{"username":"learner-27","password":"example-only passphrase","classroom_code":"…"}` | `201` with a student session and token. The shared code must be current and unrevoked. Existing memberships survive code revocation. |
| `POST /auth/session` | `{"role":"teacher","username":"teacher","password":"…"}` or the same shape with `"role":"student"` | `200` with `account_id`, `role`, `display_name`, `classroom`, `membership_id`, `expires_at`, `token_type`, and `session_token`. Sign-in selects the first active membership by join date and ID. Teacher accounts are provisioned outside public registration. |
| `GET /auth/session` | Bearer token | `200` with the scoped session metadata, without a new token. |
| `DELETE /auth/session` | Bearer token | `204`, even if the token is already inactive. Revocation applies only to the addressed school and token. |
| `GET /me/classrooms` | Teacher bearer token | `200` with `{"items":[{"id":"…","display_name":"…"}]}` for the teacher's active classrooms. |
| `POST /auth/session/classroom` | Teacher bearer token and `{"classroom_id":"…"}` | `200` with a replacement token and the original expiry. The previous token is revoked. Unknown and inaccessible classrooms both return `404`. |
| `GET /me/student-profile` | Student bearer token | `200` with the student’s avatar, interests, activity preference, onboarding completion, version, and `ETag`. |
| `PUT /me/student-profile/onboarding` | Student bearer token, current `If-Match`, and onboarding JSON | `200` with saved preferences, completion time, and a new `ETag`. Empty interests and a null preferred activity skip both questions. |
| `PUT /me/student-profile/avatar` | Student bearer token, current `If-Match`, and just the avatar object | `200` with the updated profile and `ETag`. This leaves onboarding and interests intact. |

Example onboarding request body:

```json
{
  "avatar": {"body":"#ffffff","light":"#ffffff","eye":"#c7cdd6","visor":"#252039","accessories":["star","moon"],"fly":false},
  "interests": ["robotics"],
  "preferred_activity": "hands_on"
}
```

Errors use `application/problem+json` with `status`, `code`, `title`, `type`, and `errors`. Field errors contain a field name and code. Flutter localizes `INVALID_CLASSROOM_CODE`, `DUPLICATE_USERNAME`, `WEAK_PASSWORD`, and `INVALID_CREDENTIALS` beside the relevant field. `SESSION_EXPIRED` maps to sign-in recovery and `CONNECTION_ERROR` to retry. `RATE_LIMITED` includes `Retry-After`. Missing and stale profile versions return `428` and `412`. Access responses use `Cache-Control: no-store`.

Browser cookies are HttpOnly, school-path scoped, and SameSite Strict. Cookie-based writes require a matching Origin. The browser sign-in and classroom-switch responses omit the bearer token. HTTPS is required unless `LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE=true` is explicitly set for loopback development. Native Flutter stores its bearer token in platform secure storage. See [the Flutter launch commands](../apps/student/README.md#run-against-fastapi) to serve both from the local backend.

## PostgreSQL verification

The avatar uses the existing `eye` key for inner glow and an optional `visor` input for visor color. Omitting `visor` preserves the saved value. Revision `0003_t01` adds the visor column and the five new accessory keys. Avatar writes are capped at three accessories. Historical profiles with more than three are returned intact and can be reduced the next time the student saves an edit. During deployment, apply the migration before enabling the updated backend and Flutter app.

Set `LUBNA_TEST_DATABASE_URL` to an empty, disposable PostgreSQL database on loopback with a name beginning with `lubna_test_`. Run `uv run --locked pytest` for the API and migration suites. They create and remove the schema, use synthetic rows, and verify scope isolation, revocation, and persistence. Database-independent tests run without this setting.

## Decisions to confirm with T18

- Apply `0003_t01` to `lubna-dev` in a coordinated rollout before deploying the updated backend. The development database was last verified at `0002_t01` using read-only checks. Revision `0003_t01` passed the migration and API suites on disposable PostgreSQL.
- Provision a trusted CA and configure hostname verification (`sslmode=verify-full`) for both hosted database connections. Both development connections negotiated TLS during verification, but hostname verification is pending.
- Run the staging acceptance suite with T03, T15, and T16 using the verified T01 classroom identity. Confirm the shared authorization dependency, environment and migration gates, and representative iPhone and iPad checks with T18.

- Confirm Python and PostgreSQL versions, Supabase environment ownership, runtime and migration roles, grants, private schema and Alembic version table conventions, backups, and CI migration tests.
- Agree on deployment grants and row-level policy design, and the verified identity handed off to T03, T15, and T16. T01 supplies identity and membership. Each consuming track owns its application records and workflows.
- Confirm teacher provisioning and credential recovery, username normalization, passphrase policy and compromised-password screening, and session lifetime and transport. The API denies inactive memberships and accounts on every request. Administrative lifecycle workflows remain pending.
- Confirm shared code issuance and revocation authority, digest key management, and expiry. Define proxy trust for the client IP, rate limits at the service edge, and a purge schedule for expired rate-limit buckets. Rate counters are shared across API workers in PostgreSQL. Confirm school authorization and any guardian requirements before student enrollment.
- Agree on data retention and deletion, stable avatar and interest keys, and profile version semantics. Keep preferences separate from assessment, and keep camera data outside T01.
