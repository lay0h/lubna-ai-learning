"""Private Supabase Storage transport and the T05/T07 artifact store."""

from __future__ import annotations

import hashlib
import json
import os
import re
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import UUID

from app.services.cv_dataset import (
    DATASET_ID,
    DATASET_VERSION,
    DatasetContractError,
    DatasetRegistry,
)

DATASET_PREFIX = f"datasets/{DATASET_ID}/{DATASET_VERSION}"
MODEL_PREFIX = "training-models"
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_MODEL_BYTES = 6 * 1024 * 1024
MAX_MANIFEST_BYTES = 16 * 1024 * 1024
MAX_CONTRACT_BYTES = 256 * 1024
HTTP_TIMEOUT_SECONDS = 15


MANIFEST_LIMITS = {
    "manifests/dataset_manifest.csv": MAX_MANIFEST_BYTES,
    "manifests/licensing_manifest.csv": MAX_MANIFEST_BYTES,
    "manifests/dataset_contract.json": MAX_CONTRACT_BYTES,
}


class CloudCVStorageError(DatasetContractError):
    def __init__(self, status: int | None = None):
        super().__init__("Private CV storage is unavailable or returned invalid data.")
        self.status = status


class PrivateStorageError(RuntimeError):
    def __init__(self, status: int | None = None):
        super().__init__("Private storage is unavailable or returned invalid data.")
        self.status = status


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _atomic_write(target: Path, payload: bytes) -> None:
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = None
    try:
        with NamedTemporaryFile(dir=target.parent, delete=False) as temp:
            path = Path(temp.name)
            temp.write(payload)
        os.replace(path, target)
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def read_model_artifact(model_dir: Path, run_id: UUID, digest: str) -> bytes:
    root = model_dir.resolve()
    expected = root / str(run_id) / "classifier.joblib"
    if expected.resolve() != expected or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise CloudCVStorageError()
    try:
        with expected.open("rb") as artifact:
            payload = artifact.read(MAX_MODEL_BYTES + 1)
    except OSError:
        raise CloudCVStorageError() from None
    if (
        not payload
        or len(payload) > MAX_MODEL_BYTES
        or hashlib.sha256(payload).hexdigest() != digest
    ):
        raise CloudCVStorageError()
    return payload


class PrivateSupabaseStorage:
    """Use a dedicated ordinary Supabase Auth user subject to Storage RLS."""

    error_type = PrivateStorageError

    def __init__(
        self,
        project_url: str,
        publishable_key: str,
        email: str,
        password: str,
        bucket: str,
    ) -> None:
        origin = project_url.rstrip("/")
        if not re.fullmatch(r"https://[a-z0-9]+\.supabase\.co", origin):
            raise ValueError("Use the Supabase project HTTPS origin.")
        if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", publishable_key):
            raise ValueError("Private storage requires a Supabase publishable key.")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", bucket):
            raise ValueError("Invalid private storage bucket name.")
        self._origin = origin
        self._project_key = publishable_key
        self._login = json.dumps({"email": email, "password": password}).encode()
        self._bucket = bucket
        self._token: str | None = None
        self._refresh_token: str | None = None
        self._refresh_at = 0.0
        self._token_lock = Lock()
        self._opener = build_opener(ProxyHandler({}), _NoRedirect())

    def _request(
        self,
        method: str,
        route: str,
        *,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
        limit: int,
    ) -> bytes:
        req = Request(
            self._origin + route,
            data=content,
            headers={"apikey": self._project_key, **(headers or {})},
            method=method,
        )
        try:
            with self._opener.open(req, timeout=HTTP_TIMEOUT_SECONDS) as response:
                data = response.read(limit + 1)
        except HTTPError as exc:
            status = exc.code
            exc.close()
            raise self.error_type(status) from None
        except (OSError, HTTPException):
            raise self.error_type() from None
        if len(data) > limit:
            raise self.error_type()
        return data

    def _access_token(self, rejected: str | None = None) -> str:
        with self._token_lock:
            if (
                self._token
                and self._token != rejected
                and monotonic() < self._refresh_at
            ):
                return self._token
            grant, body = "password", self._login
            if self._refresh_token:
                grant = "refresh_token"
                body = json.dumps({"refresh_token": self._refresh_token}).encode()
            try:
                response = self._auth_grant(grant, body)
            except self.error_type as exc:
                if grant != "refresh_token" or exc.status not in {400, 401}:
                    raise
                self._token = self._refresh_token = None
                response = self._auth_grant("password", self._login)
            try:
                session = json.loads(response)
                token = session["access_token"]
                refresh_token = session["refresh_token"]
                expires = session["expires_in"]
                if (
                    not isinstance(token, str)
                    or not re.fullmatch(r"[A-Za-z0-9_.-]+", token)
                    or not isinstance(refresh_token, str)
                    or not refresh_token
                    or type(expires) is not int
                    or expires < 1
                ):
                    raise ValueError()
            except (KeyError, TypeError, ValueError):
                raise self.error_type() from None
            self._token = token
            self._refresh_token = refresh_token
            self._refresh_at = monotonic() + expires - min(60, expires / 2)
            return token

    def _auth_grant(self, grant: str, body: bytes) -> bytes:
        return self._request(
            "POST",
            f"/auth/v1/token?grant_type={grant}",
            content=body,
            headers={"Content-Type": "application/json"},
            limit=16 * 1024,
        )

    def _object(
        self,
        method: str,
        key: str,
        *,
        content: bytes | None = None,
        media_type: str = "application/octet-stream",
        limit: int,
    ) -> bytes:
        if "\\" in key or any(part in {"", ".", ".."} for part in key.split("/")):
            raise self.error_type()
        base = "/storage/v1/object"
        if method == "GET":
            base += "/authenticated"
        route = f"{base}/{self._bucket}/{quote(key)}"
        headers = {"Cache-Control": "no-store"}
        if method == "POST":
            headers.update({"Content-Type": media_type, "x-upsert": "false"})
        return self._authorized_request(
            method, route, content=content, headers=headers, limit=limit
        )

    def _authorized_request(
        self,
        method: str,
        route: str,
        *,
        content: bytes | None = None,
        headers: dict[str, str],
        limit: int,
    ) -> bytes:
        token = self._access_token()
        try:
            return self._request(
                method,
                route,
                content=content,
                headers={**headers, "Authorization": f"Bearer {token}"},
                limit=limit,
            )
        except self.error_type as exc:
            if exc.status != 401:
                raise
        token = self._access_token(rejected=token)
        return self._request(
            method,
            route,
            content=content,
            headers={**headers, "Authorization": f"Bearer {token}"},
            limit=limit,
        )

    def verify_private_bucket(self) -> None:
        payload = self._authorized_request(
            "GET",
            f"/storage/v1/bucket/{self._bucket}",
            headers={"Cache-Control": "no-store"},
            limit=16 * 1024,
        )
        try:
            bucket = json.loads(payload)
        except ValueError:
            raise self.error_type() from None
        if (
            not isinstance(bucket, dict)
            or bucket.get("id") != self._bucket
            or bucket.get("public") is not False
        ):
            raise self.error_type()

    def read_private_object(self, key: str, *, limit: int) -> bytes:
        return self._object("GET", key, limit=limit)


