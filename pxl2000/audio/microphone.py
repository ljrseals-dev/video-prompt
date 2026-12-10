"""
Microphone model + simple broadcast audio processing.
Heritage of the built-in mic on the original PXL-2000.
"""

from __future__ import annotations

import numpy as np
from dataclasses import dataclass
from typing import Optional

from scipy.signal import lfilter


@dataclass
class Microphone:
    """Simple omnidirectional microphone model with level processing."""

    sensitivity: float = 1.0          # relative gain
    noise_floor: float = 0.002        # relative
    sample_rate: int = 48_000
    channels: int = 1                 # mono by default (PXL heritage)
    seed: Optional[int] = None        # reproducible hiss when set

    def __post_init__(self):
        self._rng = np.random.default_rng(self.seed)

    def capture(self, duration_s: float, signal: Optional[np.ndarray] = None) -> np.ndarray:
        """
        Capture audio for `duration_s` seconds.

        If `signal` is provided it is treated as the desired clean source
        (already at sample_rate). Otherwise a quiet room tone is generated.
        """
        n = int(duration_s * self.sample_rate)
        if signal is None:
            # Quiet room tone + a little hiss
            audio = self._rng.normal(0.0, self.noise_floor, size=n)
        else:
            signal = np.asarray(signal, dtype=np.float64)
            if signal.ndim == 2:          # the mic is mono: fold multichannel down
                signal = signal.mean(axis=1)
            # Pad / trim to match
            if len(signal) < n:
                pad = np.zeros(n - len(signal))
                signal = np.concatenate([signal, pad])
            else:
                signal = signal[:n]
            audio = signal * self.sensitivity
            audio += self._rng.normal(0.0, self.noise_floor, size=n)

        # Soft clip / broadcast-style limiting
        audio = np.tanh(audio * 1.2) * 0.95
        return audio.astype(np.float32)

    def process_for_broadcast(self, audio: np.ndarray) -> np.ndarray:
        """Light high-pass + gentle compression feel."""
        # 1-pole high-pass  y[i] = a*(y[i-1] + x[i] - x[i-1])  (vectorised; the
        # original per-sample Python loop was ~1000x slower on a full clip)
        alpha = 0.995
        y = lfilter([alpha, -alpha], [1.0, -alpha], audio.astype(np.float64))
        # Mild make-up gain
        peak = np.max(np.abs(y)) + 1e-8
        y = y * min(0.9 / peak, 3.0)
        return y.astype(np.float32)
