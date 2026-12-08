import hashlib
import json
from io import BytesIO
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from uuid import uuid4

import pytest
from test_cv_dataset import _registry

from app.services.cv_cloud_storage import (
    DATASET_PREFIX,
    CloudCVStorage,
    CloudCVStorageError,
)
from app.services.cv_dataset import DatasetContractError
from scripts.stage_cv_storage import stage_dataset

BUCKET = "private-vision"
ORIGIN = "https://synthetic.supabase.co"
IMAGE = b"\xff\xd8\xff" + b"synthetic image"


class MemoryStorage:
    def __init__(self):
        self.objects = {}
        self.downloads = []
        self.uploads = []
        self.grants = []
        self.bucket_checks = 0
        self.bucket_metadata = {"id": BUCKET, "public": False}
        self.expire_next_request = False
        self.refresh_error = None

    def open(self, request, *, timeout):
        url = urlsplit(request.full_url)
        assert url.netloc == urlsplit(ORIGIN).netloc
        assert request.get_header("Apikey") == "sb_publishable_example"
        assert timeout > 0
        if url.path == "/auth/v1/token":
            self.grants.append(url.query)
            if (
                self.refresh_error is not None
                and url.query == "grant_type=refresh_token"
            ):
                raise HTTPError(
                    request.full_url,
                    self.refresh_error,
                    "Refresh failed",
                    {},
                    BytesIO(),
                )
            return BytesIO(
                json.dumps(
                    {
                        "access_token": f"internal-token-{len(self.grants)}",
                        "refresh_token": "internal-refresh-token",
                        "expires_in": 3600,
                    }
                ).encode()
            )

        assert (
            request.get_header("Authorization")
            == f"Bearer internal-token-{len(self.grants)}"
        )
        if self.expire_next_request:
            self.expire_next_request = False
            raise HTTPError(request.full_url, 401, "Expired", {}, BytesIO())
        if url.path == f"/storage/v1/bucket/{BUCKET}":
            assert request.method == "GET"
            self.bucket_checks += 1
            return BytesIO(json.dumps(self.bucket_metadata).encode())
        if request.method == "GET":
            prefix = f"/storage/v1/object/authenticated/{BUCKET}/"
            assert url.path.startswith(prefix)
            key = unquote(url.path.removeprefix(prefix))
            self.downloads.append(key)
            if key not in self.objects:
                raise HTTPError(request.full_url, 404, "Missing", {}, BytesIO())
            return BytesIO(self.objects[key])

        assert request.method == "POST"
        assert request.get_header("X-upsert") == "false"
        prefix = f"/storage/v1/object/{BUCKET}/"
        assert url.path.startswith(prefix)
        key = unquote(url.path.removeprefix(prefix))
        self.uploads.append(key)
        if key in self.objects:
            raise HTTPError(request.full_url, 400, "Already exists", {}, BytesIO())
        self.objects[key] = request.data
        return BytesIO(b"{}")


@pytest.fixture
def provider(monkeypatch):
    remote = MemoryStorage()
    cloud = CloudCVStorage(
        ORIGIN, "sb_publishable_example", "worker@example.invalid", "synthetic", BUCKET
    )
    monkeypatch.setattr(cloud, "_opener", remote)
    return cloud, remote


def test_stages_only_verified_files_and_lazily_caches_images(
    tmp_path, monkeypatch, provider
):
    cloud, remote = provider
    registry, _, rows = _registry(
        tmp_path / "source", monkeypatch, image=IMAGE, licensed=True
    )
    assert stage_dataset(registry.root)[0] == len(rows)
    assert not remote.uploads
    assert remote.grants == []
    count, bytes_staged = stage_dataset(registry.root, cloud)
    assert count == len(rows)
    assert bytes_staged > count * len(IMAGE)
    assert len(remote.uploads) == count + 3
    assert remote.uploads[-1].endswith("/manifests/dataset_contract.json")
    assert not any("raw" in key for key in remote.uploads)

    remote.downloads.clear()
    remote.expire_next_request = True
    cache = cloud.dataset_registry(tmp_path / "cache")
    assert len(remote.downloads) == 3
    assert remote.bucket_checks == 2
    assert remote.grants == ["grant_type=password", "grant_type=refresh_token"]
    record = cache.by_id[rows[0]["asset_id"]]
    asset = cache.verify_asset(record)
    assert asset.read_bytes() == IMAGE
    assert remote.downloads[-1] == f"{DATASET_PREFIX}/{record['prepared_image_path']}"
    assert cache.verify_asset(record) == asset
    assert len(remote.downloads) == 4


