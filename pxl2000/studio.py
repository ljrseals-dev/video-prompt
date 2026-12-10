"""
Studio – prompt in, camera-shot video out.

    prompt -> Planner (LLM or rules) -> ShotPlan
           -> for each shot: VideoBackend.generate()  -> VideoCamera -> Recorder (mp4)
"""

from __future__ import annotations

import json
import logging
import random
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from . import __version__
from .config import StudioConfig
from .generation.base import GenRequest, VideoBackend
from .generation.file_backend import VideoFileBackend
from .planning.planner import (FallbackPlanner, LlamaCppPlanner, OllamaPlanner, Planner,
                               RuleBasedPlanner, infer_duration_s)
from .planning.schema import PlanRequest, ShotPlan
from .planning.lexicon import DualLexicon
from .video.camera import VideoCamera
from .video.recorder import Cancelled, Recorder, RecordingResult
from .video.settings import CameraSettings, get_preset

log = logging.getLogger(__name__)
ProgressFn = Callable[[dict], None]


@dataclass
class RenderResult:
    recording: RecordingResult
    sidecar: Path
    plan: ShotPlan
    timings: dict


def make_backend(cfg: StudioConfig) -> VideoBackend:
    name = cfg.backend
    if name == "procedural":
        from .generation.procedural import ProceduralBackend
        return ProceduralBackend()
    if name == "diffusers":
        from .generation.diffusers_backend import DiffusersBackend
        from .generation.profiles import load_profile
        if not cfg.video_model:
            raise ValueError("STUDIO_VIDEO_MODEL is required for the diffusers backend")
        return DiffusersBackend(
            cfg.resolve_model_path(cfg.video_model), load_profile(cfg.video_profile),
            dtype=cfg.video_dtype, device=cfg.video_device, offload=cfg.video_offload)
    raise ValueError(f"STUDIO_BACKEND must be 'procedural' or 'diffusers' (got {name!r})")


def make_planner(cfg: StudioConfig) -> Planner:
    if cfg.planner == "rules":
        return RuleBasedPlanner()
    if cfg.planner == "llama_cpp":
        if not cfg.llm_model:
            raise ValueError("STUDIO_LLM_MODEL (a .gguf file) is required for planner=llama_cpp")
        return FallbackPlanner(LlamaCppPlanner(
            cfg.resolve_model_path(cfg.llm_model), n_ctx=cfg.llm_ctx,
            n_gpu_layers=cfg.llm_gpu_layers))
    if cfg.planner == "ollama":
        if not cfg.llm_model:
            raise ValueError("STUDIO_LLM_MODEL (an Ollama model tag) is required for planner=ollama")
        return FallbackPlanner(OllamaPlanner(
            cfg.llm_model, cfg.ollama_host, allow_remote=cfg.allow_remote_llm))
    raise ValueError(f"STUDIO_PLANNER must be rules | llama_cpp | ollama (got {cfg.planner!r})")


class Studio:
    def __init__(self, backend: VideoBackend, planner: Optional[Planner] = None,
                 cfg: Optional[StudioConfig] = None):
        self.backend = backend
        self.planner = planner or RuleBasedPlanner()
        self.cfg = cfg or StudioConfig()
        self.lexicon = DualLexicon.from_env()
        self._gpu = threading.Lock()   # one generation at a time per process

    @classmethod
    def from_config(cls, cfg: StudioConfig) -> "Studio":
        return cls(make_backend(cfg), make_planner(cfg), cfg)

    # ------------------------------------------------------------------ planning
    def plan(self, prompt: str, *, duration_s: Optional[float] = None,
             preset: Optional[str] = None, aspect: Optional[str] = None,
             seed: Optional[int] = None) -> ShotPlan:
        req = PlanRequest(
            prompt=prompt, duration_s=(duration_s if duration_s is not None else infer_duration_s(prompt)),\n            preset=preset or None, aspect=aspect,
            seed=seed, max_shot_s=self.backend.max_shot_s, max_total_s=self.cfg.max_seconds,
            max_shots=self.cfg.max_shots,
            lexicon_context=self.lexicon.context_for_prompt(prompt))
        try:
            return self.planner.plan(req)
        finally:
            self.planner.close()       # free the LLM before the video model needs the memory

    # ------------------------------------------------------------------ rendering
    def render(self, plan: ShotPlan, out_dir: Path, name: str = "clip", *,
               progress: Optional[ProgressFn] = None,
               cancel: Optional[threading.Event] = None) -> RenderResult:
        t0 = time.time()
        seed = plan.seed if plan.seed is not None else random.randrange(2**31)
        plan = plan.model_copy(update={"seed": seed})
        settings = get_preset(plan.preset).with_aspect(plan.aspect)
        out_dir = Path(out_dir)

        cam = VideoCamera(settings, seed=seed)
        rec = Recorder(cam, out_dir, name)
        gen_time = 0.0
        emit = progress or (lambda _e: None)
        try:
            with self._gpu:
                for i, shot in enumerate(plan.shots):
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    cam.set_exposure(light_level=shot.light_level, aperture_f=shot.aperture_f)
                    w, h = self.backend.native_size(plan.aspect)
                    emit({"stage": "generating", "shot": i + 1, "shots": len(plan.shots)})
                    tg = time.time()
                    clip = self.backend.generate(GenRequest(
                        prompt=shot.prompt, negative_prompt=plan.negative_prompt,
                        width=w, height=h, duration_s=shot.duration_s, seed=seed + i))
                    gen_time += time.time() - tg
                    emit({"stage": "shooting", "shot": i + 1, "shots": len(plan.shots)})
                    rec.add_shot(clip.frames, clip.fps, audio=clip.audio,
                                 audio_rate=clip.audio_rate, cancel=cancel,
                                 on_frame=lambda n, i=i: emit(
                                     {"stage": "shooting", "shot": i + 1,
                                      "shots": len(plan.shots), "frames": n}))
            emit({"stage": "encoding"})
            result = rec.finish()
        except BaseException:
            rec.abort()
            raise

        timings = {"total_s": round(time.time() - t0, 2), "generate_s": round(gen_time, 2)}
        sidecar = out_dir / f"{name}_shot.json"
        sidecar.write_text(json.dumps({
            "pxl2000_version": __version__,
            "plan": plan.model_dump(),
            "camera": settings.model_dump(),
            "backend": self.backend.info(),
            "output": {"frames": result.frames, "duration_s": round(result.duration_s, 3),
                       "audio": result.has_audio},
            "timings": timings,
        }, indent=2))
        return RenderResult(result, sidecar, plan, timings)

    def close(self) -> None:
        self.planner.close()
        self.backend.close()


def shoot_video_file(path: Path, out_dir: Path, settings: CameraSettings, *,
                     light_level: Optional[float] = None, aperture_f: Optional[float] = None,
                     name: Optional[str] = None, seed: Optional[int] = None) -> RecordingResult:
    """Run an existing video through the camera (no generation, no planner)."""
    backend = VideoFileBackend(path)
    cam = VideoCamera(settings, seed=seed)
    cam.set_exposure(light_level=light_level, aperture_f=aperture_f)
    rec = Recorder(cam, out_dir, name or Path(path).stem)
    try:
        clip = backend.generate()
        rec.add_shot(clip.frames, clip.fps, audio=clip.audio, audio_rate=clip.audio_rate)
        return rec.finish()
    except BaseException:
        rec.abort()
        raise
