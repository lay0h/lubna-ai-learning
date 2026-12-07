# Discovery DA-02–04 local import review

The archive files are preserved under [DA-02](da-02/REVIEW.ar.md), [DA-03](da-03/REVIEW.ar.md), and [DA-04](da-04/REVIEW.ar.md). These complete Arabic review copies are staff material. The extracted files are byte-identical to the archives. The [offline validator](validate_discovery_imports.py) is kept alongside the imports. DA-01 and published release 1.0.0 remain as they were.

| Draft | Roadmap mapping | Content and proposed assessment |
| --- | --- | --- |
| DA-02 | human-vs-ai | Six fixed teaching scenes, 96 practice scenarios, 12 formative items, eight mastery items and 14 knowledge records. Practice selects four who-can and four situation items, covers six concepts and three who-can categories. |
| DA-03 | responsible-ai | 24 two-branch teaching stories with ungraded closing, 96 practice scenarios, 12 formative items, eight mastery items and 14 knowledge records. A plan selects two stories per privacy, agency and ethics, then two practice items per each of four concepts. |
| DA-04 | explorer-challenge | 36 assessed situations across six strands, six initial assignments, and action followed by reason. It has no teaching bank or new tutor corpus. Its proposed badge and title need owner review. |

## Mappings and runtime gaps

- **DA-01 and T01**. Preserve authored aliases. Translate T01 profile keys `art_design → art` and `robotics → robot` at the draft selection boundary. The other six keys match. DA-02 and DA-03 count each item once against the union of selected interests, cap practice at four matches, and retain general inventory. DA-03 caps six teaching stories at three matches. DA-04 has no personalization. DA-01's three paired demonstrations and binary bank stay separate from these structures.
- **T03**. `version` identifies an interchange draft and `lessonKey` maps to the roadmap node ID. The three node IDs exist in the current published roadmap, while the published playable lesson registry has no entries for them. Map `promptAr` to the renderer prompt and `options[].textAr` to localized labels, preserving opaque option IDs. The offline projection demonstrates the minimal assigned question payload. The current FastAPI attempt schema accepts binary AI choices or RGB values. Opaque choices, adaptive checkpoints, branching lesson scenes, plan-order persistence and DA-04 reason-stage submission need a reviewed versioned extension. The existing scope checks, revisions and event UUID patterns should be reused. The draft validator cannot authorize an HTTP request.
- **T04**. The validator reconstructs the allowed projection from exactly five scoped knowledge fields per record. DA-02 and DA-03 supplied corpora match that projection. Both are marked draft-only. The offline projection requires the full matching scope and review phase with no active item. DA-04 has no corpus. Never index the Arabic review copies, scenarios, question banks, feedback, keys or rubrics. Scene DA-02 06 needs server-verified selection context, with its generic scenario as fallback. Production approval, retrieval scope enforcement, safeguarding, and neutral-only navigation during mastery remain open.
- **T13**. The imported policies describe provisional misconceptions and neutral support when corroborating reasoned evidence is missing. Most supplied DA-02/03 responses currently collect a single choice. A reviewed reason or evidence capture contract is needed before the proposed two-item corroboration rule can operate. Keep student identifiers and raw evidence out of tutor inputs. DA-04 supports post-assessment recommendations and never replaces previous evidence. Real disclosures need the school's safeguarding procedure.
- **T02, T15 and T16**. The existing T02 brief proposes 5/6 for DA-02 and 3/4 for DA-03. The imported rubrics propose 6/8 plus coverage checks with different dimensions. Resolve the formats and thresholds with owners before adding any grading rule. DA-02 and DA-03 each supply one mastery form. DA-04 uses separate action and reason evidence, including incomplete. Exposure must be recorded when assigned, even for abandoned forms. Prefer independent exact-subskill reassessment, and request teacher review when it is exhausted. Lesson mastery, synthesis, world readiness, teacher approval and unlock are distinct. DA-04's proposed objective and badge are absent from the current scoring contract.

## Review blockers

1. **Potential repeated evidence**. Normalized exact prompts are distinct, but some drafts reuse the same decision or inference in a similar setting. Review DA-02 `da02-m-06` against `da02-p-art-06` for an interest and what LABNA can infer. Review DA-03 `da03-m-07` against `da03-p-general-37` for secrecy requests and trusted-adult help. Review DA-04 `da04-e-21` against `da03-p-general-02` for private information requested to set a background, `da04-e-11` against `da02-p-sports-05` for inferring a specific favorite from a broad interest, and `da04-e-28` against `da03-p-space-02` for independent design after a ready suggestion. Owners can approve intentional transfer or supply versioned replacements. No authored wording or scoring was changed.
2. **Child-facing consistency**. Review the occasional Latin `AI` in DA-04 dialogue/options and confirm the Arabic equivalent with the content owner. Review branch consequences, neutral visuals, text/audio parity and reduced motion when production is authorized. DA-03 scenarios remain hypothetical and require no collection of real information.
3. **State and exposure**. DA-02 uses bounded search, so a failure to find a plan is not proof that inventory is infeasible. DA-04's supplied simulator tests stages and scoring but has no persistent exposure ledger, revision transaction or idempotent replay. Add delivery and exposure tests against the future approved service, including simultaneous submissions, changed replays, restarts, cross-class access, reason preload, exhaustion, summary disclosure and teacher gates. The source directory layout is not an ACL.
4. **DA-02 difficulty inventory**. For a synthetic student with all eight interests and seed 2, the reference selector rejected all three single-band plans and honored an introductory-plus-intermediate bound. The bank puts all 48 who-can items in the introductory band, so intermediate-only and advanced-only cannot supply the required four who-can items. Introductory-only was rejected by the bounded reference search. Decide which teacher bands are supported or review bank coverage. Preserve the hard bound and the interest cap.

## Reproduce validation locally

Run the following from the repository root with Python 3.12 or the existing research interpreter.

```powershell
$env:PYTHONUTF8 = '1'
py -3.12 curriculum/drafts/build_content.py
py -3.12 curriculum/drafts/validate_discovery_imports.py
py -3.12 curriculum/drafts/da-02/tools/validate_and_select.py
py -3.12 curriculum/drafts/da-03/tools/validate_and_select.py
py -3.12 curriculum/drafts/da-04/tools/validate_and_select.py
```

DA-04's supplied script rewrites its local VALIDATION.json. The original archive version was restored after the run. DA-01 passed 512 plans. DA-02 passed 512 practice plans. DA-03 passed 512 practice and 512 story plans. DA-04 passed 3,072 full selection plans, 3,072 targeted plans, 324 answer-pair cases and 18,432 simulated stage transitions. The repository validator joined and checked all 268 imported scored items, the staged DA-04 projection and the 28 draft-only tutor chunks. These checks do not establish educator approval or prove semantic independence.

The existing backend regression suite ran with `python -m pytest -q -rs tests/test_learning.py` from backend against a new disposable loopback PostgreSQL database. All three tests passed, including published activity persistence and resume, authenticated membership isolation and restricted-role RLS. No new package is served by the API, so the draft-specific HTTP and database tests remain pending a reviewed adapter.
