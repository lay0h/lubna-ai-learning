# T12 — Prompt Lab & Coach

Five short Grade 4 lessons where students learn to write clear Arabic prompts for an AI assistant and to improve them after feedback (issue #12). The lesson IDs match the `prompt_lab` world in the T03 curriculum release.

| # | Lesson | What the student does | Skill | Mastery |
|---|---|---|---|---|
| 1 | نفس المهمة، أوامر مختلفة (`different-prompts`) | Sees two prompts for the same goal, each with a labelled example answer. Picks the better one, then says why. | `prompt_specificity` | 5 / 6 |
| 2 | أضف السياق (`add-context`) | Says what a vague prompt is missing: لمن؟ / كم؟ / عن ماذا؟ / بأي شكل؟ | `prompt_specificity` | 3 / 4 |
| 3 | اصنع أمرك (`create-prompt`) | Builds a prompt from pieces (count, topic, audience, format) and sees it as a sentence. | `prompt_specificity` | 3 / 4 |
| 4 | مدرب الأوامر (`prompt-coach`) | Writes a prompt for **two different tasks** (a bedtime story, science-project ideas). After each send, they **see the reply a simulated assistant would give**, plus the coach's checklist and one tip. They revise until the reply fits the goal. Every revision is recorded (for example 1/4 ← 2/4 ← 4/4). | `prompt_specificity` | both tasks 4/4 |
| 5 | حسّن وقارن (`refine-compare`) | Sees a friend's weak prompt («اشرح المطر.») **and its long, hard reply**. Improves the prompt, sees the new reply and both checklists side by side, then ticks exactly what the revision added. Ends with a reminder from T11: check the reply even when the prompt is good. | `prompt_revision` | 2 / 2 |

The issue asks for two measurable skills. `prompt_specificity` means identifying or adding useful constraints. `prompt_revision` means justifying how a revision addresses the task, which lesson 5 scores: the student must name **exactly** the criteria their revision added, no more and no fewer.

## Why a simulated assistant (version 1.1)

Version 1.0's coach only showed ✓ marks. Children improve prompts because they **see what went wrong in the reply**, so lessons 4–5 now show a reply that changes with the prompt:

| What the prompt is missing | What the reply does |
|---|---|
| a request (no «اكتب» / «اشرح» …) | the assistant asks what to do |
| the topic | the reply is about something else (a car, party games, the Sun) |
| who it is for, or the wrong audience | hard, encyclopaedic words |
| the length, or an unreasonable length | the whole long text, ending with «… وتستمر صفحات وصفحات» |
| nothing | a short, simple reply with exactly the number of lines asked for |

**Nothing is generated.** Every line is pre-written in `content.v1.js` (`tasks.*.replies`), and `simulateReply()` only chooses which lines to show. Each reply is labelled as a pre-written teaching example. The coach still grades the child's prompt, never the reply.

## The rubric: fit to the goal

Four criteria, each **met**, **missing** or **mismatch** (present but wrong for this goal):

| Criterion | Met when the prompt… | Mismatch when… |
|---|---|---|
| الطلب (`action`) | contains a request verb or polite request word (اكتب، اشرح، اقترح، ألّف، أريد، ممكن…) | — |
| الموضوع (`topic`) | mentions the task's topic (سلحفاة / علوم، تجارب / المطر) | — |
| لمن (`audience`) | names someone who fits the goal (لأختي الصغيرة / لطلاب الصف الرابع / لأخي في الصف الأول) | it names the wrong audience (لطلاب الجامعة، للكبار، للعلماء) |
| الطول (`length`) | asks for a number of lines, sentences or ideas within the task's range (in 5 جمل، ثلاث نقاط، بجملتين، 3 أفكار) | the number is out of range (100 جملة) |

Keywords live in each task, because what "fits" depends on the goal: «لطلاب الصف الرابع» fits the science task but not the rain explanation for a first-grader. Tips are task-specific, and a mismatch gets its own tip («هل هذا مناسب لأختك الصغيرة؟»).

Matching ignores tashkeel, tatweel, hamza forms, ى/ي and ة/ه, using the same normaliser as T09, so the same prompt always gets the same result. Known limits: synonyms outside the lists are missed, and a prompt can tick every box while reading awkwardly. The reply still looks right in that case, as a real assistant would understand it. Teachers should review edge cases. Tests cover the false positives found so far: «صفي» is not a verb, a bare number or a year is not a length, and «حمار وحشي» is not an insult.

If an approved LLM integration is added later, its output must be labelled, must never be used for grading, and provider failures must leave the lesson usable (the simulated replies are a ready fallback).

## Safety and minimal storage

- Prompts are checked **before** grading. Empty or over-long text (more than 300 characters), personal information (phone-like numbers, emails, «رقم جوالي»، «عنواني»، «كلمة السر») and a short list of insults are blocked with a kind message.
- **Blocked text is never graded, recorded or saved.**
- The student's own draft is kept **on the device only**, so they can revise it later.
- **Activity results contain no prompt text**, only which criteria were met and the score history. Nothing is sent anywhere by this prototype.

## Files

| File | What it is |
|---|---|
| `prompt-rubric.js` | Arabic normalisation, safety check, rubric scoring (met / missing / mismatch), requested length, revision justification and the simulated reply. No DOM. |
| `prompt-lab.js` | Items per lesson, grading, resume and activity results. No DOM. |
| `content.v1.js` | Versioned lessons, the rubric, three writing tasks (keywords, tips and pre-written replies) and safety messages. The Arabic needs teacher review. |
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