@pytest.mark.parametrize(
    "metadata",
    [{"id": BUCKET, "public": True}, {"id": "wrong", "public": False}, {"id": BUCKET}],
)
def test_bucket_metadata_blocks_staging_and_runtime_object_access(
    tmp_path, monkeypatch, provider, metadata
):
    cloud, remote = provider
    remote.bucket_metadata = metadata
    registry, _, _ = _registry(
        tmp_path / "source", monkeypatch, image=IMAGE, licensed=True
    )
    with pytest.raises(CloudCVStorageError):
        stage_dataset(registry.root, cloud)
    cache = tmp_path / "cache"
    with pytest.raises(CloudCVStorageError):
        cloud.dataset_registry(cache)
    assert not remote.uploads and not remote.downloads
    assert not cache.exists()


def test_corrupt_object_is_never_published_to_cache(tmp_path, monkeypatch, provider):
    cloud, remote = provider
    registry, _, rows = _registry(
        tmp_path / "source", monkeypatch, image=IMAGE, licensed=True
    )
    stage_dataset(registry.root, cloud)
    record = rows[0]
    key = f"{DATASET_PREFIX}/{record['prepared_image_path']}"
    remote.objects[key] += b"corrupt"
    cache = cloud.dataset_registry(tmp_path / "cache")
    with pytest.raises(DatasetContractError, match="checksum mismatch"):
        cache.verify_asset(record)
    assert not (cache.root / record["prepared_image_path"]).exists()


def test_staging_validates_entire_workspace_before_first_upload(
    tmp_path, monkeypatch, provider
):
    cloud, remote = provider
    registry, _, rows = _registry(
        tmp_path / "source", monkeypatch, image=IMAGE, licensed=True
    )
    (registry.root / rows[-1]["prepared_image_path"]).write_bytes(b"bad image")
    with pytest.raises(DatasetContractError, match="does not match"):
        stage_dataset(registry.root, cloud)
    assert not remote.uploads


def test_staging_rejects_pinned_workspaces_without_license_coverage(
    tmp_path, monkeypatch, provider
):
    cloud, remote = provider
    registry, _, _ = _registry(tmp_path / "source", monkeypatch, image=IMAGE)
    with pytest.raises(DatasetContractError, match="licensing manifest"):
        stage_dataset(registry.root, cloud)
    assert not remote.uploads


@pytest.mark.parametrize("status,renew", [(400, True), (401, True), (503, False)])
def test_invalid_refresh_retries_with_password_once(provider, status, renew):
    cloud, remote = provider
    key = f"{DATASET_PREFIX}/manifests/dataset_contract.json"
    remote.objects[key] = b"{}"
    cloud._object("GET", key, limit=2)
    remote.expire_next_request = True
    remote.refresh_error = status
    if renew:
        assert cloud._object("GET", key, limit=2) == b"{}"
        assert remote.grants == [
            "grant_type=password",
            "grant_type=refresh_token",
            "grant_type=password",
        ]
    else:
        with pytest.raises(CloudCVStorageError):
            cloud._object("GET", key, limit=2)
        assert remote.grants == ["grant_type=password", "grant_type=refresh_token"]


def test_model_is_durable_non_overwriting_and_integrity_checked(tmp_path, provider):
    cloud, remote = provider
    run_id = uuid4()
    artifact = tmp_path / str(run_id) / "classifier.joblib"
    artifact.parent.mkdir()
    artifact.write_bytes(b"synthetic model")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    key = f"training-models/{run_id}/{digest}.joblib"
    reference = cloud.publish_model(tmp_path, run_id, digest)
    assert reference == f"storage://{BUCKET}/{key}"
    assert cloud.publish_model(tmp_path, run_id, digest) == reference
    assert remote.uploads == [key, key]
    assert remote.objects[key] == artifact.read_bytes()
    remote.objects[key] = b"replace attempt"
    with pytest.raises(CloudCVStorageError):
        cloud.publish_model(tmp_path, run_id, digest)


@pytest.mark.parametrize(
    "origin", ["http://synthetic.supabase.co", "https://synthetic.supabase.co.invalid"]
)
def test_rejects_non_supabase_or_cleartext_credential_targets(origin):
    with pytest.raises(ValueError, match="HTTPS origin"):
        CloudCVStorage(
            origin,
            "sb_publishable_example",
            "worker@example.invalid",
            "synthetic",
            BUCKET,
        )
