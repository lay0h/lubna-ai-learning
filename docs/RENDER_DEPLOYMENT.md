# LABNA HTTPS demo on Render

Deploy one Python web service. FastAPI serves the Flutter release and its bundled React learning experience from the same HTTPS origin. PostgreSQL remains in the existing `lubna-dev` Supabase project. [Render web services](https://render.com/docs/web-services)

## Prepare the synthetic school

1. Confirm the Supabase project reference matches `lubna-dev`. The expected application revision is `0012_t18`. Ask the database operator to check `SELECT version_num FROM public.lubna_alembic_version` and confirm the restricted runtime role and RLS policies are in place. Render runs no migration, seed or reset command.
2. Provision an isolated, non-preview school with slug `synthetic-render` and display name `Synthetic school` using [`create_demo_school`](../backend/app/services/seed.py). The helper creates a student, a teacher, two classrooms and an enrollment code that expires after 24 hours. Keep all demo accounts, evidence and enrollment in this school. Keep existing schools and their application secrets intact.
3. Set a new, random application secret for this service and use the same secret when provisioning its enrollment code. For example, generate one locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and save it directly to the team's private secret store. The service uses this secret for enrollment-code digests and rate-limit identifiers. Share the randomized `student` and `teacher` passwords and the enrollment code only with authorized reviewers via that store.

The database operator can run the following once from `backend/` in the repository's Python environment. Before running it, supply `LUBNA_MIGRATION_DATABASE_URL` and `LUBNA_T01_SECRET_KEY` privately to this local process and verify the connection target against the Supabase dashboard. Use the new hosted application secret for this process. Keep the existing local configuration files unchanged. The command adds only the dedicated school and refuses to run if the expected revision or local output path differs.

```powershell
@'
import json
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.services.seed import create_demo_school

settings = Settings()
owner = settings.migration_url()
if not (owner.host or "").endswith((".supabase.co", ".pooler.supabase.com")):
    raise SystemExit("Confirm the expected Supabase target first.")
if owner.query.get("sslmode") != "verify-full":
    raise SystemExit("Use the verified TLS migration connection.")

output = Path("../.venv/runtime/render-demo-accounts.local.json")
if output.exists():
    raise SystemExit("The local synthetic credentials file already exists.")
output.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(owner, hide_parameters=True)
try:
    with Session(engine) as db, db.begin():
        revision = db.scalar(text("SELECT version_num FROM public.lubna_alembic_version"))
        if revision != "0012_t18":
            raise SystemExit("Stop and review the database revision before seeding.")
        demo = create_demo_school(db, settings.access_key(), "synthetic-render")
        with output.open("x", encoding="utf-8") as file:
            json.dump(asdict(demo), file, default=str)
finally:
    engine.dispose()
print("Synthetic review accounts saved to the ignored local runtime directory.")
'@ | uv run --no-sync python -
```

## Create the web service

In [Render](https://dashboard.render.com/), choose **New → Web Service → Git Provider** and authorize access to `lay0h/lubna-ai-learning`. Use the manual form to provide the certificate and connection together on the first deployment. The equivalent managed configuration is [render.yaml](../render.yaml). [Render web service setup](https://render.com/docs/web-services#deploy-your-own-code)

| Render field | Enter |
| --- | --- |
| Name | `labna-demo` |
| Branch | `main` |
| Root Directory | Leave blank so commands run from the repository root |
| Language | Python 3 |
| Region | Choose the Render region closest to the existing `lubna-dev` database |
| Instance Type | Free for a short synthetic demo |
| Build Command | `bash backend/scripts/render-build.sh` |
| Start Command | `bash backend/scripts/render-start.sh` |
| Health Check Path | `/healthz` |
| Pre-Deploy Command | Leave blank |
| Auto-Deploy | Off |
| Pull Request Previews | Off |

Under **Advanced → Environment Variables**, add the following. [Render environment variables](https://render.com/docs/configure-environment-variables)

| Key | Value |
| --- | --- |
| `PYTHON_VERSION` | `3.13.18` |
| `NODE_VERSION` | `24.22.0` |
| `LUBNA_HOSTED_DEMO_SCHOOL_SLUG` | `synthetic-render` |
| `LUBNA_DATABASE_URL` | The restricted `lubna-dev` runtime-role DSN, with `sslmode=verify-full` and `sslrootcert=/etc/secrets/supabase-lubna-dev.crt` |
| `LUBNA_T01_SECRET_KEY` | The private application secret used to provision this school's enrollment code |

Use the existing verified session-pooler endpoint and encode special characters in the DSN password. Keep the migration URL, database owner password and Supabase privileged API keys out of Render. Use only this table's variables instead of importing the local `.env`. [Supabase database connections](https://supabase.com/docs/guides/database/connecting-to-postgres)

Add a **Secret File** named `supabase-lubna-dev.crt` and paste the contents of the official CA certificate already used for `lubna-dev`. Render provides `/etc/secrets/supabase-lubna-dev.crt` at runtime. The start script uses Render's assigned HTTPS origin by default. For a custom domain, set `LUBNA_HOSTED_DEMO_ORIGIN` to its exact HTTPS origin with no trailing slash, and use that domain for the app and API. [Render secret files](https://render.com/docs/configure-environment-variables#secret-files), [Render default variables](https://render.com/docs/environment-variables)

## Confirm the first deployment

Open the HTTPS URL shown by Render. The service listens on Render's internal `PORT`. Open the app and its API through the assigned HTTPS origin without adding a port. `/healthz` reports process liveness. The hosted startup check verifies the TLS connection, role and approved school. Check authentication separately with the synthetic student and teacher.

Verify that the student can sign in or enroll with the dedicated classroom code, the teacher sees only the demo classrooms and progress, and the same student progress loads after signing out. Verify secure cookies and that camera access is unavailable. Render's Free service can sleep when idle, so the first request after inactivity can take about a minute. [Render Free limits](https://render.com/docs/free#free-web-services)

## Hosted scope

This configuration serves the classroom paths available outside local preview modes. The complete approved code stays in the release, including local and research workflows. The hosted configuration excludes the progression bypass, reset routes, camera and MediaPipe, gated draft vision stations with real model training and comparison, and the local-model RAG tutor. The T15 provider stays on the approved question bank. The [team testing guide](TEAM_TESTING.md) covers testing those existing integrations under their current local restrictions.

The redesigned routes with loopback rollout guards still require a reviewed hosted authorization and content rollout. Real CV training also depends on a suitable runtime and access to the authorized dataset and storage. The local RAG service requires its own approved hosted runtime and data policy. Preserve the existing teacher-controlled progression and research restrictions when planning those rollouts.
