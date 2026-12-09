"""Pinned research corpus and cosine ranking from the reviewed T04 notebook."""

import ast
import hashlib
import io
import json
import struct
import sys
from array import array
from collections.abc import Callable
from math import fsum, isfinite, sqrt
from pathlib import Path
from typing import Any, Sequence

CONFIG_HASH = "52e30ae351cb08bcb0cccfe1d8d5c9e99f3572f4e77a22cd2775318fccae21ba"
CORPUS_HASH = "d42ad8fb74315ba045e60c3432e4003d754aad5e6c3bbeffb6720ab9f0662a13"
IDS_HASH = "3c43441fe145d94c86dec6008b9d47a26b0a44cb1898596d466c0472049716b6"
OPENAI_VECTORS_HASH = "abd9c338559f281029e48b6ab338f612edab2c5d8df1166b7b17b6a6eac9869e"
LOCAL_MODEL = "intfloat/multilingual-e5-small"
LOCAL_ENCODER_HASHES = {
    "model.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}
SOURCES = {
    "final_config_v2.json": CONFIG_HASH,
    "research_corpus.draft.jsonl": CORPUS_HASH,
    "document_ids.json": IDS_HASH,
    "document_vectors.npy": OPENAI_VECTORS_HASH,
}
PROFILE_DIMENSIONS = {"openai": 3072, "local": 384}
DOCUMENT_COUNT = 166
TOP_K = 5
PREFERRED_WORLD_BONUS = 3


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _verify_artifact(name: str, data: bytes, checksum: str) -> bytes:
    if sha256(data) != checksum:
        raise ValueError(f"Unexpected digest for reviewed RAG artifact {name}")
    return data


def verified_bytes(path: Path, checksum: str) -> bytes:
    return _verify_artifact(path.name, path.read_bytes(), checksum)


def verify_local_encoder(directory: Path) -> None:
    for filename, checksum in LOCAL_ENCODER_HASHES.items():
        verified_bytes(directory / filename, checksum)


def _float32_matrix(data: bytes, shape: tuple[int, int]) -> array:
    """Read the pinned little-endian C-contiguous NumPy v1 format without pickle."""
    content = io.BytesIO(data)
    if content.read(8) != b"\x93NUMPY\x01\x00":
        raise ValueError("Unexpected reviewed vector matrix format")
    header_length = struct.unpack("<H", content.read(2))[0]
    if header_length > 512:
        raise ValueError("Unexpected reviewed vector matrix header size")
    header = ast.literal_eval(content.read(header_length).decode("ascii").strip())
    if header != {"descr": "<f4", "fortran_order": False, "shape": shape}:
        raise ValueError("Unexpected reviewed vector matrix dimensions or dtype")
    payload = content.read()
    if len(payload) != shape[0] * shape[1] * 4:
        raise ValueError("Incomplete reviewed vector matrix")
    matrix = array("f")
    matrix.frombytes(payload)
    if sys.byteorder != "little":
        matrix.byteswap()
    if any(not isfinite(value) for value in matrix):
        raise ValueError("Non-finite reviewed document vector")
    return matrix


class ReviewedIndex:
    def __init__(
        self,
        config: dict[str, Any],
        corpus: list[dict[str, Any]],
        matrix: array,
        profile: str,
    ):
        self.config = config
        self.profile = profile
        self.dimension = PROFILE_DIMENSIONS[profile]
        self._corpus = tuple(corpus)
        self._document_vectors = tuple(
            memoryview(matrix)[start:start + self.dimension]
            for start in range(0, len(matrix), self.dimension)
        )
        if any(
            abs(fsum(value * value for value in vector) - 1.0) > 1e-4
            for vector in self._document_vectors
        ):
            raise ValueError("Reviewed document vectors must be normalized")

    def rank(self, query_vector: Sequence[float], world_id: str | None) -> list[dict[str, Any]]:
        if len(query_vector) != self.dimension:
            raise ValueError("Query vector dimensions do not match the reviewed embedding profile")
        norm = sqrt(fsum(value * value for value in query_vector))
        if not isfinite(norm) or not norm:
            raise ValueError("Query vector must be finite and nonzero")
        query = [value / norm for value in query_vector]
        scores = [fsum(q * d for q, d in zip(query, vec)) for vec in self._document_vectors]
        order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
        if world_id:
            prior_ranks = {index: rank for rank, index in enumerate(order)}
            order.sort(
                key=lambda index: prior_ranks[index]
                - PREFERRED_WORLD_BONUS * (self._corpus[index]["world_id"] == world_id)
            )
        return [dict(self._corpus[index]) for index in order[:TOP_K]]


def _load_corpus(read: Callable[[str], bytes]) -> tuple[dict, list[dict]]:
    config = json.loads(read("final_config_v2.json"))
    corpus = [json.loads(line) for line in read("research_corpus.draft.jsonl").splitlines()]
    ids = json.loads(read("document_ids.json"))
    if (
        len(corpus) != DOCUMENT_COUNT
        or [row["chunk_id"] for row in corpus] != ids
        or len(set(ids)) != DOCUMENT_COUNT
        or any(row["runtime_allowed"] is not False for row in corpus)
        or config["research_only"] is not True
        or config["production_ready"] is not False
    ):
        raise ValueError("Reviewed RAG source scope or order does not match the research bundle")

    return config, corpus


def load_openai_index(read: Callable[[str], bytes]) -> ReviewedIndex:
    def read_verified(name: str) -> bytes:
        return _verify_artifact(name, read(name), SOURCES[name])

    config, corpus = _load_corpus(read_verified)
    shape = (DOCUMENT_COUNT, PROFILE_DIMENSIONS["openai"])
    matrix = _float32_matrix(read_verified("document_vectors.npy"), shape)
    return ReviewedIndex(config, corpus, matrix, "openai")


def load_index(bundle_dir: Path, profile: str) -> ReviewedIndex:
    if profile == "openai":
        return load_openai_index(lambda name: (bundle_dir / name).read_bytes())
    if profile != "local":
        raise ValueError("Unsupported reviewed embedding profile")

    config, corpus = _load_corpus(lambda name: verified_bytes(bundle_dir / name, SOURCES[name]))
    manifest = json.loads((bundle_dir / "local_index.json").read_text(encoding="utf-8"))
    if manifest != {
        "model": LOCAL_MODEL,
        "corpus_sha256": CORPUS_HASH,
        "encoder_sha256": LOCAL_ENCODER_HASHES,
        "vectors_sha256": manifest.get("vectors_sha256"),
    }:
        raise ValueError("Local vector matrix must use the pinned E5 encoder and reviewed corpus")
    checksum = manifest["vectors_sha256"]
    if not isinstance(checksum, str) or len(checksum) != 64:
        raise ValueError("Invalid local vector matrix digest")
    data = verified_bytes(bundle_dir / "local_document_vectors.npy", checksum)
    shape = (DOCUMENT_COUNT, PROFILE_DIMENSIONS[profile])
    return ReviewedIndex(config, corpus, _float32_matrix(data, shape), profile)
