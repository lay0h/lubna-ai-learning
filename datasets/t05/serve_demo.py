"""Local-only T05 candidate demo; no learner records or shared backend changes."""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
FEATURE = HERE.parents[1] / "apps/web/src/features/data-learning"
CONTRACT = json.loads((HERE / "dataset_contract.json").read_text(encoding="utf-8"))
LABELS = {"fruits": "الفواكه", "animals": "الحيوانات", "sports-balls": "الرياضة"}


def build_catalog(root, limit=None):
    root = Path(root).resolve()
    data = (root / CONTRACT["manifests"]["dataset"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != CONTRACT["dataset_manifest_sha256"]:
        raise ValueError("Dataset manifest does not match the pinned T05 version")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    if len(rows) != CONTRACT["total_images"] or len({r["asset_id"] for r in rows}) != len(rows):
        raise ValueError("Invalid dataset inventory")

    # The immutable dataset manifest preserves its original identity. Rights
    # are authoritatively resolved through the separately generated license
    # manifest, which maps the source-published license to every selected asset.
    licensing_path = root / CONTRACT["manifests"]["licensing"]
    licensing_rows = list(csv.DictReader(licensing_path.open(encoding="utf-8", newline="")))
    licensing_by_id = {row["asset_id"]: row for row in licensing_rows}
    if len(licensing_by_id) != len(rows) or set(licensing_by_id) != {row["asset_id"] for row in rows}:
        raise ValueError("Licensing manifest does not cover the exact T05 inventory")
    for row in rows:
        license_row = licensing_by_id[row["asset_id"]]
        source_policy = CONTRACT["sources"][row["source_dataset"]]
        for field in ("source_license", "license_url", "attribution", "license_obligations"):
            if not license_row.get(field) or license_row[field] != source_policy[field]:
                raise ValueError(f"Invalid T05 license metadata: {field}")
        if license_row["source_dataset"] != row["source_dataset"] or license_row["source_repository"] != row["source_repository"]:
            raise ValueError("Licensing source repository mismatch")
        if license_row["usage_rights_status"] != "SOURCE_LICENSE_DECLARED" or license_row["approved_for_classroom_use"].lower() != "true":
            raise ValueError("T05 source-license policy is not resolved")
        row.update(license_row)
    if Counter(r["split"] for r in rows) != CONTRACT["split_counts"]:
        raise ValueError("Invalid split counts")
    if Counter(r["class_name"] for r in rows) != CONTRACT["class_counts"]:
        raise ValueError("Invalid class counts")
    groups = []
    for category, classes in CONTRACT["categories"].items():
        subset = [r for r in rows if r["category_id"] == category]
        samples = []
        train_count = 0
        for label in classes:
            train = sorted((r for r in subset if r["class_name"] == label and r["split"] == "train"), key=lambda r: r["asset_id"])
            train_count += len(train)
            for row in train if limit is None else train[:limit]:
                asset = row["asset_id"]
                path = f"data/splits/train/{label}/{asset}.jpg"
                if (not re.fullmatch(r"[0-9a-f]{24}", asset) or row["prepared_image_path"] != path
                    or row["dataset_id"] != CONTRACT["dataset_id"] or row["dataset_version"] != CONTRACT["dataset_version"]
                    or row["usage_rights_status"] != "SOURCE_LICENSE_DECLARED" or row["approved_for_classroom_use"].lower() != "true"):
                    raise ValueError("Invalid training asset record")
                samples.append({"asset_id": asset, "label": label, "label_ar": row["label_ar"], "split": "train",
                    "image_path": path, "source_dataset": row["source_dataset"], "source_repository": row["source_repository"],
                    "sha256": row["sha256"], "source_license": row["source_license"], "license_url": row["license_url"],
                    "attribution": row["attribution"], "license_obligations": row["license_obligations"],
                    "usage_rights_status": "SOURCE_LICENSE_DECLARED", "approved_for_classroom_use": True})
        groups.append({"id": category, "label": LABELS[category], "image_count": len(subset), "train_count": train_count, "samples": samples})
    if sum(g["train_count"] for g in groups) != CONTRACT["split_counts"]["train"]:
        raise ValueError("Invalid training category counts")
    return {"dataset_id": CONTRACT["dataset_id"], "version": CONTRACT["dataset_version"], "status": "candidate",
        "classroom_release_ready": False, "description": "Source-license terms are declared per asset; full product rollout remains gated on integration and deployment acceptance.",
        "manifest_sha256": CONTRACT["dataset_manifest_sha256"], "catalog_mode": "full" if limit is None else "preview",
        "totals": {"images": CONTRACT["total_images"], **CONTRACT["split_counts"]}, "categories": groups}


def serve(root, port):
    root = Path(root).resolve()
    catalog = build_catalog(root)
    assets = {"/" + s["image_path"]: s for c in catalog["categories"] for s in c["samples"]}
    static = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
        "/dataset-library.css": ("dataset-library.css", "text/css"),
        "/dataset-library.js": ("dataset-library.js", "text/javascript"),
        "/catalog-model.js": ("catalog-model.js", "text/javascript")}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            try:
                if path == "/catalog.json":
                    payload = json.dumps(catalog, ensure_ascii=False).encode("utf-8")
                    content_type = "application/json"
                elif path in static:
                    filename, content_type = static[path]
                    payload = (FEATURE / filename).read_bytes()
                elif path in assets:
                    asset = assets[path]
                    image = (root / asset["image_path"]).resolve()
                    if not image.is_relative_to(root):
                        self.send_error(403)
                        return
                    payload = image.read_bytes()
                    if hashlib.sha256(payload).hexdigest() != asset["sha256"]:
                        self.send_error(409, "Image checksum mismatch")
                        return
                    content_type = "image/jpeg"
                else:
                    self.send_error(404)
                    return
            except OSError:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type + ("; charset=utf-8" if content_type != "image/jpeg" else ""))
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Candidate training-only demo: http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--catalog-out", type=Path, help="Write full catalog and exit instead of serving")
    parser.add_argument("--preview-per-class", type=int, default=None)
    args = parser.parse_args()
    if args.preview_per_class is not None and args.preview_per_class < 1:
        parser.error("--preview-per-class must be positive")
    if args.catalog_out:
        args.catalog_out.write_text(json.dumps(build_catalog(args.dataset_root, args.preview_per_class), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        serve(args.dataset_root, args.port)
