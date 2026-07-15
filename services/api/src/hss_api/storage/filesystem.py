"""Local filesystem storage for immutable artifacts."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class StoredObject:
    storage_key: str
    content_hash: str
    size_bytes: int


class LocalFilesystemStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def put_bytes(self, *, relative_key: str, data: bytes) -> StoredObject:
        content_hash = hashlib.sha256(data).hexdigest()
        # Content-addressed prefix + relative key for readability.
        storage_key = f"{content_hash[:2]}/{content_hash}/{relative_key}"
        path = self.root / storage_key
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(data)
        return StoredObject(
            storage_key=storage_key, content_hash=content_hash, size_bytes=len(data)
        )

    def put_json(self, *, relative_key: str, payload: Any) -> StoredObject:
        data = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode(
            "utf-8"
        )
        return self.put_bytes(relative_key=relative_key, data=data)

    def get_bytes(self, storage_key: str) -> bytes:
        path = self.root / storage_key
        if not path.is_file():
            raise FileNotFoundError(storage_key)
        return path.read_bytes()

    def get_json(self, storage_key: str) -> Any:
        return json.loads(self.get_bytes(storage_key).decode("utf-8"))
