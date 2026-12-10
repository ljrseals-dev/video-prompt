"""Studio configuration – everything comes from environment variables (STUDIO_*)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def _opt(name: str) -> Optional[str]:
    v = os.environ.get(name)
    return v if v else None


@dataclass
class StudioConfig:
    # --- offline posture (default: fail closed) ---
    offline: bool = True
    # --- locations ---
    home: Path = Path("studio_data")           # jobs + outputs
    models_dir: Path = Path("models")
    # --- video model ---
    backend: Optional[str] = None              # procedural | diffusers   (required for `serve`)
    video_model: Optional[str] = None          # dir name under models_dir, or absolute path
    video_profile: str = "generic"             # built-in profile name or JSON path
    video_dtype: str = "bfloat16"
    video_device: str = "cuda"
    video_offload: str = "none"                # none | model | sequential
    # --- planner LLM ---
    planner: str = "rules"                     # rules | llama_cpp | ollama
    llm_model: Optional[str] = None            # .gguf under models_dir, or an Ollama tag
    llm_gpu_layers: int = 0
    llm_ctx: int = 4096
    ollama_host: str = "http://127.0.0.1:11434"
    allow_remote_llm: bool = False
    # --- service ---
    max_seconds: float = 120.0
    max_shots: int = 24
    default_preset: str = "broadcast"
    api_key: Optional[str] = None
    keep_hours: float = 72.0          # finished jobs older than this are deleted
    max_queued: int = 20              # further submissions get HTTP 429
    min_free_gb: float = 2.0          # refuse new jobs (HTTP 507) below this much free disk
    log_json: bool = False

    @classmethod
    def from_env(cls) -> "StudioConfig":
        e = os.environ.get
        return cls(
            offline=_bool("STUDIO_OFFLINE", True),
            home=Path(e("STUDIO_HOME", "studio_data")),
            models_dir=Path(e("STUDIO_MODELS_DIR", "models")),
            backend=_opt("STUDIO_BACKEND"),
            video_model=_opt("STUDIO_VIDEO_MODEL"),
            video_profile=e("STUDIO_VIDEO_PROFILE", "generic"),
            video_dtype=e("STUDIO_VIDEO_DTYPE", "bfloat16"),
            video_device=e("STUDIO_VIDEO_DEVICE", "cuda"),
            video_offload=e("STUDIO_VIDEO_OFFLOAD", "none"),
            planner=e("STUDIO_PLANNER", "rules"),
            llm_model=_opt("STUDIO_LLM_MODEL"),
            llm_gpu_layers=int(e("STUDIO_LLM_GPU_LAYERS", "0")),
            llm_ctx=int(e("STUDIO_LLM_CTX", "4096")),
            ollama_host=e("STUDIO_OLLAMA_HOST", "http://127.0.0.1:11434"),
            allow_remote_llm=_bool("STUDIO_ALLOW_REMOTE_LLM", False),
            max_seconds=float(e("STUDIO_MAX_SECONDS", "120")),
            max_shots=int(e("STUDIO_MAX_SHOTS", "24")),
            default_preset=e("STUDIO_DEFAULT_PRESET", "broadcast"),
            api_key=_opt("STUDIO_API_KEY"),
            keep_hours=float(e("STUDIO_KEEP_HOURS", "72")),
            max_queued=int(e("STUDIO_MAX_QUEUED", "20")),
            min_free_gb=float(e("STUDIO_MIN_FREE_GB", "2")),
            log_json=_bool("STUDIO_LOG_JSON", False),
        )

    def resolve_model_path(self, name: str) -> Path:
        p = Path(name)
        return p if p.is_absolute() else self.models_dir / p
