import json
import struct
from types import SimpleNamespace

import pytest

from app.services import reviewed_rag, reviewed_rag_index
from app.services.cv_cloud_storage import PrivateStorageError


@pytest.fixture
def bundle(monkeypatch):
    corpus = {
        "chunk_id": "synthetic-fixture",
        "world_id": "visual_intelligence",
        "text": "مثال تجريبي",
        "runtime_allowed": False,
    }
    header = b"{'descr': '<f4', 'fortran_order': False, 'shape': (1, 2), }\n"
    files = {
        "final_config_v2.json": b'{"research_only":true,"production_ready":false}',
        "research_corpus.draft.jsonl": json.dumps(corpus).encode(),
        "document_ids.json": b'["synthetic-fixture"]',
        "document_vectors.npy": (
            b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header
            + struct.pack("<2f", 0.0, 1.0)
        ),
    }
    monkeypatch.setattr(reviewed_rag_index, "DOCUMENT_COUNT", 1)
    monkeypatch.setitem(reviewed_rag_index.PROFILE_DIMENSIONS, "openai", 2)
    for name, payload in files.items():
        monkeypatch.setitem(reviewed_rag_index.SOURCES, name, reviewed_rag_index.sha256(payload))
    return files


def test_private_review_bundle_reads_only_pinned_objects_and_verifies_digests(bundle):
    requested = []

    def read(key, *, limit):
        requested.append(key)
        prefix, name = key.split("/")
        assert prefix == "reviewed-v2"
        assert limit == reviewed_rag.ARTIFACT_LIMITS[name]
        return bundle[name]

    storage = SimpleNamespace(
        verify_private_bucket=lambda: requested.append("private bucket metadata"),
        read_private_object=read,
    )
    index = reviewed_rag.load_private_openai_index(storage)
    assert requested == ["private bucket metadata", *(f"reviewed-v2/{name}" for name in bundle)]
    assert index.rank([0, 1], None)[0]["chunk_id"] == "synthetic-fixture"

    bundle["document_vectors.npy"] += b"corrupted"
    with pytest.raises(ValueError, match="Unexpected digest for reviewed RAG artifact document_vectors.npy"):
        reviewed_rag.load_private_openai_index(storage)


def test_private_review_bundle_rejects_unverified_storage_before_reading_objects():
    def denied():
        raise PrivateStorageError()

    storage = SimpleNamespace(
        verify_private_bucket=denied,
        read_private_object=lambda *_args, **_kwargs: pytest.fail("unverified bucket was read"),
    )
    with pytest.raises(RuntimeError, match="private reviewed RAG bundle could not be fetched"):
        reviewed_rag.load_private_openai_index(storage)
