"""
Temporal PXL-2000 'tape' look.

The original ``CassetteTape.write_frame`` treats every frame independently. Video needs
state: frame-transfer lag, slow AGC pumping, tape dropouts. This is an aesthetic emulation
inspired by the PXL-2000, not a measurement-accurate model of its FM-on-cassette channel.
"""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

from .settings import HeritageSettings


class HeritageLook:
    def __init__(self, settings: HeritageSettings, seed: Optional[int] = None):
        self.s = settings
        self._seed = seed
        self.reset()

    def reset(self) -> None:
        self._rng = np.random.default_rng(self._seed)
        self._lag_state: Optional[np.ndarray] = None
        self._agc_gain = 1.0

    # ------------------------------------------------------------------
    def to_tape(self, rgb: np.ndarray) -> np.ndarray:
        """(H, W, 3) uint8 developed frame -> (native_h, native_w) uint8 tape frame."""
        s = self.s
        nw, nh = s.native_width, s.native_height
        gray = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]).astype(np.float32)
        gray /= 255.0
        if gray.shape != (nh, nw):
            gray = _crop_to_aspect(gray, nw / nh)
            gray = cv2.resize(gray, (nw, nh), interpolation=cv2.INTER_AREA)

        # Frame-transfer lag (previous frame bleeds into this one)
        if self._lag_state is None:
            self._lag_state = gray.copy()
        else:
            self._lag_state = s.lag * self._lag_state + (1.0 - s.lag) * gray
        g = self._lag_state.copy()

        # AGC: slow, imperfect gain tracking toward mid-grey (this is the 'pumping')
        mean = max(float(g.mean()), 1e-3)
        desired = float(np.clip(0.45 / mean, 0.6, 2.0))
        self._agc_gain += s.agc_strength * 0.12 * (desired - self._agc_gain)
        g *= self._agc_gain

        # Contrast crush
        g = np.clip((g - s.black) / (s.white - s.black), 0.0, 1.0)

        # Tape artefacts
        rng = self._rng
        if s.line_jitter > 0:
            g += rng.normal(0.0, s.line_jitter, size=(nh, 1)).astype(np.float32)
        if s.streak_rate > 0:
            rows = np.nonzero(rng.random(nh) < s.streak_rate)[0]
            for r in rows:
                x0 = int(rng.integers(0, nw))
                ln = int(rng.integers(nw // 8, nw // 2))
                g[r, x0:x0 + ln] += float(rng.choice([-0.25, 0.25]))
        n_drop = int(rng.poisson(s.dropout_rate * nw * nh))
        for _ in range(n_drop):
            r = int(rng.integers(0, nh))
            x0 = int(rng.integers(0, nw))
            ln = int(rng.integers(2, max(3, nw // 8)))
            g[r, x0:x0 + ln] = float(rng.choice([0.0, 1.0]))

        # Quantise to the tape's coarse grey scale
        levels = s.gray_levels
        g = np.round(np.clip(g, 0.0, 1.0) * (levels - 1)) / (levels - 1)
        return (g * 255.0 + 0.5).astype(np.uint8)

    def render(self, tape: np.ndarray, out_w: int, out_h: int) -> np.ndarray:
        """Tape frame -> (out_h, out_w, 3) uint8 'viewed on a monitor' frame."""
        big = cv2.resize(tape, (out_w, out_h), interpolation=cv2.INTER_NEAREST)
        if self.s.soften > 0:
            big = cv2.GaussianBlur(big, (0, 0), self.s.soften)
        return cv2.cvtColor(big, cv2.COLOR_GRAY2RGB)


def _crop_to_aspect(img: np.ndarray, aspect: float) -> np.ndarray:
    h, w = img.shape[:2]
    if abs(w / h - aspect) < 1e-3:
        return img
    if w / h > aspect:
        nw = int(round(h * aspect))
        x0 = (w - nw) // 2
        return img[:, x0:x0 + nw]
    nh = int(round(w / aspect))
    y0 = (h - nh) // 2
    return img[y0:y0 + nh]
