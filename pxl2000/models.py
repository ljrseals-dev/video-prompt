"""
Model management for air-gapped deployments.

    connected machine :  pxl2000 models fetch --repo <hf-id> --name <dir>   (downloads)
                         pxl2000 models manifest                            (writes SHA-256 list)
    copy the models directory across (USB / internal mirror / rsync)
    offline machine   :  pxl2000 models verify                              (checks the list)

``fetch`` is the ONLY code path in this project that is allowed to use the network.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Dict, List, Tuple

MANIFEST = "MANIFEST.sha256.json"


def fetch(repo_id: str, models_dir: Path, name: str, revision: str | None = None,
          allow_patterns: List[str] | None = None) -> Path:
    try:
        from huggingface_hub import snapshot_download
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("pip install huggingface_hub  (on the connected machine)") from e
    dest = models_dir / name
    dest.mkdir(parents=True, exist_ok=True)
    snapshot_download(repo_id=repo_id, local_dir=str(dest), revision=revision,
                      allow_patterns=allow_patterns)
    return dest


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _files(models_dir: Path) -> List[Path]:
    return sorted(p for p in models_dir.rglob("*")
                  if p.is_file() and p.name != MANIFEST and ".cache" not in p.parts)


def write_manifest(models_dir: Path) -> Dict[str, dict]:
    entries = {str(p.relative_to(models_dir)): {"sha256": _sha256(p), "size": p.stat().st_size}
               for p in _files(models_dir)}
    (models_dir / MANIFEST).write_text(json.dumps(entries, indent=2, sort_keys=True))
    return entries


def verify_manifest(models_dir: Path) -> Tuple[List[str], List[str], List[str]]:
    """Returns (missing, corrupt, unlisted)."""
    mf = models_dir / MANIFEST
    if not mf.is_file():
        raise FileNotFoundError(f"{mf} not found - run `pxl2000 models manifest` on the source machine")
    entries = json.loads(mf.read_text())
    missing, corrupt = [], []
    for rel, meta in entries.items():
        p = models_dir / rel
        if not p.is_file():
            missing.append(rel)
        elif p.stat().st_size != meta["size"] or _sha256(p) != meta["sha256"]:
            corrupt.append(rel)
    on_disk = {str(p.relative_to(models_dir)) for p in _files(models_dir)}
    unlisted = sorted(on_disk - set(entries))
    return missing, corrupt, unlisted
