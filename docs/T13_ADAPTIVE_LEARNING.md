# T13 Adaptive Learning Engine

T13 reads a student's server-graded T03 activity attempts and hints under the T01 school, classroom, and membership scope. It uses Bayesian Knowledge Tracing (BKT) per skill, then runs a separate instructional policy. The policies and BKT parameters have version strings in the response. This implementation uses the T03 stack as its base while T03 is still awaiting integration with main.

## Evidence and persistence

The [version 1 skill catalog](../curriculum/learning-outcomes/t13-skills-v1.json) includes assessment designs across the labs. Two entries are mapped to T03 release 1.0.0. DA-01 uses first unassisted classification responses to fresh items. VI-02 uses the RGB lab as formative practice and remains at the cold-start estimate until an independent check is available. Other entries describe future assessments. They are not enabled as live sources. The class-balance walkthrough in the notebook uses synthetic observations.

The server adapter builds a version 1 `LearningEvidence` value from the T03 records that also back the activity-result endpoint. It carries an event ID, the authenticated membership, lab/activity/challenge/skill/objective IDs, rubric version, difficulty, attempt index, validated correctness, preceding hint count, server timestamp, and evidence kind. Its event key is namespaced by the source and progress ID. No client-facing evidence ingestion endpoint exists. T15 can reuse the service with a trusted adapter after its question, rubric, and server grade contracts are available. It should supply a stable challenge ID that identifies the same question across retries, and emit `guided` only for a verified guided-practice assessment. A fresh independent check must use a different question.

T03's PostgreSQL attempt and hint ledger is the durable record. T13 derives the profile and recommendation from a consistent snapshot at read time. No new tables or migrations are needed for this slice. The same persisted evidence and settings reproduce a recommendation. The endpoint doesn't log every recommendation read. Retries on the same question, hints, completion-only records, and camera signals never update BKT. Replayed identical event IDs are ignored, conflicting payloads are rejected by the estimator, and a challenge votes at most once. Late evidence is replayed in timestamp and event-ID order. A hint timestamp tied with an attempt is treated as preceding it.

BKT updates the posterior after an eligible response, then applies the learning transition for the next opportunity. The API exposes the resulting next-opportunity probability and a count of independent observations. Parameters are provisional (initial 0.20, transition 0.15, guess 0.20, slip 0.10). They have not been fitted or validated on LUBNA learners. The rule-based policy chooses an alternative explanation, guided practice, a fresh independent check, or a harder challenge. The API returns an Arabic message, reason, suggested difficulty, optional interest theme, and prior challenge IDs to exclude when selecting a fresh question. For DA-01, the adapter also returns the next unused authored item when a matching independent check is available. The item is null when no authored item fits, including harder challenges that T03 does not yet author for this skill. It does not update T03 completion or grant curriculum unlocks. The T16 approval restriction remains in force.

## Run the backend

From the repository root, then the backend directory:

```bash
cd backend
uv sync --locked --python 3.13
uv run --locked alembic upgrade head
uv run --locked uvicorn app.main:app --reload
```

Set the runtime database URL, migration database URL, and T01 secret key first using the [backend guide](../backend/README.md). Use the T01 session for an enrolled student. To run the full test suite, use an empty, disposable PostgreSQL database named `lubna_test_…` on loopback:

```bash
cd backend
LUBNA_TEST_DATABASE_URL=postgresql://YOUR_LOCAL_ROLE@127.0.0.1:5432/lubna_test_t13 uv run --locked pytest -q
```

Without the database URL, tests that need PostgreSQL can skip. The backend does not need notebook dependencies.

An administrator can provision teacher-agreed bounds using `LUBNA_ADAPTIVE_CLASSROOM_BOUNDS`. It is a JSON object keyed by the existing classroom UUID, for example `{"11111111-1111-4111-8111-111111111111":{"minimum":1,"maximum":2}}`. Unconfigured classes default to levels 1–2. The T16 write UI and approval service are pending. Students cannot modify these settings. Bounds constrain recommendations and do not constitute approval to unlock curriculum.

## Sample request and response

```bash
curl 'http://127.0.0.1:8000/v1/schools/example-school/learning/adaptive/skills/DA-01?interest=football' \
  -H "Authorization: Bearer ${LUBNA_STUDENT_SESSION}"
```

Illustrative response for a newly enrolled student:

```json
{
  "schema_version": 1,
  "skill_id": "DA-01",
  "mastery_probability": 0.2,
  "independent_observations": 0,
  "parameter_version": "bkt-provisional-v1",
  "policy_version": "t13-policy-v1",
  "next_item_id": "voice-assistant",
  "recommendation": {
    "action": "independent_check",
    "reason": "cold_start",
    "difficulty": 1,
    "message_ar": "جرّب سؤالًا جديدًا بدون تلميحات لنرى ما فهمته.",
    "example_theme": "football",
    "excluded_challenge_ids": [],
    "approval_required_for_major_unlock": true,
    "curriculum_unlock_granted": false
  }
}
```

Unknown and proposed skills return `SKILL_NOT_AVAILABLE`. Requests use the student's current membership. There is no input for querying another student. The endpoint follows the existing school API's `Cache-Control: no-store` behavior.

## Reproduce the notebook

From the repository root with uv and Python 3.13:

```bash
uv venv --python 3.13 .venv-t13
uv pip install --python .venv-t13/bin/python nbformat==5.11.1 nbclient==0.11.0 ipykernel==7.4.0 matplotlib==3.11.2
.venv-t13/bin/python - <<'PY'
import nbformat
from nbclient import NotebookClient

path = "notebooks/T13_Adaptive_Learning_Demo.ipynb"
notebook = nbformat.read(path, as_version=4)
nbformat.validate(notebook)
NotebookClient(notebook, timeout=90, kernel_name="python3").execute()
nbformat.write(notebook, "/tmp/T13_Adaptive_Learning_Demo.executed.ipynb")
PY
```

The notebook uses synthetic data, includes a mastery trajectory plot, and asserts the support and reassessment sequence. The same source notebook can be opened interactively with a Jupyter editor using the notebook environment.

## Future evaluation

Collect consent-appropriate, pseudonymous learning opportunities with scoped access, rubric and assessment versions, timestamps, and support indicators. Exclude raw media and engagement observations. Agree on retention, eligibility, and data access before collecting research data. Compare provisional and fitted parameters on student-level held-out samples and evaluate next-response prediction, probability calibration, and learning outcomes using independent pre/post assessments. Synthetic scenarios verify behavior but establish neither predictive performance nor educational effectiveness. T07 and T08 evaluate their separate computer vision models.
