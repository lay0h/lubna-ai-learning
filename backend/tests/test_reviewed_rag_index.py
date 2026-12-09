import io
import json
import struct
from array import array
from types import SimpleNamespace

import pytest

from app.services.reviewed_rag_index import (
    LOCAL_MODEL,
    ReviewedIndex,
    _float32_matrix,
    load_index,
)
from scripts import run_reviewed_rag_embeddings as embeddings


def test_reviewed_index_ranks_stably_and_prefers_world_without_filtering():
    corpus = [
        {"chunk_id": str(index), "world_id": world}
        for index, world in enumerate(
            ["discover_ai", None, "visual_intelligence", "visual_intelligence", None, "language_lab"]
        )
    ]
    vectors = array("f", ([1] + [0] * 383) * len(corpus))
    index = ReviewedIndex({}, corpus, vectors, "local")
    query = [5] + [0] * 383

    assert [row["chunk_id"] for row in index.rank(query, None)] == ["0", "1", "2", "3", "4"]
    assert [row["chunk_id"] for row in index.rank(query, "visual_intelligence")] == ["2", "0", "3", "1", "4"]
    with pytest.raises(ValueError, match="dimensions"):
        index.rank([1] * 3072, None)
    with pytest.raises(ValueError, match="finite and nonzero"):
        index.rank([0] * 384, None)
    with pytest.raises(ValueError, match="finite and nonzero"):
        index.rank([float("nan")] * 384, None)


def test_reviewed_matrix_rejects_unsafe_dtypes_and_missing_values():
    header = b"{'descr': '<f4', 'fortran_order': False, 'shape': (1, 2), }\n"
    start = b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header))
    payload = struct.pack("<2f", 0.0, 1.0)
    assert list(_float32_matrix(start + header + payload, (1, 2))) == [0, 1]
    with pytest.raises(ValueError, match="dimensions or dtype"):
        _float32_matrix(start + header.replace(b"<f4", b"|O "), (1, 2))
    with pytest.raises(ValueError, match="Incomplete"):
        _float32_matrix(start + header + payload[:4], (1, 2))


def test_index_rejects_unpinned_config(tmp_path):
    (tmp_path / "final_config_v2.json").write_text("{}", encoding="ascii")
    with pytest.raises(ValueError, match="Unexpected digest"):
        load_index(tmp_path, "openai")


def test_embedding_service_requires_loopback_origin_and_token(monkeypatch):
    token = "test-local-token" * 3
    seen = []

    def encode(text, *, query):
        seen.append((text, query))
        return array("f", [0.0, 1.0])

    def inspect_binding(address, handler):
        assert address == ("127.0.0.1", 18047)
        return SimpleNamespace(server_port=address[1], handler=handler)

    monkeypatch.setattr(embeddings, "HTTPServer", inspect_binding)
    server = embeddings.create_server(18047, token, encode)
    body = json.dumps({"model": LOCAL_MODEL, "input": ["sample"]}).encode()

    def exchange(*headers, host="127.0.0.1:18047"):
        head = [
            "POST /v1/embeddings HTTP/1.1",
            f"Host: {host}",
            "Content-Type: application/json",
            f"Content-Length: {len(body)}",
            *headers,
        ]
        incoming = io.BytesIO(("\r\n".join(head) + "\r\n\r\n").encode() + body)
        outgoing = bytearray()
        connection = SimpleNamespace(
            settimeout=lambda _: None,
            makefile=lambda *_: incoming,
            sendall=outgoing.extend,
        )
        server.handler(connection, ("127.0.0.1", 1), server)
        response_headers, response = bytes(outgoing).split(b"\r\n\r\n", 1)
        return int(response_headers.split()[1]), json.loads(response)

    assert exchange()[0] == 401
    auth = f"Authorization: Bearer {token}"
    assert exchange(auth, "Origin: https://example.test")[0] == 404
    assert exchange(auth, host="example.test")[0] == 404
    status, payload = exchange(auth)
    assert status == 200
    assert payload["data"] == [{"object": "embedding", "index": 0, "embedding": [0, 1]}]
    assert seen == [("sample", True)]
