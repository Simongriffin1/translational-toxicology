"""Object storage port and local filesystem implementation (immutable writes)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from hss_scientific.ingest.security import assert_safe_relative_key, content_hash_bytes


@dataclass(frozen=True, slots=True)
class StoredObject:
    key: str
    content_hash: str
    size_bytes: int
    content_type: str | None


class ObjectStoragePort(Protocol):
    def put_bytes(
        self,
        key: str,
        data: bytes,
        *,
        content_type: str | None = None,
        overwrite: bool = False,
    ) -> StoredObject:
        """Store bytes under key. Immutable by default (overwrite=False)."""

    def get_bytes(self, key: str) -> bytes:
        """Read bytes for key."""

    def exists(self, key: str) -> bool:
        """Return whether key exists."""

    def soft_delete(self, key: str) -> None:
        """Mark object deleted without removing bytes immediately (retention hooks)."""


class LocalFilesystemStorage:
    """Development/test storage rooted at a configured directory."""

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root).resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        self._deleted_index = self._root / ".deleted.json"
        if not self._deleted_index.exists():
            self._deleted_index.write_text("{}", encoding="utf-8")

    def _resolve(self, key: str) -> Path:
        assert_safe_relative_key(key)
        path = (self._root / key).resolve()
        if not str(path).startswith(str(self._root)):
            raise ValueError("resolved path escapes storage root")
        return path

    def put_bytes(
        self,
        key: str,
        data: bytes,
        *,
        content_type: str | None = None,
        overwrite: bool = False,
    ) -> StoredObject:
        path = self._resolve(key)
        if path.exists() and not overwrite:
            raise FileExistsError(f"immutable storage refuses overwrite for key={key}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        digest = content_hash_bytes(data)
        meta_path = path.with_suffix(path.suffix + ".meta.json")
        meta_path.write_text(
            json.dumps(
                {"content_hash": digest, "content_type": content_type, "size_bytes": len(data)}
            ),
            encoding="utf-8",
        )
        return StoredObject(
            key=key,
            content_hash=digest,
            size_bytes=len(data),
            content_type=content_type,
        )

    def get_bytes(self, key: str) -> bytes:
        if self._is_soft_deleted(key):
            raise FileNotFoundError(f"object soft-deleted: {key}")
        path = self._resolve(key)
        return path.read_bytes()

    def exists(self, key: str) -> bool:
        if self._is_soft_deleted(key):
            return False
        return self._resolve(key).exists()

    def soft_delete(self, key: str) -> None:
        assert_safe_relative_key(key)
        index = self._load_deleted()
        index[key] = True
        self._deleted_index.write_text(json.dumps(index), encoding="utf-8")

    def _load_deleted(self) -> dict[str, bool]:
        raw: object = json.loads(self._deleted_index.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {}
        return {str(k): bool(v) for k, v in raw.items()}

    def _is_soft_deleted(self, key: str) -> bool:
        return bool(self._load_deleted().get(key))


class S3CompatibleStorage:
    """Interface stub for production S3-compatible backends.

    Construction validates configuration shape; operations raise until wired.
    """

    def __init__(
        self,
        *,
        bucket: str,
        endpoint_url: str | None = None,
        region: str | None = None,
    ) -> None:
        if not bucket:
            raise ValueError("S3 bucket is required")
        self.bucket = bucket
        self.endpoint_url = endpoint_url
        self.region = region

    def put_bytes(
        self,
        key: str,
        data: bytes,
        *,
        content_type: str | None = None,
        overwrite: bool = False,
    ) -> StoredObject:
        assert_safe_relative_key(key)
        raise NotImplementedError(
            "S3CompatibleStorage.put_bytes is not implemented in MVP; use filesystem backend"
        )

    def get_bytes(self, key: str) -> bytes:
        assert_safe_relative_key(key)
        raise NotImplementedError("S3CompatibleStorage.get_bytes is not implemented in MVP")

    def exists(self, key: str) -> bool:
        assert_safe_relative_key(key)
        raise NotImplementedError("S3CompatibleStorage.exists is not implemented in MVP")

    def soft_delete(self, key: str) -> None:
        assert_safe_relative_key(key)
        raise NotImplementedError("S3CompatibleStorage.soft_delete is not implemented in MVP")
