"""
Per-model-family generation profiles.

These are *starting points* written from published model cards and community guides, not
values verified against the weights in this repo's test environment (no GPU / no weights
here). Check them against the model you install, and override with a JSON file:

    STUDIO_VIDEO_PROFILE=/path/to/my_profile.json

JSON keys = the dataclass fields below.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Dict, Tuple


@dataclass
class ModelProfile:
    family: str
    fps: float
    sizes: Dict[str, Tuple[int, int]]          # aspect -> (width, height) the model supports
    frame_multiple: int = 1                    # num_frames must be k*multiple + offset
    frame_offset: int = 0
    max_frames: int = 121
    call_kwargs: dict = field(default_factory=dict)   # passed to the pipeline call
    notes: str = ""

    def num_frames(self, duration_s: float) -> int:
        want = max(1, round(duration_s * self.fps))
        k = max(1, round((want - self.frame_offset) / self.frame_multiple))
        n = k * self.frame_multiple + self.frame_offset
        while n > self.max_frames and k > 1:
            k -= 1
            n = k * self.frame_multiple + self.frame_offset
        return n

    @property
    def max_shot_s(self) -> float:
        return self.max_frames / self.fps


PROFILES: Dict[str, ModelProfile] = {
    "wan2.2-ti2v-5b": ModelProfile(
        family="wan", fps=24, frame_multiple=4, frame_offset=1, max_frames=121,
        sizes={"16:9": (1280, 704), "9:16": (704, 1280)},
        call_kwargs={"guidance_scale": 5.0, "num_inference_steps": 40},
        notes="Apache-2.0. ~5 s at 720p. Needs a diffusers-format checkpoint.",
    ),
    "wan2.1-480p": ModelProfile(
        family="wan", fps=16, frame_multiple=4, frame_offset=1, max_frames=81,
        sizes={"16:9": (832, 480), "9:16": (480, 832)},
        call_kwargs={"guidance_scale": 5.0, "num_inference_steps": 30},
    ),
    "ltx-video": ModelProfile(
        family="ltx", fps=24, frame_multiple=8, frame_offset=1, max_frames=161,
        sizes={"16:9": (768, 448), "4:3": (704, 512), "9:16": (448, 768), "1:1": (576, 576)},
        call_kwargs={"guidance_scale": 3.0, "num_inference_steps": 40},
        notes="Sizes must be multiples of 32. Frames must be 8k+1. Check the licence "
              "of the exact LTX release you install.",
    ),
    "cogvideox-5b": ModelProfile(
        family="cogvideox", fps=8, frame_multiple=1, frame_offset=0, max_frames=49,
        sizes={"16:9": (720, 480), "4:3": (720, 480), "9:16": (720, 480), "1:1": (720, 480)},
        call_kwargs={"guidance_scale": 6.0, "num_inference_steps": 50},
        notes="Generates 720x480 only; other aspects are cropped by the camera. 49 frames "
              "(~6 s at 8 fps) - the camera retimes to the output fps.",
    ),
    "generic": ModelProfile(
        family="generic", fps=24, frame_multiple=1, frame_offset=0, max_frames=97,
        sizes={"16:9": (768, 432), "4:3": (640, 480), "9:16": (432, 768), "1:1": (512, 512)},
    ),
}


def load_profile(name_or_path: str) -> ModelProfile:
    if name_or_path in PROFILES:
        return PROFILES[name_or_path]
    p = Path(name_or_path)
    if p.is_file():
        data = json.loads(p.read_text())
        allowed = {f.name for f in fields(ModelProfile)}
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"unknown profile keys {sorted(unknown)}; allowed: {sorted(allowed)}")
        data["sizes"] = {k: tuple(v) for k, v in data["sizes"].items()}
        return ModelProfile(**data)
    raise KeyError(f"unknown profile {name_or_path!r}; built-ins: {sorted(PROFILES)} "
                   f"or give a path to a JSON file")
