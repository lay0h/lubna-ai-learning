# LABNA — DA-02 | Human vs AI

**Draft:** `1.1.0-draft.da02.1` · Objective `DA-02` · Ages 9–12 · Internal educator review only.

This package is original authored content for the Discovery world. It follows the DA-01.2 review's counts and established learning sequence; the local DA-01 schema and runtime code were not available for inspection. Field names here are a proposed interchange format, not an assertion of compatibility with the actual repo. No app files, migrations, published curriculum or Git branches were changed.

## What is included

| Layer | File(s) | Contents |
|---|---|---|
| Lesson | `content/lesson.json`, `content/teaching-scenes.json` | Six short scenes, Arabic dialogue, visual/accessibility directions and optional verified-interest scene |
| Practice | `content/practice-bank.json` | 96 authored scenarios: 48 who-can (16 Human, 16 AI, 16 Both) + 48 situation questions. 48 interest-tagged, 48 general. 58 introductory, 28 intermediate, 10 advanced. |
| Assessment | `content/formative-assessment.json`, `content/mastery-assessment.json` | 12 formative + 8 independent mastery items; questions/options only; server-served assigned items |
| Server-only | `server-review/*-keys.json`, `assessment-rubric.json` | Separate keys, explanations, hints and draft scoring rules |
| Adaptive | `server-review/misconceptions.json`, `adaptive-policy.json` | Six provisional misconceptions, routing and selection constraints |
| Tutor | `tutor/knowledge-base.json`, `corpus.draft.json`, `fallback-messages.json`, `sources.json` | 14 knowledge records, six fallback messages, seven references and explicitly non-runtime draft corpus |
| Editorial | `STYLE_GUIDE.ar.md`, `REVIEW.ar.md` | Child-facing Arabic style and complete human-readable review, including restricted answers for educators |
| Handoff | `CODEX_HANDOFF.md` | Instructions to map into existing DA-01 infrastructure without reinventing it |
| Validation | `tools/validate_and_select.py`, `VALIDATION.json` | Standalone reference selector and executed checks on 512 synthetic plans |

## Learning time

The 96 practice scenarios are a pool, **not a requirement to display 96**. One round shows eight items (four who-can, four situations, all six concepts; maximum four matching the child's interests). Initial formative check: two items proposed, with additional unused items for support when needed. Mastery: eight items, one draft form; alternate reviewed forms are required before mastery retries. Estimated base session about 15 minutes; not measured or a timed requirement. No complex labs, model training, image classification experiment or language prediction activity. Animations are simple demonstrations, not real inference or measured performance unless integrated and measured later.

## Boundaries

- `server-review/` and `REVIEW.ar.md` contain correct answers. Never ship them in Flutter/React assets, retrieve them into the tutor, or expose them through an unauthenticated endpoint. The `content/` directory is authoring source, not a public static directory. Serve only the assigned manifest via authenticated T03 routes.
- `tutor/corpus.draft.json` is a review projection only. Nothing is educator-approved. No runtime retrieval until content approval and scope/visibility checks. Do not index this entire package. During active mastery, disable substantive tutor explanations; support only neutral navigation. During formative/practice, provide concept support between questions, avoiding the active answer.
- IDs in this package are stable draft IDs. Interest aliases (`art`, `science`, `nature`, `space`, `robot`, `stories`, `sports`, `puzzles`) derive from DA-01 review labels/slugs, not verified live onboarding enums. Map them using the repo's real enums; do not change the profile schema.
- The selector tests normal unrestricted draft plans and soft difficulty preferences. Hard teacher bounds can make an eight-item plan infeasible; the reference raises an explicit error rather than relaxing them. Production scheduling/retry policy needs team approval.
- Source references were checked from public webpages, not formal curriculum certification. Examples and Arabic wording are original hypothetical scenarios. Human review, semantic independence (including DA-01 cross-lesson comparison), T02/T15 assessment approval, T04 safety, T18 authorization, real-device/UI/voice testing and actual local integration remain pending.

## Reproduce the standalone checks

```bash
python tools/validate_and_select.py
```

Requires Python 3.10+ standard library only. The reference selector uses synthetic tags and seeds, not student data; not intended to replace production server authorization or scoring.
