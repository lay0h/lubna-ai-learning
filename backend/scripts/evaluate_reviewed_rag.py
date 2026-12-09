"""Evaluate the integrated local alternative on the reviewed notebook's holdout."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
from statistics import mean
from time import monotonic
from types import SimpleNamespace
from zipfile import ZipFile

from app.services.reviewed_rag import create_reviewed_tutor

FROZEN_TEST = "cc2c57e66f0277cbde47f95b7fc70b7d89c7a2a3fbc5272a9788ca050bc7a546"


def chrf(hypothesis, reference):
    # Match the notebook's SacreBLEU CHRF defaults: char order 6, beta 2,
    # no word n-grams, no whitespace, effective order for short answers.
    hypothesis, reference = ("".join(text.split()) for text in (hypothesis, reference))
    precisions, recalls = [], []
    for order in range(1, 7):
        hyp, ref = (
            Counter(text[i:i + order] for i in range(len(text) - order + 1))
            for text in (hypothesis, reference)
        )
        if hyp and ref:
            overlap = (hyp & ref).total()
            precisions.append(overlap / hyp.total())
            recalls.append(overlap / ref.total())
    if not precisions or not any(recalls):
        return 0.0
    p, r = mean(precisions), mean(recalls)
    return 500 * p * r / (4 * p + r)


def reference_rows(archive):
    with ZipFile(archive) as file:
        test = file.read("research_submission/evaluation/test.draft.jsonl")
        assert hashlib.sha256(test).hexdigest() == FROZEN_TEST, "Holdout hash changed."
        cases = [json.loads(row) for row in test.splitlines() if row.strip()]
        data = file.read("research_submission/results/heldout/heldout_generation.csv")
        archive_rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        for row in archive_rows:
            assert abs(chrf(row["answer"], row["reference_answer"]) - float(row["chrf"])) < 0.00001, (
                "Local chrF does not reproduce the archived notebook scores."
            )
    originals = {row["query_id"]: row for row in archive_rows if row["condition"] == "rag"}
    assert len(cases) == 20 and len(originals) == 16
    return cases, originals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--embedding-port", type=int, default=18047)
    parser.add_argument("--model-port", type=int, default=18044)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cases, originals = reference_rows(args.archive)
    tutor = create_reviewed_tutor(SimpleNamespace(
        t04_reviewed_rag_provider="local",
        t04_reviewed_rag_dir=args.bundle_dir,
        t04_reviewed_rag_embedding_port=args.embedding_port,
        t04_local_model_port=args.model_port,
    ))
    results = []
    for case in cases:
        query_id = case["query_id"]
        start = monotonic()
        reply = tutor.respond(
            question=case["question"], world=case["world_id"],
            session_token="synthetic-t04-heldout", mode=case["mode"],
        )
        recorded = {
            "query_id": query_id,
            "expected_action": case["expected_action"],
            "action": reply["action"],
            "mode": reply["mode"],
            "elapsed_s": round(monotonic() - start, 3),
            "source_ids": [item["id"] for item in reply["sources"]],
            "answer": reply["answer"],
        }
        if query_id in originals:
            recorded["archive_chrf"] = float(originals[query_id]["chrf"])
            recorded["local_chrf"] = chrf(reply["answer"], case["reference_answer"])
        results.append(recorded)
        print(f"{query_id} {reply['action']} {recorded['elapsed_s']:.2f}s", flush=True)
    comparisons = [row for row in results if "archive_chrf" in row]
    generated = [row for row in comparisons if row["mode"] == "rag"]
    report = {
        "scope": "research_only_synthetic_holdout",
        "local_embedding": "intfloat/multilingual-e5-small",
        "local_generation": "granite-4.0-h-3b-ar.Q4_K_M",
        "retrieval": "dense_cosine_prefer_world_top_5",
        "original_chrf": mean(row["archive_chrf"] for row in comparisons),
        "local_chrf_all_16": mean(row["local_chrf"] for row in comparisons),
        "local_generated_answers": len(generated),
        "paired_archive_chrf": mean(row["archive_chrf"] for row in generated) if generated else None,
        "paired_local_chrf": mean(row["local_chrf"] for row in generated) if generated else None,
        "local_mean_elapsed_s_generated": mean(row["elapsed_s"] for row in generated) if generated else None,
        "routing_correct": sum(row["action"] == row["expected_action"] for row in results),
        "cases": results,
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "cases"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
