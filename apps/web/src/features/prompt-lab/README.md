# T12 — Prompt Lab & Coach

Five short Grade 4 lessons where students learn to write clear Arabic prompts for an AI assistant and to improve them after feedback (issue #12). The lesson IDs match the `prompt_lab` world in the T03 curriculum release.

| # | Lesson | What the student does | Skill | Mastery |
|---|---|---|---|---|
| 1 | نفس المهمة، أوامر مختلفة (`different-prompts`) | Sees two prompts for the same goal, each with a labelled example answer. Picks the better one, then says why. | `prompt_specificity` | 5 / 6 |
| 2 | أضف السياق (`add-context`) | Says what a vague prompt is missing: لمن؟ / كم؟ / عن ماذا؟ / بأي شكل؟ | `prompt_specificity` | 3 / 4 |
| 3 | اصنع أمرك (`create-prompt`) | Builds a prompt from pieces (count, topic, audience, format) and sees it as a sentence. | `prompt_specificity` | 3 / 4 |
| 4 | مدرب الأوامر (`prompt-coach`) | Writes a prompt for a task. The coach checks four criteria and gives one tip at a time. Every revision is recorded as a score history (for example 1/4 ← 3/4 ← 4/4). | `prompt_specificity` | all 4 criteria |
| 5 | حسّن وقارن (`refine-compare`) | Improves a friend's weak prompt, sees before and after side by side, then ticks exactly what the revision added. | `prompt_revision` | 2 / 2 |

The issue asks for two measurable skills. `prompt_specificity` means identifying or adding useful constraints. `prompt_revision` means justifying how a revision addresses the task, which lesson 5 scores: the student must name **exactly** the criteria their revision added, no more and no fewer.

## No AI model, by design

- The coach is a **rule-based rubric** (`prompt-rubric.js`). It scores what the child wrote, never a model's output. The page tells the student this.
- Lesson 1's example answers are **pre-authored by the team** and labelled as such.
- If an approved LLM integration is added later, its output must be labelled, must never be used for grading, and provider failures must leave the lesson usable. That case is listed in the issue's testing requirements.

## The rubric

Four criteria for the lesson 4–5 task (a turtle story for Grade 4 classmates):

| Criterion | Recognised when the prompt… | Examples |
|---|---|---|
| الطلب (`action`) | contains a request verb or a polite request word | اكتب، اشرح، اقترح، ألّف، أريد، ممكن |
| الموضوع (`topic`) | mentions the topic | سلحفاة، السلاحف |
| لمن (`audience`) | says who it is for | لزملائي، لطلاب الصف الرابع، للصف، لأخي، لأطفال عمرهم 9 سنوات |
| الطول (`length`) | gives a number followed by a unit, or a dual | في 5 جمل، ثلاث نقاط، ٦ أسطر، بجملتين |

Matching ignores tashkeel, tatweel, hamza forms, ى/ي and ة/ه, using the same normaliser as T09, so the same prompt always gets the same score. The rules are deliberately generous and simple. Known limits: synonyms outside the lists are missed, and the rubric checks that a constraint is present, not whether it is sensible. Teachers should review edge cases. Tests cover the false positives found so far: «صفي» is not a verb, a bare number is not a length, and «حمار وحشي» is not an insult.

## Safety and minimal storage

- Prompts are checked **before** grading. Empty or over-long text (more than 300 characters), personal information (phone-like numbers, emails, «رقم جوالي»، «عنواني»، «كلمة السر») and a short list of insults are blocked with a kind message.
- **Blocked text is never graded, recorded or saved.**
- The student's own draft is kept **on the device only**, so they can revise it later.
- **Activity results contain no prompt text**, only which criteria were met and the score history. Nothing is sent anywhere by this prototype.

## Files

| File | What it is |
|---|---|
| `prompt-rubric.js` | Arabic normalisation, safety check, rubric scoring and revision justification. No DOM. |
| `prompt-lab.js` | Items per lesson, grading, resume and activity results. No DOM. |
| `content.v1.js` | Versioned lessons, the rubric (criteria, keywords and tips) and safety messages. The Arabic needs teacher review. |
| `prompt-lab-ui.js` | Prototype browser UI: `mountPromptLab(root, { content, onResult, storage })`. One step on screen at a time. |
| `prompt-lab.css` | Styles scoped under `.prompt-lab`. |
| `index.html` | Standalone demo page. |
| `prompt-lab.test.js` | Unit tests (Node's built-in runner, no dependencies). |

## Run it

```bash
cd apps/web/src/features/prompt-lab
python3 -m http.server 8000   # then open http://localhost:8000
node --test                   # unit tests (Node 18+)
```

## Integration points

- **T03**: lesson IDs match the curriculum release. Under T03's rule that correct answers stay on the server, `prompt-rubric.js` and the answer fields move to FastAPI. The rubric is plain JavaScript with no dependencies, so it ports directly. The browser keeps the safety check as a first filter, and the server repeats it.
- **T11**: lesson 1 builds on T11's idea that an AI answer depends on what you give it.
- **T13 / T15**: one result per lesson through `onResult` and the `lubna:activity-result` event, in the same proposed shape as T02, T06 and T11, plus `skills` and, for written prompts, `revisions` and `scoreHistory`.
- **T14**: no camera. **T04**: Lubna's bubble is a placeholder.

## Accessibility

RTL Arabic with `lang="ar"`. Every choice is a real button or checkbox. The prompt boxes have visible labels. Feedback uses `aria-live` and starts with ✓ or ↻, and the rubric checklist uses ✓ / ○ plus «(ينقص)», so colour is never the only signal. Focus moves to the next step after each answer. Touch targets are 44px. Checked at 380px and 1000px widths.
