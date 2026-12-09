"""Serve the pinned E5 encoder to LABNA over authenticated loopback HTTP."""

import argparse
import hmac
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
RESEARCH_EVALUATION = BACKEND.parent / "research" / "t04" / "evaluation"
sys.path.insert(0, str(BACKEND))

from app.services.reviewed_rag_index import LOCAL_MODEL, verify_local_encoder  # noqa: E402

PORT = 18047
TOKEN_FILENAME = "embedding-token.local.txt"


def load_encoder(encoder_dir: Path):
    verify_local_encoder(encoder_dir)
    sys.path.insert(0, str(RESEARCH_EVALUATION))
    from retrieval import dense_encoder

    return dense_encoder(encoder_dir, "e5")


def create_server(port: int, token: str, encode) -> HTTPServer:
    if len(token) < 32 or not token.isascii():
        raise ValueError("A local embedding bearer token is required")

    class EmbeddingsHandler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, format, *args):
            # This private worker need not record any request metadata.
            pass

        def reply(self, status, payload):
            body = json.dumps(payload, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if (
                self.path != "/v1/embeddings"
                or self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]
                or self.headers.get("Origin") is not None
            ):
                self.reply(404, {"error": "unknown_endpoint"})
                return

            auth = self.headers.get_all("Authorization") or []
            if len(auth) != 1 or not hmac.compare_digest(
                auth[0].encode("latin1"), f"Bearer {token}".encode("ascii")
            ):
                self.reply(401, {"error": "invalid_local_token"})
                return

            try:
                if (
                    len(self.headers.get_all("Content-Length") or []) != 1
                    or self.headers.get("Transfer-Encoding") is not None
                    or self.headers.get_content_type() != "application/json"
                ):
                    raise ValueError
                length = int(self.headers["Content-Length"])
                if not 0 < length <= 8192:
                    raise ValueError
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict) or payload.get("model") != LOCAL_MODEL:
                    raise ValueError
                value = payload.get("input")
                if isinstance(value, list) and len(value) == 1:
                    value = value[0]
                if not isinstance(value, str) or not 0 < len(value.strip()) <= 1500:
                    raise ValueError
            except (ValueError, UnicodeError):
                self.reply(400, {"error": "invalid_embedding_request"})
                return

            try:
                vector = encode(value, query=True).tolist()
                self.reply(
                    200,
                    {
                        "object": "list",
                        "model": LOCAL_MODEL,
                        "data": [{"object": "embedding", "index": 0, "embedding": vector}],
                    },
                )
            except (ValueError, RuntimeError, UnicodeError):
                self.reply(503, {"error": "embedding_unavailable"})

    return HTTPServer(("127.0.0.1", port), EmbeddingsHandler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--encoder-dir", type=Path, required=True)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    token = (args.bundle_dir / TOKEN_FILENAME).read_text(encoding="ascii").strip()
    encode = load_encoder(args.encoder_dir)
    with create_server(args.port, token, encode) as server:
        print(f"Reviewed E5 embeddings ready on loopback port {server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
