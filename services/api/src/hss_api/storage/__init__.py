"""Object storage factory from API settings."""

from __future__ import annotations

from functools import lru_cache

from hss_scientific.ingest.storage import (
    LocalFilesystemStorage,
    ObjectStoragePort,
    S3CompatibleStorage,
)

from hss_api.config import Settings, get_settings


def build_object_storage(settings: Settings | None = None) -> ObjectStoragePort:
    cfg = settings or get_settings()
    if cfg.storage_backend == "filesystem":
        return LocalFilesystemStorage(cfg.storage_local_path)
    if cfg.storage_backend == "s3":
        # Endpoint/bucket via env can be added later; expose typed stub now.
        return S3CompatibleStorage(bucket="hss-artifacts")
    raise ValueError(f"Unsupported storage backend: {cfg.storage_backend}")


@lru_cache
def get_object_storage() -> ObjectStoragePort:
    return build_object_storage()


def clear_object_storage_cache() -> None:
    get_object_storage.cache_clear()
