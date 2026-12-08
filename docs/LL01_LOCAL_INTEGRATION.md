# LL-01 local integration

Open http://127.0.0.1:8772/ and use the existing synthetic student account. Select **عالم سر الكلام → كيف أقرأ كلامك؟** from the ordinary student roadmap.

| Station | Runtime ID | Local scope |
| --- | --- | --- |
| LL-01 كيف أقرأ كلامك؟ | `ll-01` | T09 draft integrated |
| LL-02 سر الكلمات | `patterns` | Existing canonical ID, pending T09 |
| LL-03 سر المعنى | `context` | Existing canonical ID, pending T09 |
| LL-04 وش الكلمة الجاية؟ | `prediction` | Existing canonical ID, pending T10 |
| LL-05 مهمة مستكشف اللغة | `ll-transfer` | Reserved, pending review |

The available repository contained the published Language Lab roadmap and T03 contracts. No standalone T09 or T10 source was in its worktrees or tracked branch references. The draft rollout leaves the published manifest and Prompt Lab and Detective worlds intact. It only enables LL-01 on an explicit loopback configuration.

## Tokenizer and content

The [extracted pack](../curriculum/drafts/ll-01/LABNA_LL01_Integration_Pack/) contains 48 authored sentences, 3 word-order experiments, 12 RAG drafts, 6 misconception definitions and the separate 24-item protected bank. The 12 independent items are eligible for the local skill check. The 12 practice-bank items remain for educator review. Teaching interactions use the authored sentence and order libraries. The onboarding aliases are `art_design → art` and `robotics → robots`; the other six match directly. General fallback offers three authored examples.

The pinned offline SentencePiece 0.2.1 runtime computes pieces, IDs, and decoded text from the included 420-piece educational BPE model. The server checks the model hash. No language-model weights or external inference are needed. The five vectors and all 48 supplied sentences round-trip as authored. The activity accepts only supplied sentences. The model can normalize other whitespace and may represent unseen symbols as bytes. The UI explains the boundary marker and distinguishes the demo from LABNA's conversational tokenizer.

## Evidence and access

The school-scoped `POST /v1/schools/{school_slug}/learning/language/v1/ll-01` API uses the existing student session and classroom membership. It uses `lesson_progress.visual_plan` and append-only `activity_attempts` from the existing T03 schema. There is no new migration. Checkpoints, order attempts, sentence IDs, tokenizer fingerprint and options submitted in the skill check are recorded under a revision and event UUID. After both valid arrangements, the skill check assigns one unseen item per objective, returns one question at a time with opaque options and provides neutral completion. Four rounds exhaust this draft bank and require review. Completion, mastery, tutor context, and later station approval remain separate. Representation is covered in practice and has no mastery claim.

The RAG and misconception drafts have not been indexed. T15 review is needed for independence, coverage and difficulty. T16 approval is needed for later progression. Physical-device touch and assistive technology verification remain separate.

## Local launch

Use the normal Flutter hybrid build and an existing loopback-only synthetic database at revision `0006_t03`. This preview uses an isolated Python 3.13 wheel folder, leaving the production lock unchanged.

```powershell
# From backend after building Flutter and the hybrid bundle
$env:PYTHONPATH = (Resolve-Path '.venv/ll01-tokenizer').Path
$env:LUBNA_LANGUAGE_STUDENT_FLOW = 'true'
$env:LUBNA_VISION_STUDENT_FLOW = 'true'
$env:LUBNA_DISCOVERY_STUDENT_FLOW = 'true'
$env:LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE = 'true'
$env:LUBNA_FLUTTER_WEB_DIR = (Resolve-Path '../apps/student/build/web').Path
.venv/runtime/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8772
```

Run the pack validator with the same Python path. Run `pytest tests/test_language_lab.py tests/test_vision_lab.py tests/test_learning.py` against disposable local PostgreSQL. From the hybrid directory, set `LABNA_LANGUAGE_FIXTURE` to an ignored, onboarded synthetic fixture with fresh LL-01 progress and run `node language-student-test.mjs`.

For Windows CPython 3.13, provision the ignored runtime folder from the backend directory with `python -m pip install --target .venv/ll01-tokenizer --platform win_amd64 --python-version 3.13 --implementation cp --abi cp313 --only-binary=:all: sentencepiece==0.2.1`.

## Results

The pack validator, five targeted PostgreSQL tests, React type check/build and Flutter web build passed. The signed-in Edge walkthrough passed all five scenes at 820 × 1180, including saved tokenizer output, both valid word orders and three independent questions. The completed view was also checked at 390 and 1280 pixels wide. The frontend bundle did not contain protected question/key or training corpus markers.

The Language Lab roadmap uses the shared Visual Intelligence station layout. Its four upcoming stations show short Arabic summaries alongside the upcoming state. LL-01 reads learner dialogue from the local copy overlay using the existing scene IDs, leaving the supplied pack, pinned assessment versions, and published T09/T10 ownership intact.
