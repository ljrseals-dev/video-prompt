"""Test-pattern backend: lets the whole system run (and be tested) with no model installed."""

from __future__ import annotations

import colorsys
import hashlib
from typing import Iterator, Tuple

import cv2
import numpy as np

from .base import GenClip, GenRequest, VideoBackend

_SIZES = {"16:9": (640, 360), "4:3": (640, 480), "9:16": (360, 640), "1:1": (480, 480)}


class ProceduralBackend(VideoBackend):
    """Animated colour bars + moving shapes + a grey ramp, tinted by the prompt.

    NOT a generative model. It exists so the camera, encoder, planner and API can be run and
    tested end to end, and because colour bars / a grey ramp make exposure, noise and the
    heritage look easy to judge by eye.
    """

    name = "procedural"
    max_shot_s = 10.0
    FPS = 24.0

    def native_size(self, aspect: str) -> Tuple[int, int]:
        return _SIZES[aspect]

    def generate(self, req: GenRequest) -> GenClip:
        n = max(1, round(req.duration_s * self.FPS))
        return GenClip(frames=self._frames(req, n), fps=self.FPS)

    def _frames(self, req: GenRequest, n: int) -> Iterator[np.ndarray]:
        w, h = req.width, req.height
        digest = hashlib.sha1(f"{req.prompt}|{req.seed}".encode()).digest()
        hue = digest[0] / 255.0
        bg_a = np.array(colorsys.hsv_to_rgb(hue, 0.55, 0.55)) * 255
        bg_b = np.array(colorsys.hsv_to_rgb((hue + 0.35) % 1, 0.65, 0.85)) * 255
        grad = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
        base = (bg_a[None, None, :] * (1 - grad) + bg_b[None, None, :] * grad)
        base = np.repeat(base, h, axis=0).astype(np.float32)

        bars = [(255, 255, 255), (255, 255, 0), (0, 255, 255), (0, 255, 0),
                (255, 0, 255), (255, 0, 0), (0, 0, 255)]
        bar_h = h // 6
        label = req.prompt[:48].replace("\n", " ")

        for i in range(n):
            t = i / self.FPS
            img = base.copy()
            # colour bars along the top
            for k, c in enumerate(bars):
                x0, x1 = k * w // 7, (k + 1) * w // 7
                img[:bar_h, x0:x1] = c
            # grey ramp along the bottom (exposure / gamma check)
            ramp = np.linspace(0, 255, w, dtype=np.float32)[None, :, None]
            img[h - bar_h:] = ramp
            img = np.clip(img, 0, 255).astype(np.uint8)   # cv2 5 draws on uint8 only
            # moving shapes
            cx = int(w * (0.5 + 0.35 * np.sin(t * 1.7 + digest[1])))
            cy = int(h * (0.5 + 0.18 * np.cos(t * 2.3)))
            r = max(6, h // 9)
            cv2.circle(img, (cx, cy), r, (255, 236, 160), -1, cv2.LINE_AA)
            cv2.circle(img, (cx, cy), r, (20, 20, 20), 2, cv2.LINE_AA)
            ang = t * 1.2
            p0 = (w // 2, int(h * 0.55))
            p1 = (int(p0[0] + 0.28 * w * np.cos(ang)), int(p0[1] + 0.28 * w * np.sin(ang)))
            cv2.line(img, p0, p1, (15, 15, 15), 3, cv2.LINE_AA)
            cv2.putText(img, "TEST PATTERN: " + label, (8, bar_h + 22),
                        cv2.FONT_HERSHEY_SIMPLEX, max(0.4, w / 1100), (255, 255, 255), 1,
                        cv2.LINE_AA)
            yield img
