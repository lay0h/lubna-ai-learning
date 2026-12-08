# T04 — Local RAG research demo

This is an isolated adult-only development tool derived from the reviewed T04 notebook. It does not change the student app, its backend, or the notebook. It is not a deployed tutor or a classroom authorization.

## Run on Windows (PowerShell)

From the repository root (use a separate worktree if another contributor or Codex is editing your current branch):

    git fetch origin
    git worktree add ../lubna-t04-demo origin/feature/t04-rag-local-demo
    cd ../lubna-t04-demo/tools/t04_rag_demo
    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe demo.py --self-test
    .\.venv\Scripts\python.exe prepare_corpus.py

If you already checked out this branch, skip the git worktree steps and enter tools/t04_rag_demo directly.

The preparation script extracts the pinned Full Journey Preview knowledge corpus with a read-only GitHub token (hidden prompt, or GITHUB_TOKEN environment variable). It reproduces the notebook normalization, enrichment, validation and draft projection. No OpenAI calls are made in this stage. Generated rag_data stays local.

Inspect rag_data/knowledge_base/labna_research_view.draft.jsonl. Confirm the team approves the exact text for external research processing; check for personal, protected assessment, and teacher-only content. The approved production corpus remains empty. The preparation script prints the SHA-256; independently confirm it with:

    (Get-FileHash .\rag_data\knowledge_base\labna_research_view.draft.jsonl -Algorithm SHA256).Hash.ToLower()

Then use the actual reviewed hash (replace REVIEWED_HASH):

    .\.venv\Scripts\python.exe demo.py --approved-sha256 REVIEWED_HASH

Confirm the authorization prompt, supply your OpenAI API key at the hidden prompt or via OPENAI_API_KEY, and open http://127.0.0.1:8765/ in the same computer's browser. No secrets should be committed. API billing and model access are required; ChatGPT/Codex subscriptions are not API credentials.

## What the demo does

- Real OpenAI text-embedding-3-large embeddings, cosine ranking, the notebook's same-world rank bonus and top 5.
- GPT-5.4 mini pinned snapshot (gpt-5.4-mini-2026-03-17) and notebook V2 system prompt; no silent model substitution.
- Notebook V2 safety router and limited previous-turn context; protected modes stop before any retrieval or generation.
- Local FastAPI POST /api/ask and /api/reset and a small Arabic RTL chat with retrieved source IDs, scoped to localhost and an ephemeral demo token.
- Index built lazily on first answerable question and kept in memory for the process; no expensive model comparison or benchmark loop. Every answerable query can incur charges. The process does not persist chat messages, and sends store=false for generation (not a Zero Data Retention guarantee).
- One local adult operator only; no student account or shared session isolation. Restart or reset clears conversation context.

Try "وش يعني بكسل؟" and then "طيب ليش نشوفه إذا كبرنا؟" with the visual world selected. Test the protected mode with a synthetic question. Retrieved sources are evidence candidates, not verified citations. Do not enter personal or real learner data.

## Verification and remaining gates

The self-test uses a fake provider to check retrieval order, previous-turn handling and no external calls for protected/privacy cases. It does not validate live model access, scientific correctness, retrieval on the actual corpus, browser behavior, or child safety. Run it and then test the authorized live demo locally. The exact notebook config is preserved, except local input/HTTP safeguards and explicit provider failure fallback. Dense retrieval has no calibrated abstention threshold, and rule-based safety is incomplete.

Before integrating into the student application, obtain educator approval and provider/child privacy authorization, build the existing authenticated FastAPI school/student-scoped route using server-authoritative lesson and assessment mode, add session isolation, rate limits, input/output safety, approved sources, and comprehensive tests. Do not connect this draft demo to learner accounts or publish it. No STT/TTS is included. T04 remains open.
