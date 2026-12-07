# T15 generation comparison and review

The owner confirmed that V1 made a successful hosted request with `gpt-4.1-mini` locally. The V2 change was tested with a deterministic mock and an HTTP fixture. No paid API requests were made during development or evaluation of this change.

## What V2 generates

The model proposes parameter values and combines short approved Arabic phrases for the mascot. Server templates translate those values into the scenario, correct answer, distractors, clues and rationale. Free-form model wording, explanations and answer keys are outside the independent grading path.

| Lab | V2 skill | What the server verifies |
| --- | --- | --- |
| Discover AI | `DA-01` | Combine a learned mechanism with a fixed rule in a setting. The server tags each mechanism and keys the learned one. |
| Visual Intelligence | `t13-class-balance` | Compose a two-class photo dataset with validated counts. The answer is the larger count minus the smaller one. |
| Language Intelligence | `t13-word-context` | Pair an ambiguous Arabic word with a compatible contextual cue. The server maps that pair to one verified sense. |
| AI Detective | `t13-claim-status` | Combine a quantity claim with a relevant or unrelated record. The server checks record relevance first, then compares the quantities. |
| Prompt Lab | `t13-prompt-improvement` | Combine a topic, reader and output constraint. The server builds one instruction that satisfies all three, plus distractors that each omit or change a requirement. |

All five support the existing guided, independent and follow-up modes and difficulty levels 1–3. The nine other T15 skills retain the authored bank. Language has a small, approved lexicon. CV data is illustrative, and no learner or Arabic pedagogy validation has been performed.

Canonical facts are scoped to a skill. The same facts with a new setting, theme, wording, difficulty, answer order or prompt version cannot create new independent evidence. CV uses new count ranges outside V1's authored and computed examples. T13 supplies the action and difficulty under classroom bounds. The same PostgreSQL ledger and T13 evidence adapter remain in place. Independent evidence still requires an eligible first unaided attempt, and teacher approval stays outside generation.

## Run the mock comparison in Windows PowerShell

From your local repository, switch to the feature branch and update it with a fast-forward. Run these commands from the repository root:

```powershell
git switch feature/t15-micro-challenges
git pull --ff-only
Set-Location backend
uv sync --locked --python 3.13
$mock = "..\t15-generation-reports\mock"
uv run --locked python ..\notebooks\t15_evaluate_generation.py --version v1 --sample-size 10 --output-dir $mock
uv run --locked python ..\notebooks\t15_evaluate_generation.py --version v2 --sample-size 10 --output-dir $mock
uv run --locked python ..\notebooks\t15_evaluate_generation.py --compare --output-dir $mock
```

The default provider is the mock even when a hosted key exists locally. The committed [mock results](t15-generation-mock/) contain public Arabic question samples. Each comparison produces `v1.json`, `v1.csv`, `v2.json`, `v2.csv`, `comparison.json` and `comparison.csv` under the chosen directory. Reports exclude scoring specs, raw provider replies, credentials and learner data.

## Run the paid hosted comparison when you choose

Keep the existing key in the repository root's gitignored `.env`. From `backend`, run the following only when you intend to make up to **20 paid requests in total**, split into two independently capped batches:

```powershell
$env:LUBNA_T15_PROVIDER = "hosted"
$real = "..\t15-generation-reports\hosted"
uv run --locked python ..\notebooks\t15_evaluate_generation.py --version v1 --hosted --sample-size 10 --request-cap 10 --output-dir $real
uv run --locked python ..\notebooks\t15_evaluate_generation.py --version v2 --hosted --sample-size 10 --request-cap 10 --output-dir $real
uv run --locked python ..\notebooks\t15_evaluate_generation.py --compare --output-dir $real
```

The runner rejects a hosted cap above 10 or a sample size above the explicit cap. It makes at most one request per sample with no automatic retry. Comparison reads existing reports without contacting the API. Add `--input-usd-per-million` and `--output-usd-per-million` with the same applicable rates to both hosted commands if you want a uniform-rate cost estimate. The runner records actual usage counts only when returned by the provider, identifies how many calls the estimates cover, and leaves unreported values blank. It does not infer pricing, cached-token discounts or actual charges.

## Read the results separately

- **Provider response success** measures a handled HTTP response in hosted mode. A response can still contain malformed or rejected content.
- **Validation acceptance** is accepted proposals per response. **Accepted proposals per request** measures accepted proposals per requested sample. Bank fallback is separate from either metric.
- **Genuine novelty** requires a verified V2 composition whose canonical facts are new within the sampled skill. A fresh V1 bank item counts as unique when served but has no generative novelty.
- **Technical alignment** checks skill/objective identity, role, difficulty and objective parts. **Deterministic answer verification** exercises the scoring key and changed answers. Neither establishes educational validity.
- **Human educational validity** remains blank until reviewers score the public samples. Review V1 and V2 in mixed order where practical.

| Criterion | What a reviewer checks |
| --- | --- |
| Engagement | The mission gives the child a reason to explore. The mascot feels helpful and the task avoids pressure. |
| Natural Arabic | A 9–12-year-old can follow the vocabulary and phrasing. |
| Clarity | The child can tell what to do, which facts matter, and how to give an answer. |
| Accuracy | The facts support one defensible key and the feedback explains it. |
| Difficulty | The thinking demand matches the requested band. Long wording alone earns no credit. |
| Skill measurement | The child must use the target skill. Wording, answer position or a superficial clue gives no shortcut. |

Use 0 for revise, 1 for acceptable with edits, and 2 for ready. Record an example or concern with each low score. Verify the intended answer against the public facts independently, and review disagreement with a lab owner before accepting the item. Review hosted Arabic samples and adaptive follow-ups before closing T15 or T13. This review supports item quality and is separate from any claim about learner growth.

