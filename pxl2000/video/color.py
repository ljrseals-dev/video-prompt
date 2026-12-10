"""sRGB <-> linear-light conversion via lookup tables (fast on full frames)."""

from __future__ import annotations

import numpy as np


def _srgb_to_linear(v: np.ndarray) -> np.ndarray:
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def _linear_to_srgb(v: np.ndarray) -> np.ndarray:
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.maximum(v, 0), 1 / 2.4) - 0.055)


_DECODE = _srgb_to_linear(np.arange(256, dtype=np.float64) / 255.0).astype(np.float32)

_ENC_N = 16384
_ENCODE = np.clip(
    np.round(_linear_to_srgb(np.arange(_ENC_N, dtype=np.float64) / (_ENC_N - 1)) * 255.0), 0, 255
).astype(np.uint8)


def decode(u8: np.ndarray) -> np.ndarray:
    """uint8 sRGB -> float32 linear light in [0, 1]."""
    return _DECODE[u8]


def encode(lin: np.ndarray) -> np.ndarray:
    """float32 linear light (any range, clipped to [0, 1]) -> uint8 sRGB."""
    idx = np.clip(lin * (_ENC_N - 1) + 0.5, 0, _ENC_N - 1).astype(np.uint16)
    return _ENCODE[idx]
