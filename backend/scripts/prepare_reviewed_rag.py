"""Verify the research handoff, prepare E5 vectors, and compare held-out retrieval."""

import argparse
import csv
import io
import json
import secrets
import statistics
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from run_reviewed_rag_embeddings import TOKEN_FILENAME, load_encoder

from app.services.reviewed_rag_index import (
    CORPUS_HASH,
    LOCAL_ENCODER_HASHES,
    LOCAL_MODEL,
    SOURCES,
    TOP_K,
    load_index,
    sha256,
    verified_bytes,
)

ARCHIVE_HASH = "678903fccbadabc021df974eeae5f3a33810ec48e1e6ee33f64bf477a7148b14"
HELDOUT_HASH = "cc2c57e66f0277cbde47f95b7fc70b7d89c7a2a3fbc5272a9788ca050bc7a546"
INDEX_MANIFEST_HASH = "e22fa4282050c04a865882551fcedf3f550e8d9ac46c3ba120fdb9135d116199"
SUBMISSION_MANIFEST_HASH = "949c4823ef7ec5dbe686bd97fe4fe8e96739914c79c55b17eadf441367805501"
README_ADDENDUM_HASH = "c91ad5d84321fefcd2ecd8f9e9832e2808b311824b3dab31dc5fb7390264b3af"


def read_member(archive: ZipFile, name: str, checksum: str) -> bytes:
    data = archive.read(name)
    if sha256(data) != checksum:
        raise ValueError(f"Unexpected digest for research archive member {name}")
    return data


def atomic_write(filename: Path, data: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=filename.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
        temporary.write(data)
    try:
        temporary_path.replace(filename)
    finally:
        temporary_path.unlink(missing_ok=True)


def average_scores(records: list[dict]) -> dict:
    return {
        score: round(statistics.mean(float(row[score]) for row in records), 4)
        for score in ("hit", "recall", "mrr", "precision")
    }


def score_retrieval(ranked: list[str], gold: set[str]) -> dict:
    if not gold:
        raise ValueError("Held-out retrieval cases must have a relevant document")
    matches = [i for i, source in enumerate(ranked, 1) if source in gold]
    return {
        "hit": bool(matches),
        "recall": len(matches) / len(gold),
        "mrr": 1 / matches[0] if matches else 0.0,
        "precision": len(matches) / TOP_K,
    }


def prepare(archive_path: Path, bundle_dir: Path, encoder_dir: Path) -> dict:
    with ZipFile(io.BytesIO(verified_bytes(archive_path, ARCHIVE_HASH))) as archive:
        index_manifest = json.loads(
            read_member(archive, "research_index/manifest.json", INDEX_MANIFEST_HASH)
        )
        if index_manifest["hashes"] != SOURCES:
            raise ValueError("Unexpected research index manifest")
        submission_manifest = json.loads(
            read_member(archive, "research_submission/MANIFEST.json", SUBMISSION_MANIFEST_HASH)
        )
        # The index verification addendum postdates the archived submission manifest.
        submission_manifest["README.md"] = README_ADDENDUM_HASH
        submission = {
            name: read_member(archive, f"research_submission/{name}", checksum)
            for name, checksum in submission_manifest.items()
        }
        files = {
            name: read_member(archive, f"research_index/{name}", checksum)
            for name, checksum in SOURCES.items()
        }

    heldout_data = submission["evaluation/test.draft.jsonl"]
    if sha256(heldout_data) != HELDOUT_HASH:
        raise ValueError("Unexpected held-out question set")
    cases = [json.loads(line) for line in heldout_data.splitlines()]
    cases = [row for row in cases if row["expected_action"] == "answer"]
    originals = list(
        csv.DictReader(
            io.StringIO(submission["results/heldout/heldout_retrieval.csv"].decode("utf-8-sig"))
        )
    )
    if [row["query_id"] for row in cases] != [row["query_id"] for row in originals]:
        raise ValueError("Held-out cases differ from the published retrieval results")

    encode = load_encoder(encoder_dir)
    documents = [json.loads(line) for line in files["research_corpus.draft.jsonl"].splitlines()]
    started = time.perf_counter()
    vectors = np.asarray([encode(row["text"], query=False) for row in documents], dtype="<f4")
    index_seconds = round(time.perf_counter() - started, 4)
    matrix = io.BytesIO()
    np.save(matrix, vectors, allow_pickle=False)
    vector_data = matrix.getvalue()
    files["local_document_vectors.npy"] = vector_data
    files["local_index.json"] = json.dumps(
        {
            "model": LOCAL_MODEL,
            "corpus_sha256": CORPUS_HASH,
            "encoder_sha256": LOCAL_ENCODER_HASHES,
            "vectors_sha256": sha256(vector_data),
        },
        indent=2,
    ).encode("utf-8")

    bundle_dir.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        atomic_write(bundle_dir / name, data)

    reference = load_index(bundle_dir, "openai")
    local = load_index(bundle_dir, "local")
    scores = []
    latency = []
    for case in cases:
        started = time.perf_counter()
        vector = encode(case["question"], query=True)
        ranked = [row["chunk_id"] for row in local.rank(vector, case["world_id"])]
        latency.append((time.perf_counter() - started) * 1000)
        scores.append(score_retrieval(ranked, set(case["relevant_chunk_ids"])))

    receipt = {
        "research_only": True,
        "heldout_sha256": HELDOUT_HASH,
        "documents": len(documents),
        "heldout_questions": len(cases),
        "top_k": TOP_K,
        "retrieval_scope": reference.config["retrieval_scope"],
        "original_recorded": {
            "model": reference.config["embedding"],
            "dimensions": reference.dimension,
            "metrics": average_scores(originals),
        },
        "local_measured": {
            "model": LOCAL_MODEL,
            "dimensions": local.dimension,
            "index_seconds": index_seconds,
            "median_query_ms": round(statistics.median(latency), 2),
            "metrics": average_scores(scores),
        },
    }
    atomic_write(
        bundle_dir / "heldout-retrieval-comparison.local.json",
        (json.dumps(receipt, indent=2) + "\n").encode("utf-8"),
    )
    token_file = bundle_dir / TOKEN_FILENAME
    if not token_file.exists():
        try:
            with token_file.open("x", encoding="ascii") as handle:
                handle.write(secrets.token_urlsafe(32) + "\n")
        except FileExistsError:
            pass
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--encoder-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.archive, args.bundle_dir, args.encoder_dir), indent=2))


if __name__ == "__main__":
    main()
