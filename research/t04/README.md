# T04 Phase 1 research

This is an isolated, adult-only feasibility study for [Issue #4](https://github.com/lay0h/lubna-ai-learning/issues/4). The branch starts at the pushed [T03 commit](https://github.com/lay0h/lubna-ai-learning/commit/24c868a6c72e01b736791de11e211dd31bef87f8). Production app code, dependencies, backend, database, and deployment settings are outside this phase.

## Run the notebooks

From the repository root on Windows:

```powershell
py -3.12 -m venv research/t04/.venv
research/t04/.venv/Scripts/python.exe -m pip install -r research/t04/requirements.txt
research/t04/.venv/Scripts/python.exe research/t04/evaluation/validate.py
```

In the IDE, select `research/t04/.venv/Scripts/python.exe` as the notebook kernel. The notebooks display archived measurements by default. To regenerate a model run, supply a local llama.cpp model server and set `LABNA_RUN_INFERENCE=1`, `LABNA_RESEARCH_MODEL`, and `LABNA_RESEARCH_MODEL_PID` in the research process. The default origin is `http://127.0.0.1:18044`. Generation is restricted to a literal loopback address, without redirects or environment proxies. No live student sessions, external inference, or hosted notebook services are required.

| Notebook | Evidence |
| --- | --- |
| [01 — LLM baseline](notebooks/01_llm_baseline_evaluation.ipynb) | Same held-out smoke IDs, Arabic prompt, seed, and token cap; actual replies, latency and sampled working set |
| [02 — Persona](notebooks/02_labna_persona_evaluation.ipynb) | Paired prompt comparison and strictly mocked read-only tool probes |
| [03 — RAG](notebooks/03_rag_evaluation.ipynb) | Arabic preprocessing, field versus lesson chunking, exact vector and sparse ranking, metadata filtering, and paired generation |

The [dataset card](datasets/README.md) documents the split and corpus projection. The [rubric](evaluation/RUBRIC.md) defines manual scores and critical safety flags. [Findings and next decisions](results/RESEARCH_REPORT.md) distinguish measurements, qualitative review, and unrun candidates.

## Reproduce individual runs

`evaluation/bench.py` takes `--model`, `--pid` and `--mode baseline|persona|rag|tools`. Use `--output` to avoid overwriting archived results. Model runtimes and checkpoints live in ignored `.runtime/` and `.models/` directories, with artifact provenance under `results/`.

The PowerShell runner starts and stops the local server, checks free memory, and archives each mode under a supplied suffix. From the repository root, with the pinned runtime and weights staged:

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File research/t04/evaluation/run_cpu.ps1 -ModelFile research/t04/.models/granite-4.0-h-3b-ar.Q4_K_M.gguf -ModelLabel Granite-4.0-h-3b-ar-Q4_K_M -ResultSuffix '-reproduction' -MinimumFreeMiB 2200 -Retriever e5
```

```powershell
research/t04/.venv/Scripts/python.exe research/t04/evaluation/retrieval.py --e5-dir research/t04/.models/e5 --bge-dir research/t04/.models/bge
```

For each embedding directory, place the pinned ONNX weight file at `model.onnx` and its tokenizer at `tokenizer.json`. Omit either directory to run only available models and the built-in lexical baseline. Exact in-memory vector search needs no database service.

## Existing LABNA resources

- [Architecture](../../docs/SYSTEM_ARCHITECTURE.md) and [API contracts](../../docs/API_CONTRACTS.md) describe Flutter/React, the existing FastAPI service, T01 roles and school/classroom/member boundaries. Keep tutor scope verification on that server.
- The [T03 release](../../curriculum/grade-4/release-1.0.0.json) publishes DA-01 for AI Around Me and VI-02 for Colour Lab practice. It lists five worlds, but the other lesson titles and progression gates are catalog metadata. They do not supply approved passages, explanations or assignments.
- [Student interests](../../apps/student/lib/main.dart) include art, science, nature, space, robotics, stories, sports and puzzles. Phase 1 uses synthetic interest labels for analogies and never queries stored preferences.
- [The adapter](../../curriculum/ACTIVITY_ADAPTER.md) publishes typed attempts, hints, and resume. [The existing companion cues](../../apps/student/hybrid/src/main.tsx) include arrival, rest, world, challenge, encouragement and celebration. New dialogue cues would extend that contract without replacing the customized character.
- [T03's evidence route](../../backend/app/api/learning.py) is a scoped read path. The tutor must not obtain T03 answer keys or write access to attempts, assessment, mastery or unlocks. Real read tools, approved Arabic hint and dialogue catalogs, curriculum beyond the two reference lessons, educator review and device voice verification remain dependencies.

The current adapter hands React an approved activity projection and accepted progress state through a versioned `MessagePort`. Flutter retains the session. A future tutor scope should resolve an allowlisted release, activity, and objective from the authenticated server context. It should send only the minimum safe projection to inference, including an optional interest category when approved. Any companion cue proposed by the tutor should map to an existing bounded presentation action. A dialogue, a tool result, and a progress write have separate lifecycles.
