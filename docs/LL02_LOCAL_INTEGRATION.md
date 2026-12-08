# LL-02 local library review

Open http://127.0.0.1:8773/ with the existing synthetic student, then choose **عالم سر الكلام → سر الكلمات**. Complete LL-01 first if the station is locked. The original Language Lab station ID is `patterns` (T09). The local overlay uses `1.0.0-draft.ll02.library.1` and keeps the published curriculum and the remaining three upcoming stations intact.

The shelf layout and interaction sequence follow the supplied standalone HTML. Only its ten cover images are bundled. The original text from all 200 sentences is served through the authenticated lesson. Every book is available, independent of the profile. The shared companion uses the existing customized 3D avatar and authored Arabic dialogue.

The server computes exact surface-word counts under `ar-surface-v1`. It removes diacritics and tatweel after NFC, and excludes listed common words from the results while preserving the reader text. It counts a pair once per distinct source sentence, applies deterministic sorting, and returns up to three neighbors. It does not merge Arabic spelling forms or stems. Comparison first records an ungraded prediction. The guided example compares نجم in the space and sports books without replacing the student's original selection.

Existing classroom-scoped T03 tables pin book selection, scene, comparison, and assessment assignment. The append-only events record item and curriculum versions, book and analysis versions, chosen text and prediction, viewed source sentence IDs, timestamps, and independent answers with server-only correctness. Replaying an event does not add an attempt. The API presents one opaque question at a time. Completion grants neither mastery nor later access.

The [pack](../curriculum/drafts/ll-02/LABNA_LL02_Integration_Pack/) contains 12 RAG drafts, six possible misconception signals, 16 independent items and 16 optional practice items retained for review. The RAG drafts are outside the live retrieval index, and no question or key files are bundled. The independent bank supports four fresh rounds, then asks for review. Semantic independence, coverage, difficulty, and any later assessment or progression decisions still need T15/T16 review.

To reproduce, follow [the LL-01 local build and runtime setup](LL01_LOCAL_INTEGRATION.md), using port `8773` and the same loopback-only language feature flag. No migration is required beyond the existing `0006_t03` that provides the private visual plan. For the signed-in browser test, set `LABNA_LANGUAGE_FIXTURE` to an ignored synthetic student fixture whose LL-01 is complete and run `node library-student-test.mjs` from `apps/student/hybrid`.

The pack validator passed, all ten backend analyses matched the expected results exactly, and seven targeted PostgreSQL tests passed. Both builds passed. The compiled client did not contain protected bank/key markers.

The signed-in Edge walkthrough passed all five scenes, including ten decoded covers at 390, 820, and 1280 pixel viewport widths, book switching, frequency and relationship source sentences, guided comparison resume, and all four independent questions. Physical-device and screen-reader verification remain open.
