"""
Shot planners: turn "make me a video of X" into a validated ShotPlan.

  RuleBasedPlanner  - no model, always available (also the fallback)
  LlamaCppPlanner   - GGUF model in-process via llama-cpp-python (fully offline)
  OllamaPlanner     - an Ollama server on this machine (loopback only unless allowed)
  FallbackPlanner   - tries a primary planner, falls back to rules on *any* failure

The LLM is only a convenience layer: the video model and camera work without it, and an LLM
that returns garbage cannot break a job (output is sanitised; failures fall back to rules).
"""

from __future__ import annotations

import ipaddress
import json
import logging
import math
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx

from .schema import DEFAULT_NEGATIVE, PlanRequest, ShotPlan, sanitize
from ..cinematography import direct_documentary_action, direct_sports_action
from ..photojournalism import direct_photojournalism_action
from ..camera_subjects import direct_camera_subject_action
from ..life_journey import direct_life_journey_action

log = logging.getLogger(__name__)

PLAN_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "preset": {"type": "string", "enum": ["broadcast", "broadcast_720p", "broadcast_dual", "pxl2000"]},
        "aspect": {"type": "string", "enum": ["16:9", "4:3", "9:16", "1:1"]},
        "negative_prompt": {"type": "string"},
        "shots": {
            "type": "array", "minItems": 1, "maxItems": 24,
            "items": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string"},
                    "duration_s": {"type": "number"},
                    "light_level": {"type": "number"},
                    "aperture_f": {"type": "number"},
                    "note": {"type": "string"},
                },
                "required": ["prompt", "duration_s"],
            },
        },
    },
    "required": ["shots"],
}

SYSTEM_PROMPT = """You are the shot planner for a video generation studio. Turn the user's idea \
into a JSON shot list for a text-to-video model and a virtual 3CCD broadcast camera.

Rules:
- Output ONLY one JSON object matching the schema. No commentary.
- Each shot "prompt" is ONE paragraph describing what the camera sees: subject, setting, action, \
lighting, camera framing/movement. Concrete and visual. No on-screen text, no dialogue.
- Keep shots consistent with each other (same subject descriptions) so they cut together.
- "duration_s": no longer than the supplied per-shot maximum. Use enough sequential shots to cover the requested total duration.\n- For longer videos, vary shot size and camera movement while keeping subject, setting, wardrobe, props, and time-of-day consistent. Do not restart the story in each shot.
- "light_level": 1.0 = bright studio/daylight, 0.3 = indoor evening, 0.05 = night / candle-lit. \
Lower values give a grainier, noisier camera image - use them only when the scene is dark.
- "aperture_f": 2.8 (default) to 8. Wider = brighter corners.
- "preset": "pxl2000" ONLY if the user asks for a retro / Pixelvision / toy-camera / 1980s look. \
Otherwise "broadcast".
- "aspect": 16:9 unless the user implies vertical (9:16) or square (1:1).
- For sports, preserve player identity, uniforms, equipment, playing-area geometry, ball or puck visibility, plausible biomechanics, and screen direction.
- Use sport-appropriate broadcast coverage: wide tactical master, sideline tracking, telephoto action detail, and stable finish. Avoid impossible camera paths and contradictory movement.
- Sports action must remain readable and non-graphic; do not invent scores, teams, or real match events."""


class Planner(ABC):
    @abstractmethod
    def plan(self, req: PlanRequest) -> ShotPlan: ...

    def close(self) -> None:
        """Release any model memory (the LLM must not sit on VRAM the video model needs)."""


def infer_duration_s(prompt: str) -> Optional[float]:
    """Infer a clip length only when the prompt explicitly asks for one.

    Explicit numeric lengths win; qualitative short/medium/long labels provide
    sensible defaults. Callers can always override this with duration_s.
    """
    seconds = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s)\b", prompt, re.I)
    if seconds:
        return float(seconds.group(1))
    minutes = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:minutes?|mins?)\b", prompt, re.I)
    if minutes:
        return float(minutes.group(1)) * 60.0
    hyphen_minutes = re.search(r"\b(\d+(?:\.\d+)?)-minute\b", prompt, re.I)
    if hyphen_minutes:
        return float(hyphen_minutes.group(1)) * 60.0
    if re.search(r"\bshort\s+(?:clip|video|film)\b", prompt, re.I):
        return 8.0
    if re.search(r"\bmedium\s+(?:clip|video|film)\b", prompt, re.I):
        return 30.0
    if re.search(r"\blong\s+(?:clip|video|film)\b", prompt, re.I):
        return 90.0
    return None


# ---------------------------------------------------------------------------- rules
_DARK = ("night", "dark", "candle", "moonlit", "dim", "midnight", "cave", "campfire", "lantern")
_RETRO = ("pixelvision", "pxl", "toy camera", "kiddiecorder", "fisher-price", "fisher price",
          "lo-fi", "lofi", "retro camcorder", "1987", "80s home video", "1980s")
_VERT = ("vertical", "9:16", "tiktok", "reel", "story format", "portrait orientation")
_SQUARE = ("square", "1:1")


