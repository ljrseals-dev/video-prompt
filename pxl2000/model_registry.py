"""Offline model capability manifests; registry never downloads model files."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class ModelCapabilities:
    tasks: List[str]
    max_frames: Optional[int] = None
    supported_resolutions: List[str] = field(default_factory=list)
    supports_seed: bool = False
    supports_image_conditioning: bool = False
    supports_audio: bool = False
    camera_control_modes: List[str] = field(default_factory=lambda: ["prompt_only"])


@dataclass
class ModelManifest:
    model_id: str
    family: str
    revision: str
    local_path: str
    license_id: str
    capabilities: ModelCapabilities
    checkpoint_sha256: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    def validate(self, require_local_files: bool = False) -> None:
        for name in (self.model_id, self.family, self.revision, self.local_path, self.license_id):
            if not name.strip():
                raise ValueError("model manifest identity and license fields are required")
        if self.capabilities.max_frames is not None and self.capabilities.max_frames < 1:
            raise ValueError("max_frames must be positive")
        for digest in self.checkpoint_sha256.values():
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest.lower()):
                raise ValueError("checkpoint hashes must be SHA-256 hex digests")
        if require_local_files and not Path(self.local_path).exists():
            raise FileNotFoundError(self.local_path)

    def verify_checkpoint_hashes(self) -> Dict[str, bool]:
        """Hash only explicitly listed files beneath local_path; never accesses network."""
        root = Path(self.local_path).resolve()
        results: Dict[str, bool] = {}
        for relative, expected in self.checkpoint_sha256.items():
            candidate = (root / relative).resolve()
            if root not in candidate.parents and candidate != root:
                raise ValueError("checkpoint path escapes model directory")
            if not candidate.is_file():
                results[relative] = False
                continue
            digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
            results[relative] = digest.lower() == expected.lower()
        return results

    def to_json(self) -> str:
        self.validate()
        return json.dumps(asdict(self), indent=2, sort_keys=True)


@dataclass
class ModelRegistry:
    manifests: Dict[str, ModelManifest] = field(default_factory=dict)

    def register(self, manifest: ModelManifest) -> None:
        manifest.validate()
        if manifest.model_id in self.manifests:
            raise ValueError("model_id already registered")
        self.manifests[manifest.model_id] = manifest

    def get(self, model_id: str) -> ModelManifest:
        return self.manifests[model_id]
