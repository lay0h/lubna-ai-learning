# T17 — Student Progress & Final Mission

The student's progress page and the final mission that connects every world (issue #17).

## تقدّمي (progress)

| What the student sees | Where it comes from |
|---|---|
| For each world: lessons **completed** (✓ أكملت) and lessons **mastered** (★ أتقنت), shown separately | `completed` from the activity's result. Mastery comes from **T13** when it has evidence for the lesson's skills (probability ≥ 0.95, a provisional BKT convention to agree with T13), otherwise from the activity's own rubric (`outcome.meetsMastery`). |
| **قبل ← بعد** for each world (for example 1/3 ← 3/3) | Two **parallel 3-question checks** per world (`checks.v1.js`): the pre check is offered only before the world has any recorded result, and the post check once a lesson in it is completed. They cover the same skills with different questions, so "after" is not just remembering "before". |
| «أول محاولة ← الآن» inside a lesson | Per-item evidence: right on the first attempt vs right by the end. This shows correction within a lesson, not learning over time, which is what the pre/post checks are for. |
| «أمرك: 1/4 ← 4/4» | T12 `scoreHistory` |
| «المحرك التكيّفي: متمكّن / في الطريق / يحتاج تدريبًا أكثر» | T13 estimates (PR #22), **shown as words, never as a percentage**, and only when there is at least one independent observation. Teachers can see the numbers in T16. |
| Achievements, each unlocking an **accessory for Lubna** | Plain rules over recorded results only. The accessory IDs are the avatar's own (glasses, crown, star…). `unlockedAccessories()` reports them, and applying them is a T03/T04 decision. Pixel Vision unlocks the glasses, as in the Grade 4 visual guide. |

**Only recorded results are shown.** A lesson with no result says «لم تبدأ», and nothing is estimated or filled in. The standalone demo can show **labelled sample data** (`demo-data.js`), which is never saved. Records come from the shared `lubna:activity-result` event: invalid results and replayed event IDs are ignored, and only the latest result per activity counts. In the app, T03's API should be the source.

## المهمة النهائية (final mission): a science-fair poster about the octopus

The mission asks the student to **do** what each world taught, not to answer about it:

| Step | World | What the student does | Skill |
|---|---|---|---|
| اطلب بوضوح | عالم الأوامر | **Writes the prompt**. T12's rubric and simulated assistant reply until the prompt is clear (request, topic, audience, length). | `t13-prompt-improvement` |
| تحقّق من الرد | عالم المحقق الذكي | The reply to **their** prompt is what they investigate: a verdict, then the deciding card, for each sentence, with a related decoy card (dolphins) | `t13-claim-status`, `t13-relevant-evidence` |
| اختر الصورة واللون | عالم الرؤية | A print resolution and an RGB mix for a purple title | `VI-03`, `VI-02` |
| افهم الكلمة | عالم سر الكلام | «عينان» in context | `t13-word-context` |
| انشر بمسؤولية | عالم الاكتشاف | Remove wrong and unsupported sentences, credit the assistant | `t13-responsible-use` |

The poster is then built from their work: their purple title, only the sentence they confirmed, and the removed sentences listed with the reason. Mastery is 9 of 11 items.

- **Resume:** saved after every answer, and the mission restarts at the first unsolved step. The prompt draft stays on the device.
- **Camera-off:** the mission has no camera input. Completing the items is enough, and a test checks this.
- **Privacy:** unsafe prompts are blocked and never stored. Results carry criteria and score history, not the prompt text.
- `prompt-check.js` is a **copy** of T12's rubric (PR #23) plus the unit «معلومات». Once both are merged, move it to a shared module.

## Files

| File | What it is |
|---|---|
| `progress.js` | Records (validate, dedupe, latest wins), summaries, mastery source, T13 words, pre/post checks, achievements, accessories. No DOM. |
| `mission.js` | Mission grading (writing, verdict, evidence, choice), simulated reply, resume, poster and result. No DOM. |
| `catalog.v1.js` | Worlds, lesson activity IDs, T13 skill IDs, and achievement rules with their avatar accessories. |
| `checks.v1.js` | Parallel pre and post checks, 3 questions per world. |
| `prompt-check.js` | Copy of T12's prompt rubric and simulated reply, used by the mission's writing step. |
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