class RuleBasedPlanner(Planner):
    def plan(self, req: PlanRequest) -> ShotPlan:
        text = req.prompt.lower()
        light = 0.12 if any(k in text for k in _DARK) else 1.0
        preset = req.preset or ("pxl2000" if any(k in text for k in _RETRO) else "broadcast")
        aspect = req.aspect or ("9:16" if any(k in text for k in _VERT)
                                else "1:1" if any(k in text for k in _SQUARE) else "16:9")
        capacity = min(req.max_total_s, req.max_shots * req.max_shot_s)
        total = min(req.duration_s or min(5.0, req.max_shot_s), capacity)
        n = min(req.max_shots, max(1, math.ceil(total / req.max_shot_s)))
        each = total / n
        beats = [
            "Continue the same moment from a medium camera distance; preserve all established visual details.",
            "Move to a close view of the same subject and ongoing action; preserve continuity.",
            "Finish with a wider view that resolves the same action and maintains the established setting.",
        ]
        raw = {
            "title": req.prompt[:60], "preset": preset, "aspect": aspect,
            "negative_prompt": DEFAULT_NEGATIVE,
            "shots": [{"prompt": direct_life_journey_action(direct_camera_subject_action(direct_photojournalism_action(direct_documentary_action(direct_sports_action(req.prompt if i == 0 else req.prompt + ". " + beats[(i - 1) % len(beats)], i), i), i), i), i),
                       "duration_s": each, "light_level": light,
                       "note": "rule-based continuity beat" if i else "rule-based opening shot"}
                      for i in range(n)],
        }
        return sanitize(raw, req)


# ---------------------------------------------------------------------------- LLMs
def _user_message(req: PlanRequest) -> str:
    bits = [f"Idea: {req.prompt}"]
    if req.duration_s:
        bits.append(f"Target total length: {req.duration_s:g} seconds.")
    bits.append(f"Maximum {req.max_shot_s:g} seconds per shot, at most {req.max_shots} shots.")
    if req.lexicon_context:
        bits.append("LEXICAL DISAMBIGUATION REFERENCES (choose the sense that best fits the idea; these are separate source records, not interchangeable definitions):\n" + req.lexicon_context)
    if req.preset:
        bits.append(f'Use preset "{req.preset}".')
    if req.aspect:
        bits.append(f"Aspect ratio {req.aspect}.")
    return "\n".join(bits)


class LlamaCppPlanner(Planner):
    """Local GGUF model through llama-cpp-python, JSON-schema constrained.

    CPU by default (n_gpu_layers=0) so the LLM never competes with the video model for VRAM;
    the model is dropped after each plan unless ``keep_loaded``.
    """

    def __init__(self, model_path: str | Path, *, n_ctx: int = 4096, n_gpu_layers: int = 0,
                 n_threads: Optional[int] = None, keep_loaded: bool = False, llm=None):
        self.model_path = Path(model_path)
        self.n_ctx, self.n_gpu_layers, self.n_threads = n_ctx, n_gpu_layers, n_threads
        self.keep_loaded = keep_loaded
        self._llm = llm

    def _load(self):
        if self._llm is None:
            if not self.model_path.is_file():
                raise FileNotFoundError(f"LLM file not found: {self.model_path}")
            from llama_cpp import Llama
            self._llm = Llama(model_path=str(self.model_path), n_ctx=self.n_ctx,
                              n_gpu_layers=self.n_gpu_layers, n_threads=self.n_threads,
                              verbose=False)
        return self._llm

    def plan(self, req: PlanRequest) -> ShotPlan:
        try:
            llm = self._load()
            out = llm.create_chat_completion(
                messages=[{"role": "system", "content": SYSTEM_PROMPT},
                          {"role": "user", "content": _user_message(req)}],
                response_format={"type": "json_object", "schema": PLAN_JSON_SCHEMA},
                temperature=0.4, max_tokens=4000,
            )
            return sanitize(out["choices"][0]["message"]["content"], req)
        finally:
            if not self.keep_loaded:
                self.close()

    def close(self) -> None:
        self._llm = None
        import gc
        gc.collect()


def _is_loopback(host: str) -> bool:
    if host in ("localhost",):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class OllamaPlanner(Planner):
    def __init__(self, model: str, host: str = "http://127.0.0.1:11434", *,
                 allow_remote: bool = False, timeout_s: float = 180.0,
                 transport: Optional[httpx.BaseTransport] = None):
        u = urlparse(host)
        if not allow_remote and not _is_loopback(u.hostname or ""):
            raise ValueError(f"refusing non-loopback Ollama host {host!r} in offline mode "
                             "(set STUDIO_ALLOW_REMOTE_LLM=1 to override)")
        self.model, self.host = model, host.rstrip("/")
        self._timeout, self._transport = timeout_s, transport

    def plan(self, req: PlanRequest) -> ShotPlan:
        # client per call: close() is called after every plan to free memory, and a
        # long-lived client would be unusable afterwards
        with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
            resp = client.post(f"{self.host}/api/chat", json={
                "model": self.model, "stream": False,
                "format": PLAN_JSON_SCHEMA,
                "options": {"temperature": 0.4},
                "keep_alive": 0,                     # unload right away -> free VRAM
                "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                             {"role": "user", "content": _user_message(req)}],
            })
            resp.raise_for_status()
        return sanitize(resp.json()["message"]["content"], req)


class FallbackPlanner(Planner):
    def __init__(self, primary: Planner, fallback: Optional[Planner] = None):
        self.primary, self.fallback = primary, fallback or RuleBasedPlanner()
        self.last_error: Optional[str] = None

    def plan(self, req: PlanRequest) -> ShotPlan:
        self.last_error = None
        try:
            return self.primary.plan(req)
        except Exception as e:  # noqa: BLE001 - any LLM/runtime failure must not fail the job
            self.last_error = f"{type(e).__name__}: {e}"
            log.warning("LLM planner failed (%s); using rule-based plan", self.last_error)
            return self.fallback.plan(req)

    def close(self) -> None:
        self.primary.close()
