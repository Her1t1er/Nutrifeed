"""Object storage abstraction. Files are addressed by opaque keys; storage paths are never exposed by the API.

* ``LocalStorage`` - a private directory outside any web root (development, single-server deployments).
* ``S3Storage``    - any S3-compatible object store (production). Requires ``boto3`` (optional dependency).
"""

from __future__ import annotations

import os
import re
from abc import ABC, abstractmethod
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import NotFound, StorageError

_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/]{0,299}$")

# Top-level key prefixes keep data with different purposes and retention rules apart.
MEAL_IMAGES = "meal-images"
TRAINING_IMAGES = "training-consented"
DATASETS = "datasets"
TRAINING_JOBS = "training-jobs"


def validate_key(key: str) -> str:
    if not _KEY_RE.match(key) or ".." in key.split("/") or "//" in key:
        raise StorageError("Invalid storage key.")
    return key


class StorageBackend(ABC):
    @abstractmethod
    def save(self, key: str, data: bytes, content_type: str) -> None: ...

    @abstractmethod
    def read(self, key: str) -> bytes: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    def copy(self, src: str, dst: str, content_type: str) -> None:
        self.save(dst, self.read(src), content_type)


class LocalStorage(StorageBackend):
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.root / validate_key(key)).resolve()
        if self.root not in path.parents:
            raise StorageError("Invalid storage key.")
        return path

    def save(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, path)  # atomic on the same filesystem
        except OSError as exc:
            raise StorageError() from exc

    def read(self, key: str) -> bytes:
        path = self._path(key)
        if not path.is_file():
            raise NotFound("The file is no longer available.", code="FILE_NOT_FOUND")
        return path.read_bytes()

    def delete(self, key: str) -> None:
        path = self._path(key)
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            raise StorageError("The file could not be deleted.") from exc

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()


class S3Storage(StorageBackend):  # pragma: no cover - requires cloud credentials
    def __init__(self, bucket: str, prefix: str, region: str | None, endpoint_url: str | None):
        try:
            import boto3
        except ImportError as exc:
            raise RuntimeError("STORAGE_BACKEND=s3 requires the 'boto3' package") from exc
        self.bucket, self.prefix = bucket, prefix
        self.client = boto3.client("s3", region_name=region, endpoint_url=endpoint_url)

    def _k(self, key: str) -> str:
        return self.prefix + validate_key(key)

    def save(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self.client.put_object(Bucket=self.bucket, Key=self._k(key), Body=data, ContentType=content_type,
                                   ServerSideEncryption="AES256")
        except Exception as exc:
            raise StorageError() from exc

    def read(self, key: str) -> bytes:
        try:
            return self.client.get_object(Bucket=self.bucket, Key=self._k(key))["Body"].read()
        except self.client.exceptions.NoSuchKey as exc:
            raise NotFound("The file is no longer available.", code="FILE_NOT_FOUND") from exc

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=self._k(key))

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=self._k(key))
            return True
        except Exception:
            return False


@lru_cache
def get_storage() -> StorageBackend:
    settings = get_settings()
    if settings.storage_backend == "s3":
        if not settings.s3_bucket:
            raise RuntimeError("S3_BUCKET is required when STORAGE_BACKEND=s3")
        return S3Storage(settings.s3_bucket, settings.s3_prefix, settings.s3_region, settings.s3_endpoint_url)
    return LocalStorage(settings.storage_dir)
