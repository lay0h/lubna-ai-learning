# T10 — Arabic Next-word Prediction and Generation

Related issue: [#10](https://github.com/lay0h/lubna-ai-learning/issues/10). Reviewed Full Journey Preview at `6f8d0d9afe261971d987c5de302e5771c1a33a08`. This is an educational prototype, not a production language model.

## Learning experience

LL-04 (كيف أرد عليك؟) uses three guessing rounds, a book-switch comparison, a bounded reply demonstration and three independently scored questions. LL-05 (الحين عرفت سري!) is the language-world transfer challenge: six curated conversation starters, a bank of 16 draft items, four balanced strands and four independent questions per assignment. LL-05 does not generate arbitrary answers. Content is pending educator review.

The learner sees relative-strength bars, not percentages or a claim of real-world truth. The UI accepts curated choices rather than arbitrary text. Its response demonstration is disclosed as an example from the ocean book. The lesson may currently be advanced without switching books; consider requiring the comparison during pedagogical acceptance testing.

## Algorithm and version

The source is the T09 LL-02 library, 10 authored books / 200 sentences, pinned as `ll02.draft.1` with SHA-256 `d13268acac043b91f30f1b3831947082530c21d9c2a9d93f3882d9ec642e9e9c` (manifest value, enforced by runtime). Policy `ar-nextword-v1`; runtime lesson version `1.1.0-draft.ll04.reply.1`.

The model estimates conditional next-word frequencies: P(w | h) = count(h followed by w) / total observed continuations of h, for a history of one word (bigram) or two words (trigram). Counts are computed separately inside each source sentence with an explicit END token. NFC and Arabic-letter runs define surface words, with no stemming or stopword filtering. T09's SentencePiece teaching tokenizer is distinct and is not used by this model. T09 library normalization removes diacritics; the LL-04 policy does not, and Arabic diacritics may split a letter run. This is a limitation of the curated-input demonstration, not support for arbitrary Arabic text. Any normalization change requires a new version and regression fixtures.

Candidates are ordered by descending count, then lexical word order for ties. The shipped simple reply selects the highest count deterministically, appends it and recomputes the last two words; it stops on END, missing context, or eight appended words. No implicit backoff, smoothing, hosted API or neural training. The original package reference predictor truncates history to the requested suffix; the application requires exactly the specified history length and supplies the suffix explicitly. The older policy describes choosing candidate words; the current simple-experience overlay instead uses greedy selection. Document the actual runtime, not a generalized model.

## Recomputed results

An independent implementation of the documented counting algorithm was run against the exact fetched repository corpus and fixture on the reviewed commit. All ten book/seed distributions matched the reference, including counts, order and probabilities. This is a deterministic fixture comparison, not predictive accuracy, learner performance or a full Python runtime test.

For history نجم:

| Corpus | Next word | Count | Relative probability |
|---|---|---:|---:|
| Sports | الفريق | 3 | 50% |
| Sports | المباراة | 2 | 33.33% |
| Sports | صغير | 1 | 16.67% |
| Space | في | 2 | 40% |
| Space | إلى | 1 | 20% |
| Space | بعيد | 1 | 20% |
| Space | لامع | 1 | 20% |

Same seed, changed corpus, changed most frequent continuation. For the ocean example the independently recomputed trace is:

| Context | Selected continuation | Source |
|---|---|---|
| تعيش مخلوقات | كثيرة | ll02-ocean-s11 |
| مخلوقات كثيرة | في | ll02-ocean-s11 |
| كثيرة في | البحر | ll02-ocean-s11 |
| في البحر | END | ll02-ocean-s11 |

Output: تعيش مخلوقات كثيرة في البحر. Stop reason: end. The unseen two-word context كلمة مجهولة in the space corpus yields no candidates.

## Implementation and verification

- Backend: `backend/app/api/language_prediction.py`, `language_final.py`. Commands are authenticated and scoped through the lesson runtime. Events include versioned corpus identity, context, candidates, source IDs, assistance and independent assessment evidence as applicable.
- RTL UI: `apps/student/hybrid/src/language-reply.tsx`, `language-final.tsx`; frontend tests `reply-student-test.mjs`, `language-final-student-test.mjs`.
- Draft sources: `curriculum/drafts/ll-04/LABNA_LL04_Simple_Reply_Pack` and `curriculum/drafts/ll-05/LABNA_LL05_Final_Challenge_Pack`.
- Historical package validation records reference distributions, END and no-match, standalone browser walkthroughs, and protected bank checks. They do not establish final integration or educator approval.
- New `backend/tests/test_t10_reproducibility.py`: ten book fixtures, synthetic addition of examples, context order, missing context, tokenization policy, sentence boundary and END, and deterministic reply trace. These 24 parameterized cases have been added but not executed in the repository environment.

From backend/ on the development machine after synchronizing the project's dependencies:

```sh
uv run --locked pytest tests/test_t10_reproducibility.py tests/test_language_prediction.py tests/test_language_final.py -q
```

Use a disposable database for database-backed journey tests, as described in backend/README.md. Run the existing browser scripts against the approved local preview using synthetic accounts only.

## Acceptance and integration

T03: preserve progress, revision, resume and event idempotence. T09: retain shared corpus and sentence identifiers. T13/T15: confirm independent assessment objective/strand mapping to stable `next_word_prediction` evidence and exclude mere Generate/guess/book-switch interactions from mastery scoring. T14: validate optional authorized engagement cues and camera-off parity; do not link camera cues to academic scoring. T04: keep curated reply demo separate from the live RAG tutor. No raw child data or assessment keys should be sent to external providers.

Remaining gates: fresh backend/browser test runs, final integration projection and educator content approval. This focused PR targets Full Journey Preview because that branch contains the implemented stations; T18 coordinates transfer to graduation integration. It does not modify shared runtime or close the issue.
