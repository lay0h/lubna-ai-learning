# T18 Five Learning Worlds integration checkpoint

Base `52df96ed323925f138d7e4b2402b1b0c32c77bd4`. Preview inspected at
`2631e7b606ba088279d4d31f95561f0d8771f130`. This checkpoint uses the
authenticated T03 roadmap and the existing Flutter-to-React bridge.

| World | Implemented here | Release gap |
| --- | --- | --- |
| Discover AI | Keeps the three published lessons and advertises the Explorer Challenge after their prerequisites. | DA-04 preview state uses a local store and exposes development-only evidence. T02/T03 need to approve the content and define server-persisted activity and evidence IDs before publishing. DA-02 preview visuals were supplied as a draft and the published DA-02 lesson remains the source for grading. |
| Visual Intelligence | Reuses the authored T06 resolution screen's image downsampling and resize controls inside the authenticated RGB/pixel lesson. The image stimulus is the existing locally drawn rocket. The RGB, CV training and comparison APIs are unaffected. | The preview's interest-image plan, introductory warm-up, resolution quiz and visual badge are outside this checkpoint. T06/T03 need to approve the exact assessed item, stimulus and formative result contract. |
| Language Lab | Registers all five preview lesson IDs in order: `ll-01`, `patterns`, `context`, `prediction`, `ll-transfer`. The published roadmap displays all five and the server enforces the prerequisite chain. | Educator acceptance is outstanding in PRs [#29](https://github.com/lay0h/lubna-ai-learning/pull/29) and [#30](https://github.com/lay0h/lubna-ai-learning/pull/30). The tokenizer, corpus demos, lesson command endpoints, final activity and evidence adapters remain preview-only. LL-05 needs its own curriculum review. |
| AI Detective | Registers the three V2 station IDs from the preview's draft mapping and the V2 finale. Joining the finale requires the three stations. The legacy cards and result identities remain separate. | The draft mapping explicitly requires T11/T03 sign-off. The server grading and scenario pack remain on the preview until approved, and legacy progress needs to stay distinct from V2 evidence. The legacy browser-graded activities in PR [#21](https://github.com/lay0h/lubna-ai-learning/pull/21) cannot supply mastery. |
| Prompt Lab | Registers the existing five station IDs and their normal progression. | T12/T03 need to approve the protected V2 draft pack before mounting its formative command routes. PR [#23](https://github.com/lay0h/lubna-ai-learning/pull/23) includes a browser-run simulated assistant. The release needs the protected server answer keys and privacy review for any prompt authoring. |

`curriculum/grade-4/approval-gated-roadmap-1.0.0.json` contains public
roadmap metadata only. The published grading release stays pinned at
`1.0.0`. T03 uses the same merged roadmap to display and deny starts
and checks prerequisites before its existing teacher-approval gate.
Approval-gated starts never allocate progress. Publishing requires
reviewed curriculum and an authoritative decision. Removing the gate
alone cannot publish a lesson with no registered package.

The resolution explorer submits no attempt or measurement. Existing RGB
attempts and hints still use their existing server endpoints and remain
formative. Existing T15 producers are the sources for new approved
independent assessments. This change introduces no skill IDs, preview
migrations, reset routes, bypass flags, or extra local persistence.

## Verification

- Run the existing backend suite with `LUBNA_TEST_DATABASE_URL` pointing
  to a disposable loopback PostgreSQL database. `test_learning.py`
  checks draft starts, prerequisites, role restrictions, published
  starts and absence of draft progress.
- Run `npm ci` and `npm run build` in `apps/student/hybrid` before
  building the Flutter web host. The build stages the sandboxed React document.
- The T07 CV validation workflow runs the backend, Flutter and hybrid
  checks on this branch. Its synthetic signed-in browser check exercises
  the three published Discover AI lessons, withheld stations, the
  resolution controls with a keyboard, server-scored RGB, reload and
  persisted practice. It rejects use of the camera or microphone.
- Backend T15/T13 integration tests cover independent evidence and
  replay. New draft stations have no runnable assessment to test until
  their owners approve publication.

The focused PR target is `integration/final-release-candidate`. Obtain
the relevant owners' approval and review exact-commit checks before
opening it.
