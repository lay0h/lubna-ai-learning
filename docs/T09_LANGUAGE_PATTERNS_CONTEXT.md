# T09 — Arabic Language Patterns & Context

Related issue: [#9](https://github.com/lay0h/lubna-ai-learning/issues/9). Reviewed source: Full Journey Preview commit `6f8d0d9afe261971d987c5de302e5771c1a33a08`. This document describes the implemented preview, not an approved production release.

## Implemented learning journey

| Station | Learning experience | Implementation |
|---|---|---|
| LL-01 — كيف أقرأ كلامك؟ | Word splitting, subword tokenization, reconstruction and sentence order | Actual local SentencePiece BPE model; 48 authored sentences across eight interests |
| LL-02 — كيف تعلمت الكلام؟ | Word frequency, co-occurrence and comparing books | Deterministic counts over 10 authored books / 200 sentences; NFC, removal of diacritics and tatweel, Arabic word extraction, authored stopwords |
| LL-03 — كيف أعرف وش تقصد؟ | Compare meanings, choose clues, predict changes and ask for clarification | Eight curated pairs / 16 sentence-clue mappings; source IDs shared with LL-02; protected independent assessment |

LL-02 co-occurrence counts distinct words appearing within the same sentence, not attention, semantic similarity or learned embeddings. LL-03 is authored contextual reasoning, not a trained word-sense classifier. No hosted API or fine-tuning is required.

## Tokenizer provenance and reproducibility

The original educational model is bundled in [the LL-01 tokenizer directory](../curriculum/drafts/ll-01/LABNA_LL01_Integration_Pack/tokenizer/). Its manifest records SentencePiece 0.2.1, BPE, vocabulary 420, SHA-256 `e54008b1a45c8abaea6aaddcc68dd4f3edf9178e74363e29ed40c0b8b2fcdd70`. Training corpus: 48 original teaching sentences and five additional word examples; no child data or assessment text. Settings: identity normalization, byte fallback, full character coverage, no input shuffle, one training thread, non-hard vocabulary limit. The model is educational, not LABNA's chatbot tokenizer. Use real pieces, including the boundary marker; do not misrepresent subwords as grammatical morphemes. Example recorded in the fixture: وكتابنا → ▁وك / تابنا → وكتابنا.

The server verifies runtime version and model fingerprint before encoding. The pinned runtime is now declared in backend/pyproject.toml. **The existing uv.lock must still be regenerated and committed before merging**; package-index network access was unavailable during this review. Do not hand-edit dependency hashes.

From backend/ on a connected development machine:

```sh
uv lock
uv sync --locked
uv run --locked pytest tests/test_t09_reproducibility.py tests/test_language_lab.py tests/test_language_library.py tests/test_language_context.py -q
```

The three existing journey tests require the repository's configured disposable test database; follow backend/README.md and do not run destructive tests against shared or production data. The new regression tests use the bundled model and normalization policy, without API calls.

## Implementation references

- Backend: `backend/app/api/language_lab.py`, `language_library.py`, `language_context.py` (authenticated, versioned student commands, scoped progress, revision checks, independent assessment).
- Frontend: `apps/student/hybrid/src/language-lesson.tsx`, `language-library.tsx`, `language-context.tsx` (RTL interactions and feedback).
- Content: `curriculum/drafts/ll-01`, `ll-02`, `ll-03`. Protected question banks and answer keys are server-side review material, not student or RAG payloads.
- Existing frontend test scripts: `language-student-test.mjs`, `library-student-test.mjs`, `context-student-test.mjs`.
- Existing package validation reports: LL-01 five tokenizer vectors and 48 sentence round trips; LL-02 all ten book counts; LL-03 eight context pairs and clue/source mappings. These reports are historical package-level evidence, not new integration test results.
- This review adds five pinned-tokenizer regression cases and six normalization cases. The six normalization examples were checked against the extracted existing function in isolation; full pytest and live browser tests have not been run.

## Integration and acceptance gates

- T03: preserve versioned checkpoints, stable item identifiers, retry/resume, and independent versus assisted responses.
- T10: retain shared sentence and context IDs; do not duplicate or overwrite its prediction/final-station implementation.
- T13/T15: verify that independently scored outcomes are projected to `word_context` and `language_pattern`, including objective mappings and teacher bounds; no claim of completed adaptive integration.
- T14: support optional approved engagement cues without requiring camera access or affecting academic scoring; verify camera-off parity.
- Verify Arabic rendering, accessibility, protected assessment isolation, cross-account authorization, and persisted outcomes on the final target branch.
- Obtain educator content approval and any school authorization before child use; package content is still draft.
- The preview branch contains other tasks and diverges from integration/graduation-final. This focused review PR targets the preview branch to avoid importing unrelated work. T18 must reconcile the final integration path and migrations; do not merge into main directly.

## Status

Implemented preview and historical package validation; fresh runtime/integration acceptance, dependency lock regeneration, and educator approval remain pending. No API spending, real student data, new model training, or production readiness claims.