class CloudCVStorage(PrivateSupabaseStorage):
    error_type = CloudCVStorageError

    def dataset_registry(self, cache_root: Path) -> DatasetRegistry:
        self.verify_private_bucket()
        cache_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with TemporaryDirectory(dir=cache_root) as temporary:
            staging = Path(temporary)
            for relative, limit in MANIFEST_LIMITS.items():
                data = self._object("GET", f"{DATASET_PREFIX}/{relative}", limit=limit)
                _atomic_write(staging / relative, data)
            validate_licensed_dataset(DatasetRegistry(staging))
            for relative in MANIFEST_LIMITS:
                target = cache_root / relative
                if not target.resolve().is_relative_to(cache_root.resolve()):
                    raise DatasetContractError("T05 cache path is outside its root.")
                _atomic_write(target, (staging / relative).read_bytes())
        return _CloudDatasetRegistry(cache_root, self)

    def cache_asset(self, relative: str, digest: str, target: Path) -> None:
        payload = self._object(
            "GET", f"{DATASET_PREFIX}/{relative}", limit=MAX_IMAGE_BYTES
        )
        if (
            not payload.startswith(b"\xff\xd8\xff")
            or hashlib.sha256(payload).hexdigest() != digest
        ):
            raise DatasetContractError("T05 prepared image checksum mismatch.")
        _atomic_write(target, payload)

    def publish_model(self, model_dir: Path, run_id: UUID, digest: str) -> str:
        payload = read_model_artifact(model_dir, run_id, digest)
        key = f"{MODEL_PREFIX}/{run_id}/{digest}.joblib"
        self._upload(key, payload, "application/octet-stream")
        return f"storage://{self._bucket}/{key}"

    def stage_dataset_object(
        self, relative: str, payload: bytes, media_type: str
    ) -> None:
        self._upload(f"{DATASET_PREFIX}/{relative}", payload, media_type)

    def _upload(self, key: str, payload: bytes, media_type: str) -> None:
        try:
            self._object(
                "POST", key, content=payload, media_type=media_type, limit=16 * 1024
            )
        except CloudCVStorageError as exc:
            if exc.status not in {400, 409}:
                raise
            # The first upload may have succeeded before a retry. Verify the existing object.
        stored = self._object("GET", key, limit=len(payload))
        if stored != payload:
            raise CloudCVStorageError()


def validate_licensed_dataset(registry: DatasetRegistry) -> None:
    if any(
        row["usage_rights_status"] != "SOURCE_LICENSE_DECLARED" for row in registry.rows
    ):
        raise DatasetContractError(
            "Hosted T05 requires the validated per-asset licensing manifest."
        )


class _CloudDatasetRegistry(DatasetRegistry):
    def __init__(self, root: Path, storage: CloudCVStorage) -> None:
        super().__init__(root)
        self._storage = storage

    def resolve_asset(self, record: dict[str, str]) -> Path:
        relative = self.asset_relative_path(record)
        target = (self.root / relative).resolve()
        if not target.is_relative_to(self.root):
            raise DatasetContractError("T05 cache path is outside its root.")
        if not target.is_file():
            self._storage.cache_asset(relative, record["sha256"], target)
        return super().resolve_asset(record)
