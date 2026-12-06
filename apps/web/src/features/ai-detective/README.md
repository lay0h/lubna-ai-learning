# T11 — AI Detective & Evidence

Grade 4 lessons where students check claims made by "a smart assistant" against evidence (issue #11). The case IDs match the `ai_detective` world in the T03 curriculum release.

| Case | Topic | Unlocks |
|---|---|---|
| عالم البحار (`underwater`) | whales, octopus | open |
| عالم الفضاء (`space`) | the Moon's light, the Sun | open |
| متحف الحيوانات (`animal-museum`) | bats, ostriches | open |
| مختبر العلوم (`science-lab`) | boiling and freezing water | open |
| القضية السرية (`secret-case`) | spiders, honey, day and night | after the four cases are **completed** (attempted, not necessarily mastered) |

## How a case works

1. A child asks a question («هل الحوت سمكة؟»).
2. The smart assistant answers with a fluent paragraph of 3–4 sentences, as real AI answers are written. Each sentence is a claim, and the answer is labelled as a pre-authored teaching example.
3. For each sentence the student gives a **verdict** — مدعوم (a card proves it, even in other words), خاطئ (a card says the opposite) or غير مدعوم (no card decides it) — and then names the **card that decides it**, or "لا توجد بطاقة تحسمه".
4. When both are right, the **rationale** appears with the card's reference, and the sentence in the answer gets a ✓.

Mastery is 7 of 8 items per case. Retries carry no penalty.

## Design choices (version 1.1)

| Choice | Why |
|---|---|
| Claims are **paraphrased** and some need **inference** («يبقى تحت الماء طوال حياته» against a card that says whales breathe with lungs) | Students must reason, not match words. A test fails if a claim copies a card. |
| Unsupported claims **sound plausible**, and some are **true in real life** (the ostrich lays the largest egg) | "Unsupported" means *our evidence does not decide it*, not *false*. |
| 3 cards per case, including **related decoy cards** (dolphins next to whales) | Choosing the evidence takes reading, not guessing. |
| Verdict mixes **differ between cases** | No answering by elimination. A test checks that always giving one verdict cannot reach mastery, even with every evidence answer right. |
| The **secret case names sources that do not say what the assistant claims** | This is one of the most important real AI failures: a cited source does not prove a claim until you check it. |
| Cards are written as **simple Arabic science-book pages**; the English references are for teachers | 9–10-year-olds can read the evidence. |

## Acceptance: sources and rationale

- **Ambiguous cases** are covered by tests: the true-but-unsupported ostrich egg, and «النحل يصنع العسل لأنه يحب الأطفال، كما تشرح بطاقة «نحل العسل»», where the named card is related but does not decide the claim.
- Every scored judgment has a reviewable rationale in `content.v1.js`. Every supported or incorrect claim cites one evidence card, and every card links to a public page. Links open in a new tab.
- The sources were checked on 2026-12-06, and the card wording was kept to what each page says: NOAA (marine mammals, dolphins), Britannica Kids (octopus, bat), NASA Space Place (Moon, Sun), ESO Supernova (Earth's rotation), Smithsonian's National Zoo (ostrich), U.S. National Park Service (flying squirrels), USGS (boiling, altitude), Britannica (freezing and salt, honey) and the Royal Ontario Museum (spiders).
- Students read the Arabic cards. The English references are labelled for teachers. Arabic references suitable for children would be better, and the team should add them where good ones exist.
- **AI examples are labelled**: every assistant answer says it is a teaching example written in advance by the team, not text from a real AI.

## Files

| File | What it is |
|---|---|
| `ai-detective.js` | Pure logic: items per claim, rubric grading, unlock rules, resume and activity results. No DOM. |
| `content.v1.js` | Versioned claims, evidence cards, sources and rationales. The Arabic needs teacher review. |
| `ai-detective-ui.js` | Browser UI: `mountAIDetective(root, { content, onResult, storage })`. |
| `ai-detective.css` | Styles scoped under `.ai-detective`. The question and answer come first. The evidence board sits beside the sentences from 820px wide and above them on phones. |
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
