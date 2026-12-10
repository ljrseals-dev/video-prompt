"""
Optics models: professional aspheric broadcast lens + dichroic prism.
Inspired by the simple aspheric + IR filter of the original PXL-2000.
"""

from __future__ import annotations

import numpy as np
from dataclasses import dataclass
from typing import Tuple


@dataclass
class BroadcastLens:
    """
    Simplified professional broadcast zoom lens with aspheric characteristics.
    Models transmission, vignetting, and a mild aperture effect.
    """

    focal_length_mm: float = 18.0
    aperture_f: float = 2.8
    transmission: float = 0.92          # overall light transmission
    vignette_strength: float = 0.35     # 0 = none, 1 = strong
    center_boost: float = 1.05          # mild central brightening (aspheric)

    def aperture_factor(self, aperture_f: float | None = None) -> float:
        """Relative light at a given f-number (1.0 at the lens's widest, f/2.8)."""
        f = self.aperture_f if aperture_f is None else aperture_f
        return float((2.8 / max(f, 1.0)) ** 2 * 0.5 + 0.5)

    def center_factor(self, aperture_f: float | None = None) -> float:
        """Total light factor at the optical centre (no vignetting)."""
        return float(self.transmission * self.center_boost * self.aperture_factor(aperture_f))

    def factor_map(self, h: int, w: int) -> np.ndarray:
        """(H, W) float32 multiplicative light map (transmission * vignette * boost * aperture).

        Cached: the map only depends on the lens parameters and frame size, so for
        video it is computed once rather than once per frame.
        """
        key = (h, w, self.transmission, self.vignette_strength, self.center_boost, self.aperture_f)
        cached = getattr(self, "_fmap_cache", None)
        if cached is not None and cached[0] == key:
            return cached[1]

        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
        # Normalized radial distance
        r = np.sqrt(((x - cx) / max(cx, 1e-6)) ** 2 + ((y - cy) / max(cy, 1e-6)) ** 2)
        r = np.clip(r, 0.0, 1.5)

        # Soft vignette (cos^4-ish approximation)
        vignette = np.clip(1.0 - self.vignette_strength * (r ** 2), 0.15, 1.0)
        # Mild central boost (aspheric feel)
        boost = 1.0 + (self.center_boost - 1.0) * np.exp(-3.0 * r ** 2)

        factor = (self.transmission * vignette * boost * self.aperture_factor()).astype(np.float32)
        object.__setattr__(self, "_fmap_cache", (key, factor))
        return factor

    def apply(self, scene: np.ndarray) -> np.ndarray:
        """
        Apply lens effects to a scene radiance image (H, W) or (H, W, 3).

        Returns attenuated / vignetted image of same shape.
        """
        h, w = scene.shape[:2]
        factor = self.factor_map(h, w)
        if scene.dtype != np.float32 and scene.dtype != np.float64:
            scene = scene.astype(np.float32)
        factor = factor.astype(scene.dtype, copy=False)
        if scene.ndim == 3:
            return scene * factor[..., None]
        return scene * factor


@dataclass
class DichroicPrism:
    """
    Ideal dichroic prism that splits incoming light into R, G, B paths.
    In a real 3CCD camera this is a precision optical block.
    """

    # Relative transmission per channel (can be tuned)
    t_r: float = 0.95
    t_g: float = 0.97
    t_b: float = 0.93

    def split(self, photons: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Split a grayscale or RGB photon image into three color channels.

        If input is (H, W) it is treated as broadband and split equally
        (then scaled by channel transmission).
        If input is (H, W, 3) the channels are taken directly and scaled.
        """
        if photons.ndim == 2:
            base = photons / 3.0
            r = base * self.t_r
            g = base * self.t_g
            b = base * self.t_b
        else:
            r = photons[..., 0] * self.t_r
            g = photons[..., 1] * self.t_g
            b = photons[..., 2] * self.t_b
        return r, g, b
