"""Reproducibility metadata and local SHA-256 helpers."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass
class RenderManifest:
    schema_version: int
    prompt: str
    backend: str
    model_id: str
    model_revision: str
    seed: int | None = None
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    duration_s: float | None = None
    git_commit: str | None = None
    dependency_lock_sha256: str | None = None
    input_sha256: Dict[str, str] = field(default_factory=dict)
    output_sha256: Dict[str, str] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    settings: Dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if self.schema_version < 1 or not self.prompt.strip() or not self.backend.strip():
            raise ValueError("manifest requires schema version, prompt and backend")
        for digest in list(self.input_sha256.values()) + list(self.output_sha256.values()):
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest.lower()):
                raise ValueError("manifest file hashes must be SHA-256 hex digests")
        if self.fps is not None and self.fps <= 0:
            raise ValueError("fps must be positive")
        if self.duration_s is not None and self.duration_s <= 0:
            raise ValueError("duration_s must be positive")

    def to_json(self) -> str:
        self.validate()
        return json.dumps(asdict(self), indent=2, sort_keys=True)
