"""
Offline text-to-video through Hugging Face ``diffusers``.

Offline guarantees
  * the model is loaded from a *local directory* with ``local_files_only=True`` – never a hub id;
  * HF_HUB_OFFLINE / TRANSFORMERS_OFFLINE are set by ``pxl2000.offline.enforce_offline``.

The pipeline class is resolved from the checkpoint's own ``model_index.json``
(``DiffusionPipeline.from_pretrained``), so any diffusers-format text-to-video checkpoint
works as long as a ModelProfile describes its sizes / frame rules. Call arguments are
filtered against the pipeline's real signature, so a profile can list optional kwargs
without breaking models that don't take them.
"""

from __future__ import annotations

import inspect
import logging
from pathlib import Path
from typing import Any, Iterator, List, Optional, Tuple

import numpy as np

from .base import GenClip, GenRequest, VideoBackend, nearest_aspect_size
from .profiles import ModelProfile

log = logging.getLogger(__name__)


class DiffusersBackend(VideoBackend):
    name = "diffusers"

    def __init__(self, model_dir: str | Path, profile: ModelProfile, *,
                 dtype: str = "bfloat16", device: str = "cuda", offload: str = "none",
                 pipeline: Any = None):
        """``pipeline`` lets tests (or advanced users) inject an already-built pipeline."""
        self.model_dir = Path(model_dir)
        self.profile = profile
        self.dtype, self.device, self.offload = dtype, device, offload
        self._pipe = pipeline
        self.max_shot_s = profile.max_shot_s

    # -------------------------------------------------------------- loading
    def _load(self):
        if self._pipe is not None:
            return self._pipe
        if not self.model_dir.is_dir():
            raise FileNotFoundError(
                f"video model directory not found: {self.model_dir}\n"
                "Offline mode never downloads. Fetch the model on a connected machine with\n"
                "  pxl2000 models fetch --repo <hf-repo-id> --name <dir-name>\n"
                "then copy it into the models directory."
            )
        import torch
        from diffusers import DiffusionPipeline

        torch_dtype = {"bfloat16": torch.bfloat16, "float16": torch.float16,
                       "float32": torch.float32}[self.dtype]
        log.info("loading %s from %s", self.profile.family, self.model_dir)
        pipe = DiffusionPipeline.from_pretrained(
            str(self.model_dir), torch_dtype=torch_dtype, local_files_only=True)
        if self.offload == "sequential":
            pipe.enable_sequential_cpu_offload()
        elif self.offload == "model":
            pipe.enable_model_cpu_offload()
        else:
            pipe.to(self.device)
        vae = getattr(pipe, "vae", None)
        if vae is not None and hasattr(vae, "enable_tiling"):
            vae.enable_tiling()
        self._pipe = pipe
        return pipe

    # -------------------------------------------------------------- backend API
    def native_size(self, aspect: str) -> Tuple[int, int]:
        return nearest_aspect_size(self.profile.sizes, aspect)

    def generate(self, req: GenRequest) -> GenClip:
        pipe = self._load()
        p = self.profile
        kwargs = dict(
            prompt=req.prompt,
            negative_prompt=req.negative_prompt or None,
            width=req.width, height=req.height,
            num_frames=p.num_frames(req.duration_s),
            output_type="np",
            **p.call_kwargs,
        )
        generator = self._make_generator(req.seed)
        if generator is not None:
            kwargs["generator"] = generator
        kwargs = self._filter_kwargs(pipe, kwargs)

        out = pipe(**kwargs)
        frames = to_uint8_frames(out.frames[0] if hasattr(out, "frames") else out[0][0])
        audio = getattr(out, "audio", None)
        audio_rate = getattr(out, "audio_sample_rate", None) if audio is not None else None
        if audio is not None:
            audio = np.asarray(audio.detach().cpu() if hasattr(audio, "detach") else audio)
            audio = audio.astype(np.float32).squeeze()
            if audio_rate is None:
                audio, audio_rate = None, None   # can't use audio without its sample rate
        return GenClip(frames=iter(frames), fps=p.fps, audio=audio, audio_rate=audio_rate)

    def ready(self):
        if self._pipe is not None:
            return True, "loaded"
        ok = (self.model_dir / "model_index.json").is_file()
        return ok, ("model files present" if ok else f"no model_index.json in {self.model_dir}")

    def close(self) -> None:
        self._pipe = None
        try:
            import gc
            gc.collect()
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    def info(self) -> dict:
        return {"name": self.name, "model_dir": str(self.model_dir),
                "family": self.profile.family, "fps": self.profile.fps,
                "max_shot_s": self.max_shot_s, "dtype": self.dtype, "offload": self.offload}

    # -------------------------------------------------------------- helpers
    def _make_generator(self, seed: int):
        try:
            import torch
            return torch.Generator(device="cpu").manual_seed(int(seed))
        except Exception:
            return None

    @staticmethod
    def _filter_kwargs(pipe: Any, kwargs: dict) -> dict:
        try:
            params = inspect.signature(pipe.__call__).parameters
        except (TypeError, ValueError):
            return kwargs
        if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
            return kwargs
        dropped = [k for k in kwargs if k not in params]
        if dropped:
            log.warning("pipeline does not accept %s - dropping", dropped)
        return {k: v for k, v in kwargs.items() if k in params}


def to_uint8_frames(video: Any) -> List[np.ndarray]:
    """Normalise whatever a diffusers pipeline returns into a list of (H, W, 3) uint8 frames."""
    if hasattr(video, "detach"):                       # torch tensor
        video = video.detach().float().cpu().numpy()
    if isinstance(video, (list, tuple)):
        if video and hasattr(video[0], "convert"):     # list of PIL images
            return [np.asarray(im.convert("RGB"), dtype=np.uint8) for im in video]
        video = np.stack([np.asarray(v) for v in video])
    arr = np.asarray(video)
    if arr.ndim == 5:                                  # (B, T, H, W, C) -> first item
        arr = arr[0]
    if arr.ndim != 4:
        raise ValueError(f"unexpected video array shape {arr.shape}")
    if arr.shape[-1] != 3 and arr.shape[1] == 3:       # (T, C, H, W) -> (T, H, W, C)
        arr = np.transpose(arr, (0, 2, 3, 1))
    if arr.dtype != np.uint8:
        lo = float(arr.min())
        arr = (arr + 1.0) / 2.0 if lo < -0.01 else arr   # [-1, 1] -> [0, 1]
        arr = np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return [np.ascontiguousarray(f) for f in arr]
