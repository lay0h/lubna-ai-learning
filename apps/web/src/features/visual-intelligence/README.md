# T06 — Visual Intelligence Foundations (Lesson 01: How AI Sees)

Grade 4 lesson on how computers represent images (issue #6). Built from §5 of
[docs/VISUAL_INTELLIGENCE_GRADE4_GUIDE.md](../../../../../docs/VISUAL_INTELLIGENCE_GRADE4_GUIDE.md).

| # | Screen | What the student does | Acceptance check |
|---|---|---|---|
| 1 | Through AI Eyes | Sees the picture beside the real RGB numbers of a 3×3 patch. Answers an ungraded warm-up. | Numbers are read from the image itself (`getImageData`). |
| 2 | Pixel Discovery | Zooms 1×/2×/4×/8×, picks a pixel by touch, mouse or arrow keys. A grid appears when zoomed. | Colour, position and values come from the original pixel, at any zoom and screen density. |
| 3 | Colour Lab | Mixes light with three sliders to match yellow, cyan and white (±5 per channel). | Instant update. Explains light mixing, not paint. Success is shown with ✓ and text, not colour alone. |
| 4 | Resolution Challenge | Sees the picture at 4, 8, 16, 32 and 64 pixels wide and guesses what it is. | Correct size and pixel count. Every level is made from the original. Nearest-neighbour display. |
| 5 | Skill Unlocked | Three questions (pixels, RGB, pixel count and detail). Retries carry no penalty. | 3/3 shows the Pixel Vision badge once. |

## Files

| File | What it is |
|---|---|
| `pixel-lab.js` | Pure logic: RGB, pixel reading, box downsampling, zoom and pointer maths, grading, activity result. No DOM. |
| `lesson.v1.js` | Versioned content: objectives, dialogue, targets, questions, hints and rubric. Arabic text is a first draft for teacher review. |
| `sample-image.js` | **Temporary** 128×128 rocket drawn with Canvas shapes. Replace with an approved image from T05. |
| `pixel-lab-ui.js` | Stepper that mounts the five screens: `mountPixelLab(root, { lesson, onResult, image })`. |
| `screens/*.js` | One file per screen, plus shared helpers in `common.js`. |
| `pixel-lab.css` | Styles scoped under `.pixel-lab`. |
| `index.html` | Standalone demo page. |
| `pixel-lab.test.js` | Unit tests (Node's built-in runner, no dependencies). |

## Run it

```bash
cd apps/web/src/features/visual-intelligence
python3 -m http.server 8000   # then open http://localhost:8000
node --test                   # unit tests (Node 18+)
```

ES modules do not load from `file://`, so open the page through a local server.

## Swapping the image

Pass any opaque canvas as `image`. Pixel Discovery expects a square image whose size is divisible by 8, and the Through AI Eyes patch position is set in `lesson.throughEyes.block`.

```js
mountPixelLab(root, { lesson, image: myCanvas });
```

## Integration points

- **T03 lesson shell**: listen for the `lubna:activity-result` window event, or pass `onResult`.
- **T13 / T15**: the result follows the proposed shape in `docs/API_CONTRACTS.md`. Practice (colour lab, resolution guess) and the assessment are reported separately, and only the assessment decides mastery. `outcome.skillCandidate` is `pixel_vision` at 3/3. The platform grants the reward; this activity never does. The shape is a proposal until T18 confirms it.
- **T04 companion**: Lubna's speech bubble is a placeholder.
- **T05 datasets**: interest-based images will replace `sample-image.js`.
- **T14 engagement**: no camera. The lesson works fully without it.

## Why framework-free

The web stack has not been chosen yet. The guide lists plain HTML/CSS/ES modules as the base and React + Vite as optional. Logic and content are plain modules that can move into React unchanged.

## Accessibility

RTL Arabic with `lang="ar"`; keyboard access everywhere (arrows move the pixel picker, `+` and `−` zoom); 44px touch targets; labelled sliders with number inputs; `aria-live` feedback with ✓/↻ symbols; reduced-motion respected; checked at 380px and 1000px widths.

## Open questions for the team

- Western (0–9) or Arabic-Indic (٠–٩) digits for students.
- Teacher review of the Arabic wording.
- Final images per interest (T05) and Lubna's companion component (T04).
