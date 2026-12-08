# Lujain learning labs integration

Base checkpoint: `10fe6e2f2d62cc8001a4ae45e09eb6aa24675ae1`.

## Student runtime

| Source | Integrated behavior |
| --- | --- |
| [T02 #20](https://github.com/lay0h/lubna-ai-learning/pull/20) at `94a2f07` | The existing AI Around Me lesson remains available. Human vs AI and Responsible AI use the same React renderer, Flutter bridge and authenticated T03 lesson endpoints. The source item IDs, Arabic questions, options, feedback, rubric identifiers and thresholds come from the PR. |
| [T06 #19](https://github.com/lay0h/lubna-ai-learning/pull/19) at `2529c1f` | The existing T03 RGB practice now includes the PR's keyboard/touch pixel explorer and rocket canvas. Pixel inspection submits no evidence. The walkthrough, resolution quiz and browser badge remain outside the integrated runtime. |
| [T11 #21](https://github.com/lay0h/lubna-ai-learning/pull/21) at `12ef7f8` | The signed-in T15 missions remain available under their own contract. The standalone Detective cases still need a private server grading path for the paired verdict and evidence steps, followed by the existing T03 progression checks. |
| [T12 #23](https://github.com/lay0h/lubna-ai-learning/pull/23) at `6c90738` | The signed-in T15 missions remain available. The PR's prompt simulator and revision activities need a shared server rubric and a privacy-reviewed response and persistence contract before activation. |

The new T02 lesson IDs add content to previously unpublished nodes. Existing
lesson items, IDs and progression rules are preserved. The lesson API serves
option IDs and labels and holds answers and feedback on the backend. Incoming
option IDs must belong to the current item. Attempts keep the existing T03
scope, revision and replay rules.

T03 records the authored per-lesson rubric outcome. T13's approved reference
mapping is unchanged. DA-02 and DA-03 are stored as formative evidence, with no
independent mastery updates. The existing DA-01 first-attempt policy, VI-02
practice behavior and T15 grading continue to use their own contracts.

## Student progress and teacher approvals

- [T17 #26](https://github.com/lay0h/lubna-ai-learning/pull/26) at `7eb71a2`
  can display authenticated T03 completion and T13 estimates after mapping
  activity and skill identifiers to those results. Its current UI consumes
  local activity events, demo results and final-mission state. Production
  requires a scoped aggregate or explicit per-lesson reads, with empty
  estimates when independent evidence is unavailable.
- [T16 #27](https://github.com/lay0h/lubna-ai-learning/pull/27) at `8549b06`
  can reuse the display models once the backend supplies teacher-scoped
  classroom summaries. The current T13 bounds are server configuration.
  Persisted approval requests and decisions, bounds writes and an audit trail
  remain backend blockers. The browser role switcher and demo approvals
  carry no production authority. Keep approval-gated transitions closed.
