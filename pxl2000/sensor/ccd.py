"""
CCD sensor models evolved from the PXL-2000 frame-transfer CCD (120×90 @ 15 fps).

Video-readiness changes vs. the original stills-only version:
  * fixed-pattern noise (PRNU) is seeded from a *stable* hash of the channel name
    (the original used ``hash(name)``, which Python randomises per process, so the
    sensor's fixed pattern changed on every run);
  * temporal noise comes from a per-sensor ``numpy.random.Generator`` so clips are
    reproducible when a seed is given;
  * float32 throughout and a hybrid Poisson / Gaussian shot-noise model, which is
    ~10x faster at 1080p and statistically indistinguishable above ~30 electrons.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field
from typing import Optional, Tuple

import numpy as np


@dataclass
class CCDChannel:
    """Single modern CCD channel with realistic noise and response."""

    name: str  # "R", "G", or "B"
    width: int = 1920
    height: int = 1080
    quantum_efficiency: float = 0.55
    full_well: float = 20_000.0  # electrons
    read_noise: float = 3.5      # electrons rms
    dark_current: float = 0.5    # e-/pixel/s
    prnu: float = 0.015          # relative std
    gain: float = 1.0            # digital gain
    bit_depth: int = 12
    exposure_s: float = 1.0 / 30.0
    seed: Optional[int] = None   # temporal-noise seed (None = fresh entropy)
    # Below this many electrons shot noise is drawn from a true Poisson; above it
    # a Gaussian with variance = mean is used (identical in practice, much faster).
    poisson_threshold: float = 30.0

    # Internal fixed-pattern map and RNG
    _prnu_map: np.ndarray = field(init=False, repr=False)
    _rng: np.random.Generator = field(init=False, repr=False)

    def __post_init__(self):
        fp_rng = np.random.default_rng(zlib.crc32(self.name.encode("utf-8")))
        self._prnu_map = (
            1.0 + self.prnu * fp_rng.standard_normal((self.height, self.width), dtype=np.float32)
        ).astype(np.float32)
        self._rng = np.random.default_rng(self.seed)

    def capture(self, photons: np.ndarray) -> np.ndarray:
        """
        Convert incident photons → digital numbers.

        Parameters
        ----------
        photons : (H, W) array of mean photons per pixel

        Returns
        -------
        dn : (H, W) float32 array in [0, 2**bit_depth - 1]
        """
        if photons.shape != (self.height, self.width):
            raise ValueError(
                f"channel {self.name} is {self.width}x{self.height}, "
                f"got photon image of shape {photons.shape}"
            )
        rng = self._rng

        # Mean photo-electrons
        mean = photons.astype(np.float32, copy=True)
        mean *= np.float32(self.quantum_efficiency)
        mean *= self._prnu_map
        np.maximum(mean, 0.0, out=mean)

        # Shot noise: Gaussian (var = mean) where that is accurate ...
        electrons = mean + np.sqrt(mean) * rng.standard_normal(mean.shape, dtype=np.float32)
        # ... exact Poisson for the dim pixels where it is not
        dim = mean < self.poisson_threshold
        if dim.any():
            electrons[dim] = rng.poisson(mean[dim]).astype(np.float32)

        # Dark current
        dark = self.dark_current * self.exposure_s
        if dark > 0:
            electrons += rng.poisson(dark, size=electrons.shape).astype(np.float32)

        # Read noise
        if self.read_noise > 0:
            electrons += np.float32(self.read_noise) * rng.standard_normal(
                electrons.shape, dtype=np.float32
            )

        # Clip to full well
        np.clip(electrons, 0.0, self.full_well, out=electrons)

        # Convert to DN
        max_dn = (1 << self.bit_depth) - 1
        dn = electrons * np.float32(max_dn / self.full_well * self.gain)
        np.clip(dn, 0.0, max_dn, out=dn)
        return dn.astype(np.float32, copy=False)


@dataclass
class ThreeCCD:
    """True 3CCD system – independent R, G, B sensors."""

    width: int = 1920
    height: int = 1080
    exposure_s: float = 1.0 / 30.0
    seed: Optional[int] = None

    r: CCDChannel = field(init=False)
    g: CCDChannel = field(init=False)
    b: CCDChannel = field(init=False)

    def __post_init__(self):
        # Slightly different QE curves for realism
        def s(i: int) -> Optional[int]:
            return None if self.seed is None else self.seed + i

        self.r = CCDChannel("R", self.width, self.height, quantum_efficiency=0.48,
                            exposure_s=self.exposure_s, seed=s(0))
        self.g = CCDChannel("G", self.width, self.height, quantum_efficiency=0.62,
                            exposure_s=self.exposure_s, seed=s(1))
        self.b = CCDChannel("B", self.width, self.height, quantum_efficiency=0.45,
                            exposure_s=self.exposure_s, seed=s(2))

    @property
    def channels(self) -> Tuple[CCDChannel, CCDChannel, CCDChannel]:
        return self.r, self.g, self.b

    def set_gain(self, gain: float) -> None:
        for ch in self.channels:
            ch.gain = float(gain)

    def capture(self, photons_r: np.ndarray, photons_g: np.ndarray,
                photons_b: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Capture independent R, G, B frames."""
        return (
            self.r.capture(photons_r),
            self.g.capture(photons_g),
            self.b.capture(photons_b),
        )

    def capture_rgb(self, photons_rgb: np.ndarray) -> np.ndarray:
        """
        Convenience: input is (H, W, 3) photon image.
        Returns (H, W, 3) DN image.
        """
        r, g, b = self.capture(photons_rgb[..., 0], photons_rgb[..., 1], photons_rgb[..., 2])
        return np.stack([r, g, b], axis=-1)
