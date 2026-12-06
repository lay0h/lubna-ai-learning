# T11 — AI Detective & Evidence

Grade 4 lessons where students check claims made by "a smart assistant" against evidence (issue #11). The case IDs match the `ai_detective` world in the T03 curriculum release.

| Case | Topic | Unlocks |
|---|---|---|
| عالم البحار (`underwater`) | whales, octopus | open |
| عالم الفضاء (`space`) | the Moon's light, the Sun | open |
| متحف الحيوانات (`animal-museum`) | bats, ostriches | open |
| مختبر العلوم (`science-lab`) | boiling and freezing water | open |
| القضية السرية (`secret-case`) | spiders, honey, day and night | after the four cases are **completed** (attempted, not necessarily mastered) |

For each claim the student makes two scored decisions:

1. **Verdict**: مدعوم (supported: a card says the same), خاطئ (incorrect: a card says the opposite) or غير مدعوم (unsupported: no card decides it).
2. **Evidence**: which card decides it, or "لا توجد بطاقة تحسم هذا الادعاء" (no card decides it).

When both are right, the **rationale** appears with a link to the source. Every case has exactly one claim of each verdict, so choosing the same verdict every time cannot pass. Mastery is 5 of 6 items per case. Retries carry no penalty.

**Ambiguous case:** the secret case includes «النحل يصنع العسل من رحيق الأزهار لأنه يحب الأطفال». The first half matches the honey card, but the reason has no evidence, so the claim is *unsupported* and the related honey card is **not** the deciding evidence. The tests cover this.

## Acceptance: sources and rationale

- Every scored judgment has a reviewable rationale in `content.v1.js`. Every supported or incorrect claim cites one evidence card, and every card links to a public page. Links open in a new tab.
- The sources were checked on 2026-12-06, and the card wording was kept to what each page says: NOAA Ocean Service, Britannica Kids (octopus, bat), NASA Space Place (Moon, Sun), Smithsonian's National Zoo (ostrich), USGS (boiling), Britannica (freezing, honey), Royal Ontario Museum (spiders) and ESO Supernova (Earth's rotation).
- The sources are in English and marked "(بالإنجليزية)". Arabic sources suitable for children would be better. The team should replace them where good ones exist.
- **AI examples are labelled**: every claim card says it is a teaching example written in advance by the team, not text from a real AI.

## Files

| File | What it is |
|---|---|
| `ai-detective.js` | Pure logic: items per claim, rubric grading, unlock rules, resume and activity results. No DOM. |
| `content.v1.js` | Versioned claims, evidence cards, sources and rationales. The Arabic needs teacher review. |
| `ai-detective-ui.js` | Browser UI: `mountAIDetective(root, { content, onResult, storage })`. |
| `ai-detective.css` | Styles scoped under `.ai-detective`. The evidence board sits beside the claims from 820px wide and stacks above them on phones. |
| `index.html` | Standalone demo page. |
| `ai-detective.test.js` | Unit tests (Node's built-in runner, no dependencies). |

## Run it

```bash
cd apps/web/src/features/ai-detective
python3 -m http.server 8000   # then open http://localhost:8000
node --test                   # unit tests (Node 18+)
```

## Integration points

- **T03**: case IDs and the `requires` rule match the curriculum release. Under T03's rule that correct answers stay on the server, `gradeItem()`, `expectedAnswer()` and the `verdict`, `evidenceId` and `rationale` fields move to FastAPI. The browser receives the claim text, cards and sources, and the rationale only after a correct answer.
- **T13 / T15**: one result per case through `onResult` and the `lubna:activity-result` event, in the same proposed shape as T02, T06 and T09. Each item adds `itemType`, `claimId` and, for evidence items, the cited `evidenceSource`.
- **T04**: Lubna's bubble is a placeholder. **T14**: no camera.

## Accessibility

RTL Arabic with `lang="ar"`. Every choice is a real button (Tab and Enter), and each group is labelled by the claim and the step. Feedback uses `aria-live` and starts with ✓ or ↻. The locked case is a disabled button with a text explanation. Touch targets are 44px. Checked at 380px and 1000px widths.
