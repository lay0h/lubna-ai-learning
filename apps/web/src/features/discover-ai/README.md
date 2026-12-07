# T02 — Discover AI Experience

Three short introductory activities for Grade 4 (issue #2). Students spot familiar AI uses, compare people and AI, identify one limitation, and choose responsible actions.

| Activity | Objective | Items | Mastery |
|---|---|---|---|
| الذكاء الاصطناعي حولي (AI Around Me) | DA-01: recognise familiar AI uses | 8 everyday things, sorted AI / not AI (4 and 4, so one answer for everything cannot pass) | 6 / 8 |
| الإنسان والذكاء الاصطناعي (Human vs AI) | DA-02: compare people and AI, identify one limitation | 5 "who can do this?" items + 1 limitation question | 5 / 6 |
| أستخدمه بمسؤولية (Responsible AI) | DA-03: choose a responsible, safe action | 4 situations: homework, personal data, a wrong "fact", a fake image of a classmate | 3 / 4 |

Every answer gets an explanation at once. Students can retry without penalty, and a correct answer stays correct. All examples are teaching examples written by the team, and the page says so.

## Files

| File | What it is |
|---|---|
| `discover-ai.js` | Pure logic: grading, attempts, progress parsing for resume, activity results. No DOM. |
| `content.v1.js` | Versioned content. Arabic text is a first draft for teacher review. |
| `discover-ai-ui.js` | Browser UI: `mountDiscoverAI(root, { content, onResult, storage })`. |
| `discover-ai.css` | Styles scoped under `.discover-ai`. |
| `index.html` | Standalone demo page. |
| `discover-ai.test.js` | Unit tests (Node's built-in runner, no dependencies). |

## Run it

```bash
cd apps/web/src/features/discover-ai
python3 -m http.server 8000   # then open http://localhost:8000
node --test                   # unit tests (Node 18+)
```

## Resume

Progress is saved after every answer and restored on the next visit. The home page then offers "أكمل من حيث توقّفت". By default it uses `localStorage`, wrapped so the page still works where storage is blocked. The T03 lesson engine can pass its own `storage` (`{ get(), set(string) }`) to save progress on the server instead. Saved data from another content version, or data that cannot be read, starts fresh rather than mixing old and new answers.

## Integration points

- **T03 / T15**: one result per activity through `onResult` and the `lubna:activity-result` window event. The shape follows the proposal in `docs/API_CONTRACTS.md` (the same shape as T06) and needs confirming with T18.
- **T13**: `objectiveIds`, per-item attempts and `completed` and `meetsMastery` as separate states.
- **T04**: Lubna's speech bubble is a placeholder.
- **T14**: no camera. Everything works without it.

## Accessibility

RTL Arabic with `lang="ar"`. Every answer is a real button, so Tab and Enter work. Feedback uses `aria-live` and starts with ✓ or ↻ so colour is never the only signal. Touch targets are 44px. Focus moves to the heading when the view changes. Checked at 380px and 1000px widths.
