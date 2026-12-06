# T17 — Student Progress & Final Mission

The student's progress page and the final mission that connects every world (issue #17).

## تقدّمي (progress)

| What the student sees | Where it comes from |
|---|---|
| For each world: lessons **completed** (✓ أكملت) and lessons **mastered** (★ أتقنت), shown separately | The activity's own result: `completed` and `outcome.meetsMastery` |
| «أول محاولة ← الآن», for example 6/8 ← 8/8 | Per-item evidence in the result: right on the first attempt vs right by the end. Unattempted items are left out. |
| «أمرك: 1/4 ← 4/4» for written prompts | T12 `scoreHistory` |
| «تقدير المحرك التكيّفي: 86٪» | Optional T13 estimates (PR #22), shown **only** when they rest on at least one independent observation |
| Achievements (إنجازاتي) | Plain rules over recorded results only (see `catalog.v1.js` and the tests) |

**Only recorded results are shown.** A lesson with no result says «لم تبدأ», and nothing is estimated or filled in. With no records at all, the page says so. The standalone demo can show **labelled sample data** (`demo-data.js`), which is never saved to the record.

Records come from the shared `lubna:activity-result` event that T02, T06, T09, T11, T12 and the mission all emit. Invalid results and replayed event IDs are ignored, and only the latest result per activity counts, so a late, older result cannot overwrite a newer one. In the app, T03's API should be the source. Pass its results through the `storage` option.

## المهمة النهائية (final mission): a science-fair poster about the octopus

One task, one step per world, one decision at a time:

| Step | World | Skill (T13 IDs where they exist) |
|---|---|---|
| Choose the clearest prompt | عالم الأوامر | `t13-prompt-improvement` |
| Judge three sentences of the assistant's reply against an evidence card | عالم المحقق الذكي | `t13-claim-status` |
| Choose a picture resolution for printing and an RGB mix for a purple title | عالم الرؤية | `VI-03`, `VI-02` |
| Understand «عينان» in context | عالم سر الكلام | `t13-word-context` |
| Publish responsibly: remove wrong and unsupported sentences, credit the assistant | عالم الاكتشاف | `t13-responsible-use` |

At the end the student sees **their poster**, built from their own choices: the purple title they mixed, only the sentence they confirmed, and a credit line. The sentences they removed are listed with the reason. The assistant's reply is pre-written and labelled, and the evidence card keeps to its reference (Britannica Kids, checked 2026-12-06).

- **Resume:** progress is saved after every answer, and the mission restarts at the first unsolved step.
- **Camera-off:** the mission has no camera input at all. Completing the items is enough, and a test checks this.
- The mission emits one result in the shared shape, with the `world` and `skillId` of every item, so it shows up on the progress page and can feed T13.

## Files

| File | What it is |
|---|---|
| `progress.js` | Records (validate, dedupe, latest wins), summaries, first-try vs now, score growth, achievements. No DOM. |
| `mission.js` | Mission grading, resume, poster and result. No DOM. |
| `catalog.v1.js` | Worlds, lesson activity IDs, T13 skill IDs and achievement rules. |
| `mission.v1.js` | Mission content. The Arabic needs teacher review. |
| `demo-data.js` | Labelled sample results for the standalone demo page only. |
| `progress-mission-ui.js` | Prototype browser UI: `mountProgressMission(root, { catalog, mission, estimates, storage, demo, onResult })`. |
| `progress-mission.css` | Styles scoped under `.progress-mission`. |
| `index.html` | Standalone demo page. |
| `progress.test.js` | Unit tests (Node's built-in runner, no dependencies). |

## Run it

```bash
cd apps/web/src/features/progress-mission
python3 -m http.server 8000   # then open http://localhost:8000
node --test                   # unit tests (Node 18+)
```

## Integration points and open questions

- **T03**: world IDs match the curriculum release. Activity IDs match what each activity emits. The «تقدّمي» page should read results from T03's API rather than from the device.
- **T13**: the catalog uses T13 skill IDs from `t13-skills-v1.json` (PR #22). The page accepts T13's `mastery_probability` and `independent_observations` per skill. T17 never computes mastery itself.
- **T15**: the micro-challenge results (PR #24) can appear here once their activity IDs are added to the catalog.
- **T16**: teacher reports can reuse `summarize()`, which is pure and scope-free, with the T16 classroom scope applied on the server.
- **Shared contract**: this relies on the activity-result shape proposed in `docs/API_CONTRACTS.md` (as used by #19–#23). If the team changes it, `isValidResult()` is the single place to update.

## Accessibility

RTL Arabic with `lang="ar"`. Worlds are native `<details>` sections. Every choice is a real button. Status chips use words and symbols (✓ أكملت، ★ أتقنت), never colour alone. Feedback uses `aria-live`. Focus moves to the next step after each answer. Touch targets are 44px. Checked at 380px and 1000px widths.
