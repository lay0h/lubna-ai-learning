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
