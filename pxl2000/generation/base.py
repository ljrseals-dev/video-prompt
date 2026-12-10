"""The contract between a video generator and the camera."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Iterable, Optional, Tuple

import numpy as np

from ..video.settings import ASPECTS


@dataclass
class GenRequest:
    prompt: str
    width: int
    height: int
    duration_s: float
    negative_prompt: str = ""
    seed: int = 0


@dataclass
class GenClip:
    """What a backend returns. ``frames`` may be a lazy iterator of (H, W, 3) uint8 RGB."""
    frames: Iterable[np.ndarray]
    fps: float
    audio: Optional[np.ndarray] = None      # mono/stereo float, optional
    audio_rate: Optional[int] = None


class VideoBackend(ABC):
    """Anything that can turn a prompt into frames. Implement this to plug in your own model."""

    name: str = "backend"
    max_shot_s: float = 5.0

    @abstractmethod
    def native_size(self, aspect: str) -> Tuple[int, int]:
        """(width, height) the model should be asked for, for a given aspect ratio."""

    @abstractmethod
    def generate(self, req: GenRequest) -> GenClip: ...

    def ready(self) -> Tuple[bool, str]:
        """Cheap readiness probe (no model load): can this backend serve requests?"""
        return True, "ok"

    def close(self) -> None:
        """Free GPU/CPU memory."""

    def info(self) -> dict:
        return {"name": self.name, "max_shot_s": self.max_shot_s}


def nearest_aspect_size(sizes: dict, aspect: str) -> Tuple[int, int]:
    """Pick the supported size whose aspect ratio is closest to the requested one."""
    if aspect in sizes:
        return tuple(sizes[aspect])
    target = ASPECTS[aspect]
    return tuple(min(sizes.values(), key=lambda wh: abs(wh[0] / wh[1] - target)))
