# Draft curriculum content package schema v1

Use the [Arabic language guidelines](ARABIC_LANGUAGE_GUIDELINES.md) for student copy and future T04 explanations. Keep the scientific reference and child-friendly explanation in separate fields.

DA-02 through DA-04 also have a [local interchange import review](DISCOVERY_IMPORT_REVIEW.md) with mappings, validation and owner decisions. Their authored source packages use a separate offline validator.

Draft packages live under this directory and load only through the offline review builder. Each package uses a JSON manifest and UTF-8 pipe-delimited source files with column headings. The manifest pins the base release and the complete scope tuple of content version, world, lesson, objective and activity. Published scenes, item IDs, scoring and progress stay on their pinned release. A future publication requires a reviewed adapter and a new immutable release.

| Layer | Schema and boundary |
| --- | --- |
| Lesson | learn.txt contains authored comparisons, companion dialogue, visual guidance and conclusions. Present both mechanisms before asking a question. The three confidence choices control navigation only. |
| Practice | practice.txt contains staff source. Each row provides two hypothetical scenarios with different mechanisms in a shared comparison family. The builder produces stable IDs, difficulty, tags, concept and misconception references, feedback, hints and visual guidance. feedback.txt distinguishes corrective guidance by concept and classification. The practice question helper returns a question payload and separate server answer ID. Keep staff source and correct feedback out of the student bundle. |
| Knowledge | knowledge.txt contains original explanations, qualifications, concept links, teaching guidance, examples, questions and source IDs. tutor-corpus.json is an allowlisted draft-only projection. |
| Adaptive evidence | misconceptions.txt defines candidate reasoning, evidence, remediation objective, knowledge IDs, fallback text and reassessment. |
| Assessment | formative.txt holds independent checks and adaptive distractor mappings. protected/mastery.txt holds mastery-only questions, answer IDs and grading rationales. Future clients may receive only the prompt and opaque options for an authorized active item. Keep these sources and the internal Arabic review document out of client builds and tutor ingestion. The folder boundary is a source convention pending runtime enforcement. |

## Validate and reproduce

From the repository root, run **py -3.12 curriculum/drafts/build_content.py --write-review** to regenerate the Arabic review and tutor corpus. Run **py -3.12 curriculum/drafts/build_content.py** to validate released identities, onboarding interest IDs, Arabic text, references, balance, semantic families, potential lexical overlap, deterministic selection and tutor scope.

In DA-01 revision 2, introductory items ask for one visible difference in how an outcome is produced. Intermediate items ask what changes when one input changes or what a second source of evidence adds. Advanced items ask students to account for uncertainty, multiple clues or a change in conditions. The bank contains 58 introductory, 28 intermediate and 10 advanced items.

The assessment review compared the setting, input, action and reason against teaching and practice. For example, the book-reader mastery item tests what a final-page trigger can tell us about reading, while the household practice examples compare schedules and sensors. The card-game mastery item asks how to verify a change in method, while practice shows how a familiar method can produce a new answer. Question concepts necessarily recur across stages. Lexical overlap and family checks help catch accidental reuse, and educators still need to review semantic independence.

## Track integration

- T03 can adopt the opening comparisons and phases in a new release. Persist the exact exercise order, item IDs, option order and selected content version with server-side progress. Seed and answers stay server-side. Resume resolves pinned IDs and prior options independently of later interest changes. A comparison is the only deliberate repeat of a family, with two distinct items in one exercise. The builder performs no database writes.
- T13 can pass server-validated responses to the candidate helper. Reusing one item never counts twice. After a hint or explanation choose a different unused formative or practice family for the same concept and check the reason. With insufficient evidence, offer general support or return to a comparison. A candidate has no grade effect.
- T04 can receive the validated scope, candidate concept IDs, sanitized evidence, approved knowledge and teaching objective. Generate a short explanation and validate before display. Use the six draft fallbacks only after approval if generation fails or exceeds scope. Do not forward raw student responses, item IDs joinable to protected records, keys or rubrics. The export omits all scenario examples, questions, answers and scoring fields. Retrieval fails closed on missing scope or active item. A deployed service must additionally require educator approval, a runtime ACL and server authorization.
- T02, T15 and educators review Arabic wording, scientific nuance, accessibility and semantic independence beyond the automatic checks. The proposed 6/8 plus one correct in each dimension is a draft grading rule. Teacher progression remains a separate server decision.
