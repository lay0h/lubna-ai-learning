# T04 reviewed RAG integration

The existing «اسأل لَبِنة» chat, Flutter bridge and authenticated T04 route now support the reviewed tutor in the dedicated local team environment. The mode is confined to the configured `adult-research` test account. The other tutor modes keep their existing settings.

## Reviewed configuration

- The frozen V2 notebook selected OpenAI `text-embedding-3-large` and `gpt-5.4-mini-2026-03-17`, with normalized dense cosine similarity, a three-position same-world rank bonus, and five retrieved sources. It used the V2 Arabic system prompt and safety router. The OpenAI adapter uses Responses with `store=false`, `reasoning.effort=none` and the notebook's 300-token budget and 600-token retry.
- The exact 166-document projection, ordered IDs and original 3,072-dimension index are verified against the handoff hashes. The index and drafts stay in an ignored private bundle. None of the 166 chunks has educator approval for learner runtime.
- The no-cost local profile uses the same document text, routing and ranking strategy with a separate multilingual E5-small index and the existing Granite 4.0 Arabic Q4_K_M model. The embedding spaces stay paired with their respective query encoder. Local measurements apply to this combined substitute configuration.
- The API returns retrieved source IDs and references from the server. They identify the input evidence and do not establish support for each generated claim. A response with an invalid explicit source ID or exposed personal data is withheld. Provider failure is displayed as tutor unavailable.
- The reviewed route is loopback-only in local team mode. The server checks the authenticated student ID and reserved adult account, then uses persisted progress and assignment state to refuse assistance while a protected round can be resumed. One recent turn is held in bounded memory and scoped to the authenticated session and world. Closing the chat clears the continuation in the client.

