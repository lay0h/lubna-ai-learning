# T06 — Visual Intelligence Foundations

Interactive pixel grid and RGB lab for Grade 4 (issue #6). Students change pixel colours, see the matching visible change, then answer a short understanding check.

## Files

| File | What it is |
|---|---|
| `pixel-lab.js` | Pure logic: RGB clamping, grid, grading and the activity result. No DOM. |
| `lesson.v1.js` | Versioned lesson content: objectives, example picture, check items, hints and rubric. Arabic text is a first draft for review. |
| `pixel-lab-ui.js` | Browser UI. `mountPixelLab(root, { lesson, onResult })`. |
| `pixel-lab.css` | Styles scoped under `.pixel-lab`. |
| `index.html` | Standalone demo page. |
| `pixel-lab.test.js` | Unit tests (Node's built-in test runner, no dependencies). |

## Run it

```bash
cd apps/web/src/features/visual-intelligence
python3 -m http.server 8000   # then open http://localhost:8000
node --test                   # unit tests (Node 18+)
```

ES modules do not load from `file://`, so open the page through a local server.

## Why framework-free

The web stack has not been chosen yet (see `docs/SYSTEM_ARCHITECTURE.md`). The logic and content are plain modules, so they can move into React or another stack unchanged. Only `pixel-lab-ui.js` would need to be rewritten.

## Integration points

- **T03 lesson shell**: listen for the `lubna:activity-result` window event, or pass `onResult`. Content is in `lesson.v1.js` so it can later be loaded by the lesson engine.
- **T13 / T15**: the result follows the proposed shape in `docs/API_CONTRACTS.md`: `eventId`, `activityId`, `objectiveIds`, `rubricVersion`, `contentVersion`, `attempts`, `hintsUsed` and per-item outcome evidence. `completed` and `outcome.meetsMastery` are kept separate. This shape is a proposal until T18 confirms the shared contract.
- **T04 companion**: the speech bubble at the top is a placeholder for Lubna.
- **T14 engagement**: no camera use. The activity works fully without it.

## Accessibility

- RTL Arabic, `lang="ar"`.
- The grid uses roving focus: arrow keys move between pixels (the right arrow moves toward column 1 because the layout is RTL), and Home and End jump within a row. Every pixel has a spoken label with its row, column and RGB values.
- Each channel has a labelled slider plus a number input.
- Feedback uses `aria-live`. Animation is disabled under `prefers-reduced-motion`.

## Open questions for the team

- Western (0–9) or Arabic-Indic (٠–٩) digits for students.
- Teacher review of the Arabic wording and the mastery threshold (3 of 4).
