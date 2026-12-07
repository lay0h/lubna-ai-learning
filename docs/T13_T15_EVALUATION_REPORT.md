# LUBNA T13 and T15 evaluation

Evaluation date: December 7, 2026. Prototype evaluation for [T13](https://github.com/lay0h/lubna-ai-learning/issues/13) and [T15](https://github.com/lay0h/lubna-ai-learning/issues/15). The notebooks make no paid requests.

## T13 adaptive learning behavior

The [extended notebook](../notebooks/T13_Adaptive_Learning_Demo.ipynb) replays deterministic synthetic records through the production `LearningEvidence`, `estimate` and `recommend` functions. Each learner starts at a prior of 0.20 independently for each of three skills. Parameters remain provisional (transition 0.15, guess 0.20, slip 0.10). There are six event deliveries per learner-skill pair. The experiment allows recommended levels 1–3 to exercise both transitions. The application default classroom ceiling is 2. No simulated step grants a curriculum unlock.

| Synthetic learner | Class balance | Recognize AI | Check claims |
| --- | ---: | ---: | ---: |
| Struggling | 0.172 | 0.172 | 0.172 |
| Consistently successful | 0.9998 | 0.9998 | 0.9998 |
| Mixed-skill | 0.9998 | 0.172 | 0.680 |

These are probabilities carried into the next opportunity after the BKT learning transition. The successful profile stayed at level 1 after one success, moved to 2 after its second level-1 success, then to 3 after two level-2 successes. The struggling profile received an alternative explanation, moved to guided practice after an assisted retry, and received an independent check after guided success. In the mixed profile, the final recommendations differed by skill. Class balance had a level-3 independent check, Recognize AI called for an alternative explanation at level 1, and Check claims called for a fresh level-1 independent check.

Of 54 deliveries, 36 became eligible BKT observations, including 26 correct and 10 incorrect independent responses. Six guided responses, four assisted retries, four completions and four duplicate deliveries added no BKT evidence. The notebook asserts their exclusion and unchanged probabilities at those steps. [Machine-readable event trace](evaluation/t13-synthetic-results.json).

| Figure | What it shows |
| --- | --- |
| [T13.1 Mastery trajectories](evaluation/figures/t13-trajectories.svg) | Stepwise estimates for each learner and skill |
| [T13.2 Skill-by-learner heatmap](evaluation/figures/t13-mastery-heatmap.svg) | Differences in final estimates |
| [T13.3 Recommendations and difficulty](evaluation/figures/t13-recommendations-and-difficulty.svg) | Class-balance recommendations and next levels |
| [T13.4 Evidence eligibility](evaluation/figures/t13-evidence-eligibility.svg) | Events included in and excluded from BKT |

## T15 generation quality before the item-quality revision

The [quality notebook](../notebooks/T15_Generation_Quality_Evaluation.ipynb) reads the two committed ten-request mock JSON reports and the December 7 [user-reported hosted aggregate](evaluation/hosted-user-reported.json). The committed [sanitized hosted import](evaluation/hosted-import/hosted.json) contains those runs’ aggregate metrics and omits the five hosted V2 question texts. Both the hosted and archived mock results predate the item-quality revision. The hosted numbers below were supplied by the project owner from their local `gpt-4.1-mini` run. They have not been reconstructed at the request level.

| Metric | Hosted V1 | Hosted V2 |
| --- | ---: | ---: |
| Provider responses per call | 4/5 | 5/5 |
| **Accepted proposals per request** | **4/5** | **5/5** |
| Validation acceptance per successful response | 4/4 | 5/5 |
| Genuine novel fact sets per request | 0/5 | 5/5 |
| Fallback per request | 1/5 | 0/5 |
| Skill matches per served question | 5/5 | 5/5 |
| Difficulty matches per served question | 5/5 | 5/5 |
| Verified keys per served question | 5/5 | 5/5 |
| Median provider latency | 1.676 s | 1.686 s |
| Total reported tokens | 1,210 | 1,663 |

The user reports one V1 provider timeout followed by a verified bank fallback. The fallback counts toward served-item technical checks while the timeout stays in the per-request denominator. The committed mock runs accepted 10/10 proposals for each version. V1 generated 0/10 novel fact sets and V2 generated 10/10. Both verified 10/10 served keys.

- [T15.1 V1/V2 quality comparison](evaluation/figures/t15-v1-v2-quality.svg) displays both denominators and shows mock results separately from the hosted summary.
- [T15.2 Hosted latency and token usage](evaluation/figures/t15-hosted-latency-and-usage.svg) shows reported measurements. Per-request token coverage and price were unavailable.

### Limitations and review

The T13 traces exercise implementation behavior using deliberately chosen synthetic histories. They cannot establish calibrated mastery or gains in children. The level ceiling of 3 was an experimental setting. These notebooks do not test the native Flutter journey. T15's hosted comparison covers five requests per version, so differences in reliability or latency are descriptive. Difficulty and skill alignment are contract checks. Human review should separately judge Arabic naturalness, clarity, engagement, factual accuracy, reasoning demand and whether each item actually measures the target skill. The project owner’s preliminary review flagged obvious distractors and limited additional reasoning in some higher-band tasks.

### Offline evaluation after the item-quality revision

The revised templates were exercised using one deterministic mock fixture per
skill × level (15 items). All 15 matched the expected fixture and revision,
skill and difficulty contract, primary answer key, normalized choice uniqueness,
and deterministic grades for alternative responses. All five skill families
had different primary tasks at each level while preserving the same evidence
identity for the same facts. The matched before/after examples and reviewer rubric
are in the [T15 review guide](T15_GENERATION_EVALUATION.md#educational-item-review-for-the-revised-v2-templates).

The notebook displays the new packet separately from the historical V1/V2 charts.
The post-change sample measures contract, wording structure and scoring behavior.
Human review of plausibility, natural Arabic, accessibility and actual
difficulty is pending. The five original hosted question texts were unavailable,
and there were no new hosted calls or student-learning measurements.

## Reproduce in Windows PowerShell

Run from the repository root on `feature/t15-micro-challenges`. First [generate the offline item review packet](T15_GENERATION_EVALUATION.md#educational-item-review-for-the-revised-v2-templates). The in-repo chart filenames are regenerated by notebook execution. The executed notebook copies stay in the ignored local report directory.

```powershell
uv venv --python 3.13 .venv-eval
uv pip install --python .\.venv-eval\Scripts\python.exe nbformat==5.11.1 nbclient==0.11.0 ipykernel==7.4.0 matplotlib==3.11.2
@'
from pathlib import Path
import nbformat
from nbclient import NotebookClient

out = Path("t15-generation-reports/executed")
out.mkdir(parents=True, exist_ok=True)
for name in ("T13_Adaptive_Learning_Demo.ipynb", "T15_Generation_Quality_Evaluation.ipynb"):
    notebook = nbformat.read(Path("notebooks") / name, as_version=4)
    nbformat.validate(notebook)
    NotebookClient(notebook, timeout=120, kernel_name="python3").execute()
    nbformat.write(notebook, out / name)
    print(f"Executed {name}")
'@ | & .\.venv-eval\Scripts\python.exe -
```

### Import existing hosted reports without calling the API

Use a JSON or CSV file for each version. The importer reads the raw files locally, validates the expected hosted metric fields and writes only aggregate numbers under a fixed schema. The outputs omit item text, provider replies, free-form metadata, identities, credentials and raw rows. The chart notebook automatically picks up the resulting local JSON. The output path can also be set explicitly with `LUBNA_T15_HOSTED_AGGREGATE`.

```powershell
$raw = ".\t15-generation-reports\hosted"
$safe = ".\t15-generation-reports\shareable-hosted"
uv run --no-project --python 3.13 python .\notebooks\t15_import_hosted_reports.py --v1 "$raw\v1.json" --v2 "$raw\v2.csv" --output-dir $safe
Get-Content "$safe\hosted.json"
```

To add the aggregate files to the branch after reviewing them, copy and stage only these two filenames. This optional step does not stage or push anything automatically.

```powershell
$dest = ".\docs\evaluation\hosted-import"
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item "$safe\hosted.json","$safe\hosted.csv" $dest
git add -- docs/evaluation/hosted-import/hosted.json docs/evaluation/hosted-import/hosted.csv
git diff --cached -- docs/evaluation/hosted-import
```

Keep the original reports in the ignored local directory. The notebook charts label imported aggregates separately from the earlier user-reported summary. Never stage the raw report files.