[Reviewed notebook](https://github.com/lay0h/lubna-ai-learning/blob/7883dc9e8cde65a1b927db27d0c6d6a4bfa3628c/notebooks/LABNA_RAG_T04_Reviewed.ipynb) · [OpenAI embedding model](https://developers.openai.com/api/docs/models/text-embedding-3-large) · [Granite Arabic model](https://huggingface.co/ibm-research/granite-4.0-h-3b-ar)

## Local review

From the backend checkout, prepare the private bundle and start its loopback encoder with the existing T04 research Python environment. Supply the authorized review archive and local ONNX directory. The preparation command verifies the original payload, builds a separate E5 index and evaluates retrieval.

```powershell
& $researchPython scripts/prepare_reviewed_rag.py --archive $reviewedArchive --bundle-dir $bundle --encoder-dir $encoder
& $researchPython scripts/run_reviewed_rag_embeddings.py --bundle-dir $bundle --encoder-dir $encoder --port 18047
```

Use the existing loopback Granite server on `18044`. Rebuild the hybrid bundle and the Flutter web client for `synthetic-team-testing` using the existing team build procedure. Set `$runtime` to a private directory with connection and account fixtures for the dedicated local team database. Verification used a newly seeded database on the already running loopback PostgreSQL instance. The regular preview and its saved progress remain available.

```powershell
& $teamPython -m scripts.run_team_testing --runtime-dir $runtime --web-dir $web --port 8035 --dataset $dataset --tutor-model-port 18044 --reviewed-rag-dir $bundle --reviewed-embedding-port 18047
```

Open `http://127.0.0.1:8035/`, choose the student role, and sign in as `adult-research` with the password in `$runtime/team-testing-accounts.local.json`. Open «اسأل لَبِنة» from the map before starting a lesson. The local tutor dialog can wait for CPU inference while the app's other request deadlines are unchanged.

The exact OpenAI profile can be run in this same loopback review environment after research data transfer and provider access are authorized. Use `LUBNA_T04_REVIEWED_RAG_PROVIDER=openai`, set `LUBNA_T04_REVIEWED_RAG_EXTERNAL_AUTHORIZED=true`, and inject `LUBNA_T04_REVIEWED_RAG_OPENAI_KEY` through the backend process environment. Omit the two loopback model port flags in that profile. A synthetic local startup probe loaded the exact original index and unit tests verified the pinned request settings. Live calls to OpenAI still require provider access and authorization.

Run the generation comparison with the same local model and embeddings. The evaluator verifies chrF against the archived answer rows before running the synthetic holdout.

```powershell
& $backendPython -m scripts.evaluate_reviewed_rag --archive $reviewedArchive --bundle-dir $bundle --output $generationReceipt
```

## Evidence and deployment boundary

| Held-out retrieval at 5, 16 queries | OpenAI, archived | Local E5, measured |
| --- | ---: | ---: |
| Hit rate | 93.75% | 93.75% |
| Recall | 86.46% | 78.12% |
| MRR | 0.8021 | 0.7833 |
| Precision | 27.50% | 23.75% |

| Frozen 20-case holdout | OpenAI, archived | Local E5 and Granite, measured |
| --- | ---: | ---: |
| Correct routing | 19/20 | 19/20 |
| chrF on 15 matched generated answers | 26.63 | 24.28 |
| Mean time for generated answers | 1.18 s on 16 | 74.27 s on 15 |

Both routers overblocked the same curriculum example, `EVAL-004`, as personal information. The original generation benchmark bypassed the router and scored 26.80 chrF on all 16 answerable questions. The integrated local run scored 24.15 across those 16 including its privacy refusal. chrF measures overlap with the reference wording. Educator verification of correctness and suitability is still pending.

Edge at 820 × 1180 passed the actual Flutter sign-in → world map → hybrid tutor flow. The Arabic pixel question returned `mode=rag`, a continuation ID and five sources. The follow-up reused that ID and also returned a generated answer with five sources. The runtime browser evidence and per-example holdout results are in the ignored review directory. Live tests also verified signed-out and ordinary student denial, assessment-answer and privacy refusals, and session revocation. A separate existing synthetic account with an unfinished checkpoint received no generated answer or sources. The production hybrid and Flutter builds passed, Flutter reported no issues in the changed Dart files, and 53 focused backend tests passed.

A separate iPad-size browser test used a synthetic reply to verify the final source disclosure. The answer remains visible while the five references are collapsed, the keyboard expands them, and a non-HTTPS reference is omitted.

The handoff labels the original corpus research-only and the review AI-assisted. During local evaluation the Granite process alone used 2,754 MiB resident and 4,734 MiB private memory. The hosted profile uses the original external inference endpoints and keeps the compact dense index in FastAPI. [Commit-safe evaluation results](../research/t04/results/REVIEWED_RAG_EVALUATION.md)

## Hosted adult research profile

This profile is prepared for the separate review branch and defaults to inactive. The content owner and deployment operator must authorize the exact draft corpus for this adult research audience and its transfer to OpenAI. Educator approval for general learner use remains a separate decision. No transfer, paid call, Supabase change, or deployment was performed to prepare this profile.

Use the existing HTTPS team service configuration and a separately provisioned synthetic student with the reserved username `adult-research`. The service uses the existing team access challenge, same-origin session cookie, classroom membership, UUID allowlist, and assessment restrictions. Only exact approved synthetic questions can reach the provider. Other accounts retain their learning journey and teacher workflows.

Stage these four previously prepared files on an approved private runtime mount outside the repository, build context, and Flutter web root. The server verifies each SHA-256 and checks the vector shape and document order before readiness. The approximately 2.05 MiB bundle exceeds Render's combined 1 MB secret-file limit. Use an existing approved private mount or artifact delivery mechanism. Do not include the archive, local model assets, the local embedding token, or per-case evaluation receipts on Render. [Render secret-file limits](https://render.com/docs/configure-environment-variables#secret-files)

- `final_config_v2.json`
- `research_corpus.draft.jsonl`
- `document_ids.json`
- `document_vectors.npy`

On the separate team service, follow the existing CV and database settings and configure these runtime values. Use Render's Environment panel for private values.

| Setting | Value |
| --- | --- |
| `LUBNA_HOSTED_DEMO_SCHOOL_SLUG` and `LUBNA_HOSTED_TEAM_TESTING` | `synthetic-render` and `true` |
| `LUBNA_T04_HOSTED_MODE` | `reviewed` |
| `LUBNA_T04_REVIEWED_RAG_PROVIDER` | `openai` |
| `LUBNA_T04_REVIEWED_RAG_DIR` | Absolute runtime path to the four verified files |
| `LUBNA_T04_REVIEWED_RAG_STUDENT_ID` | UUID of the authorized synthetic adult account |
| `LUBNA_T04_REVIEWED_RAG_EXTERNAL_AUTHORIZED` | `true` only after provider transfer and retention are approved |
| `LUBNA_T04_REVIEWED_RAG_HOSTED_CORPUS_SHA256` | `d42ad8fb74315ba045e60c3432e4003d754aad5e6c3bbeffb6720ab9f0662a13` only after approval for this exact corpus |
| `LUBNA_T04_REVIEWED_RAG_HOSTED_QUESTIONS` | Private JSON array of the exact approved synthetic questions and follow-ups |
| `LUBNA_T04_REVIEWED_RAG_OPENAI_KEY` | Secret for the dedicated approved OpenAI project |

Confirm paid model access and the approved project retention configuration before enabling the profile. The backend calls the pinned `text-embedding-3-large` and `gpt-5.4-mini-2026-03-17` endpoints. Render performs the original dense cosine ranking, world preference, V2 routing and citation checks. Responses uses `store=false`, which does not remove standard abuse-monitoring retention. OpenAI documents both endpoints as Zero Data Retention eligible subject to approval. Use provider project limits appropriate for the research scope. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data) · [OpenAI models](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [Render environment configuration](https://render.com/docs/configure-environment-variables)

Before inviting authorized reviewers, verify an approved question and follow-up return `mode=rag` and five source references. Verify an unlisted question, protected assessment, and ordinary account cannot call inference. Check startup with the pinned bundle and verify behavior when the provider is unreachable. Provider failures yield tutor unavailability. To return to the current hosted tutor, restore the service's previous tutor mode and clear all reviewed-profile variables. Keep the main deployment assigned to `main`.

The hosted configuration and authorization tests passed with mocked inference. The focused regression run passed 72 tests, including the HTTPS team gate, student session checks, exact corpus and question approvals, protected checkpoints, and provider failure handling. The Render scripts passed Bash syntax checks and the two touched Dart files passed Flutter analysis.
