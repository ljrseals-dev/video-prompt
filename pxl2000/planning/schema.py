"""Shot-plan schema + sanitiser. LLM output is never trusted: it is clamped and validated."""

from __future__ import annotations

import json
import math
import re
from typing import Any, List, Optional

from pydantic import BaseModel, Field

from ..video.settings import ASPECTS, PRESETS, Aspect

DEFAULT_NEGATIVE = ("blurry, low quality, jpeg artifacts, watermark, subtitles, text overlay, "
                    "distorted, deformed")


class Shot(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    duration_s: float = Field(4.0, gt=0.0, le=60.0)
    light_level: float = Field(1.0, ge=0.005, le=1.0)
    aperture_f: float = Field(2.8, ge=2.8, le=16.0)
    note: str = Field("", max_length=300)


class ShotPlan(BaseModel):
    title: str = Field("untitled", max_length=120)
    preset: str = "broadcast"
    aspect: Aspect = "16:9"
    negative_prompt: str = DEFAULT_NEGATIVE
    seed: Optional[int] = Field(None, ge=0, lt=2**31)
    shots: List[Shot] = Field(min_length=1, max_length=24)
    lexicon_context: Optional[str] = Field(None, max_length=12000)

    @property
    def total_duration_s(self) -> float:
        return sum(s.duration_s for s in self.shots)


class PlanRequest(BaseModel):
    """What the user asked for. Explicit fields always win over the planner's suggestions."""
    prompt: str = Field(min_length=1, max_length=2000)
    duration_s: Optional[float] = Field(None, gt=0)
    preset: Optional[str] = None
    aspect: Optional[Aspect] = None
    seed: Optional[int] = Field(None, ge=0, lt=2**31)
    # limits (set by the studio from config / backend)
    max_shot_s: float = 5.0
    max_total_s: float = 30.0
    max_shots: int = 24
    lexicon_context: Optional[str] = Field(None, max_length=12000)


def _num(v: Any, default: float) -> float:
    try:
        f = float(v)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def extract_json(text: str) -> dict:
    """Pull the first JSON object out of model output (handles ```json fences / chatter)."""
    text = text.strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b <= a:
        raise ValueError("no JSON object in model output")
    return json.loads(text[a:b + 1])


def sanitize(raw: Any, req: PlanRequest) -> ShotPlan:
    """Coerce arbitrary (LLM-produced) data into a valid ShotPlan within the request's limits."""
    if isinstance(raw, str):
        raw = extract_json(raw)
    if not isinstance(raw, dict):
        raise ValueError("plan must be a JSON object")

    shots_raw = raw.get("shots")
    if not isinstance(shots_raw, list) or not shots_raw:
        raise ValueError("plan has no shots")
    shots_raw = shots_raw[: req.max_shots]

    shots: List[Shot] = []
    for sr in shots_raw:
        if not isinstance(sr, dict) or not str(sr.get("prompt", "")).strip():
            continue
        shots.append(Shot(
            prompt=str(sr["prompt"]).strip()[:2000],
            duration_s=min(max(_num(sr.get("duration_s"), 4.0), 0.5), req.max_shot_s),
            light_level=min(max(_num(sr.get("light_level"), 1.0), 0.005), 1.0),
            aperture_f=min(max(_num(sr.get("aperture_f"), 2.8), 2.8), 16.0),
            note=str(sr.get("note", ""))[:300],
        ))
    if not shots:
        raise ValueError("plan has no usable shots")

    # Honour explicit duration by making the plan contain enough model-sized shots.
    capacity = min(req.max_total_s, req.max_shots * req.max_shot_s)
    target = min(req.duration_s if req.duration_s else sum(s.duration_s for s in shots),
                 capacity)
    target = max(0.5, target)
    if req.duration_s is not None:
        needed = max(
            math.ceil(target / req.max_shot_s),
            min(len(shots), max(1, math.floor(target / 2.0))),
        )
        needed = min(req.max_shots, max(1, needed))
        originals = list(shots)
        shots = shots[:needed]
        while len(shots) < needed:
            base = originals[(len(shots) - len(originals)) % len(originals)]
            shots.append(Shot(
                prompt=(base.prompt + " Continue the same action and visual continuity in the next shot.")[:2000],
                duration_s=target / needed, light_level=base.light_level,
                aperture_f=base.aperture_f, note="continued shot for requested duration"))
        for shot in shots:
            shot.duration_s = target / needed
    else:
        total = sum(s.duration_s for s in shots)
        if total > target and total > 0:
            scale = target / total
            for shot in shots:
                shot.duration_s = min(max(shot.duration_s * scale, 0.5), req.max_shot_s)

    preset = req.preset or raw.get("preset")
    if preset not in PRESETS:
        preset = "broadcast"
    aspect = req.aspect or raw.get("aspect")
    if aspect not in ASPECTS:
        aspect = "4:3" if preset == "pxl2000" else "16:9"
    if preset == "pxl2000":
        aspect = "4:3"

    neg = str(raw.get("negative_prompt") or DEFAULT_NEGATIVE)[:1000]
    return ShotPlan(
        title=str(raw.get("title") or req.prompt[:60])[:120],
        preset=preset, aspect=aspect, negative_prompt=neg, seed=req.seed, shots=shots,
        lexicon_context=req.lexicon_context,
    )
