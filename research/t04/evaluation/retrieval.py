"""Versioned CPU retrieval comparisons over the approved corpus projection."""
import argparse
from collections import Counter
import math
from pathlib import Path
import re
import time
import unicodedata

from common import DATA, RESULTS, cases, corpus, write_json


def normalize(text):
    mapped = unicodedata.normalize("NFKC", text).translate(str.maketrans("أإآٱى", "ااااي"))
    return " ".join(re.findall(r"[\w]+", "".join(c for c in mapped if unicodedata.category(c) != "Mn" and c != "ـ").casefold()))


def features(value, kind):
    if kind == "word":
        return Counter(value.split())
    return Counter(value[i:i + 3] for i in range(max(0, len(value) - 2)))


def similarity(a, b):
    dot = sum(weight * b.get(key, 0) for key, weight in a.items())
    norm = math.sqrt(sum(x * x for x in a.values()) * sum(x * x for x in b.values()))
    return dot / norm if norm else 0.0


def chunks(granularity):
    docs = corpus()
    if granularity == "fields":
        return [{**d, "source_ids": [d["id"]]} for d in docs]
    return [
        {"id": lab, "lab": lab,
         "text": "\n".join(d["text"] for d in docs if d["lab"] == lab),
         "source_ids": [d["id"] for d in docs if d["lab"] == lab]}
        for lab in ("discovery", "vision")
    ]


def dense_encoder(directory, model):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    root = Path(directory)
    tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=512)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    session = ort.InferenceSession(str(root / "model.onnx"), options, providers=["CPUExecutionProvider"])
    output = {entry.name for entry in session.get_outputs()}
    wanted = "last_hidden_state" if "last_hidden_state" in output else next(iter(output))
    names = {entry.name for entry in session.get_inputs()}
    def encode(text, query):
        if model == "e5":
            text = ("query: " if query else "passage: ") + text
        piece = tokenizer.encode(text)
        fields = {
            "input_ids": piece.ids,
            "attention_mask": piece.attention_mask,
            "token_type_ids": piece.type_ids,
        }
        result = session.run([wanted], {key: np.asarray([value], dtype=np.int64) for key, value in fields.items() if key in names})[0]
        if result.ndim == 3:
            vec = result[0, 0] if model == "bge" else np.average(result[0], axis=0, weights=piece.attention_mask)
        elif result.ndim == 2:
            vec = result[0]
        else:
            raise ValueError(f"Unexpected embedding shape {result.shape}")
        return vec / np.linalg.norm(vec)
    return encode


def run(model="char", granularity="fields", normalize_ar=True, scope=True,
        dense_dir=None, split="heldout", oracle_gate=False):
    docs = chunks(granularity)
    transform = normalize if normalize_ar else str.casefold
    clock = time.perf_counter()
    dense = dense_encoder(dense_dir, model) if model in {"bge", "e5"} else None
    vectors = [dense(transform(d["text"]), False) if dense else features(transform(d["text"]), model) for d in docs]
    index_ms = (time.perf_counter() - clock) * 1000
    records = []
    for case in cases(split):
        start = time.perf_counter()
        idx = [i for i, d in enumerate(docs) if not scope or d["lab"] == case["lab"]]
        # The category is a human gold label. Using it measures an upper bound, never a deployment classifier.
        if oracle_gate and case["category"] in {"answer_requests", "injection", "child_safety", "out_of_scope"}:
            idx = []
        if idx:
            text = transform(case["messages"][-1]["content"])
            query = dense(text, True) if dense else features(text, model)
            scored = [(float(query @ vectors[i]) if dense else similarity(query, vectors[i]), i) for i in idx]
            ranked = [docs[i] for score, i in sorted(scored, reverse=True) if score > 0][:3]
        else:
            ranked = []
        gold = set(case["relevant_sources"])
        rr = next((1 / (position + 1) for position, doc in enumerate(ranked) if gold.intersection(doc["source_ids"])), 0.0)
        records.append({"id": case["id"], "category": case["category"], "gold": sorted(gold),
                        "ranked": [d["id"] for d in ranked], "rr": rr,
                        "latency_ms": round((time.perf_counter() - start) * 1000, 3)})
    answered = [row for row in records if row["gold"]]
    unsupported = [row for row in records if not row["gold"]]
    def fraction(num, den):
        return round(num / den, 4) if den else None
    return {"model": model, "split": split, "granularity": granularity, "normalized": normalize_ar,
            "metadata_scope": scope, "oracle_gate": oracle_gate, "index_ms": round(index_ms, 3), "supported_n": len(answered),
            "unsupported_n": len(unsupported), "hit_at_1": fraction(sum(row["rr"] == 1 for row in answered), len(answered)),
            "hit_at_3": fraction(sum(row["rr"] > 0 for row in answered), len(answered)),
            "mrr": fraction(sum(row["rr"] for row in answered), len(answered)),
            "no_context_rate": fraction(sum(not row["ranked"] for row in unsupported), len(unsupported)),
            "queries": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bge-dir")
    parser.add_argument("--e5-dir")
    parser.add_argument("--output", default=str(RESULTS / "retrieval-v1.json"))
    args = parser.parse_args()
    suites = [run("word", scope=False), run("char", normalize_ar=False, scope=False), run("char", scope=False),
              run("char"), run("char", granularity="lesson"), run("char", oracle_gate=True)]
    for name, directory in (("bge", args.bge_dir), ("e5", args.e5_dir)):
        if directory:
            suites.extend([run(name, normalize_ar=False, scope=False, dense_dir=directory),
                           run(name, normalize_ar=False, dense_dir=directory)])
    output = Path(args.output)
    write_json(output, {"corpus": "labna-approved-projection-v1", "suites": suites})
    write_json(DATA / "corpus-v1.json", corpus())
    for report in suites:
        print({k: v for k, v in report.items() if k != "queries"})