## Educational item review for the revised V2 templates

The December 7 hosted metrics and committed V1/V2 mock comparison predate
`t15-item-quality-v1`. The hosted import is aggregate-only and omits the five
question texts. The examples below use the archived mock report and revised
mock fixtures. They illustrate template changes without estimating improvement
in hosted generation or learner performance.

| Lab and target skill | Level 1 | Level 2 | Level 3 |
| --- | --- | --- | --- |
| Discover AI · `DA-01` | Recognize learning from examples | Predict which result might change after retraining | Choose a controlled before/after test |
| Visual Intelligence · `t13-class-balance` | Find the count difference | Balance classes while keeping the existing images | Allocate a limited batch of genuinely distinct images; reject duplicates even when file counts match |
| Language Intelligence · `t13-word-context` | Infer one meaning from context | Reinterpret the same word after a change of context | Choose a clarification that preserves both sentences’ meanings |
| AI Detective · `t13-claim-status` | Classify what a record says about a claim | Re-evaluate the claim when the record’s subject changes | Choose a direct test that matches both the sample and the date |
| Prompt Lab · `t13-prompt-improvement` | Spot one missing requirement | Pick a request that meets all stated requirements | Repair a flawed output by changing only the unmet requirement |

| Archived mock observation | Revised example | Intended misconception behind a wrong choice |
| --- | --- | --- |
| Discover AI L1 included the place itself as an answer. | «أي جهاز تعلّم من أمثلة؟» Options include «أ وب؛ فكلاهما يعمل تلقائيًا.» | Automation implies learning. |
| CV L2 still asked for the count gap. The added choice about screen color could be ruled out immediately. | With 24 squirrel and 18 rabbit images, choose an edit that balances the classes and keeps all current images. A proposed edit is حذف 6 من فئة «سناجب». | Equal counts alone are enough even if another stated requirement is broken. At L3, duplicated files test the distinction between file totals and distinct examples. |
| Language L3 asked for the meaning of «مفتاح» in one sentence, with a sports score as a distractor. | Choose the two context-specific replacements for «مفتاح» in a door sentence and a piano sentence. Distractors reuse one meaning twice or swap the two. | A word keeps the same meaning across contexts. |
| Detective L1 already offered three relevant evidence judgments. | At L2, a record shows 33 g for another sample. Ask how the verdict changes for the claim of 21 g if 33 g instead measures the claimed sample today. | A mismatched number automatically contradicts the claim, or an earlier “not enough” verdict survives a change in evidence relevance. |
| Prompt L2 already included a wrong format and missing readership, but one answer explicitly said it omitted readers and an added clue mentioned screen color. | At L3, the audience and topic are correct but the format is wrong. The correct edit preserves the working constraints. A distractor changes the audience while fixing the format. | Fixing one visible failure justifies discarding a requirement that was already met. |

The runtime stores the item revision in V2 provenance while retaining the
existing public template and rubric identifiers. Historically persisted
assignments retain their original wording and scoring. The canonical fact
identity, answer normalization, scoring and T13 eligibility rules are shared
with the existing assessment path.

Generate the review packet from a synced backend environment in PowerShell:

```powershell
Set-Location backend
uv sync --locked --python 3.13
uv run --locked python ..\notebooks\t15_evaluate_item_quality.py --output ..\t15-generation-reports\item-quality.json
Set-Location ..
```

The JSON contains five matched archived mock examples, 15 revised public items
(one per skill and level), and an automated-check summary. The quality notebook
reads this path by default. Each example fixes the same simulated facts across
the three levels to isolate the task change. The checks compare the keyed
primary answer with an independently written expected answer for that fixture,
test the grading of alternatives and partial credit, check normalized option
uniqueness, and verify the skill and level contract. Per-skill checks ensure
the primary tasks differ and share the same evidence identity for the same
facts. These checks cannot establish that a distractor is plausible or that
a child will find the language clear.

### Human review rubric

Ask two Arabic-speaking reviewers to solve each item from the public text
before seeing the intended key or level. Review archived and revised examples
in mixed order. Record item ID, revision, each reviewer’s selected answer and
inferred level, scores, one evidence quote or issue, and the agreed disposition.
Use **0** for revise, **1** for acceptable with edits, **2** for ready, and
**Not reviewed** for unscored criteria.

| Criterion | A score of 2 requires |
| --- | --- |
| Target-skill alignment | Answering requires the named skill. A keyword, answer-length pattern or unrelated knowledge cannot substitute for it. |
| Answer ambiguity and accuracy | One answer works given the stated facts and constraints. Reviewers can independently explain why every alternative fails. |
| Distractor plausibility | Each wrong choice can be tied to a specific plausible misconception or incomplete inference. No irrelevant throwaway option or “always/never” giveaway. |
| Cognitive demand and difficulty | L1 applies one relationship. L2 transfers it or applies it with an additional constraint. L3 chooses a test, plan or repair and reasons about competing constraints. Extra clicks or reading alone do not raise the band. |
| Age-appropriate Arabic | Vocabulary and sentence structure suit ages 9–12. Necessary technical words have enough context. |
| Clarity and accessibility | The task and response format are clear, needed facts are visible in text, and color, images, or speed are unnecessary to answer. |

Reconcile differences with the lab owner. Hold an item for revision when the
key is disputed, the target skill can be bypassed, or essential wording is
unclear. Review the five original hosted question texts from the owner’s local
public-question fields when available. The review packet includes no human
scores or classroom outcomes.
