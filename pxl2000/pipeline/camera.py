"""
FullBroadcastCamera – ties lens → prism → 3CCD → mic → dual storage.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

import numpy as np

from pxl2000.sensor.ccd import ThreeCCD
from pxl2000.optics.lens_prism import BroadcastLens, DichroicPrism
from pxl2000.audio.microphone import Microphone
from pxl2000.storage.media import CassetteTape, MemoryCard


class FullBroadcastCamera:
    """
    Complete professional 3CCD broadcast system evolved from the PXL-2000.
    """

    def __init__(
        self,
        width: int = 1920,
        height: int = 1080,
        exposure_s: float = 1.0 / 30.0,
        sample_rate: int = 48_000,
    ):
        self.width = width
        self.height = height
        self.exposure_s = exposure_s

        self.lens = BroadcastLens()
        self.prism = DichroicPrism()
        self.sensor = ThreeCCD(width=width, height=height, exposure_s=exposure_s)
        self.mic = Microphone(sample_rate=sample_rate)
        self.cassette = CassetteTape()
        self.memory = MemoryCard()

    def _make_test_scene(self) -> np.ndarray:
        """Generate a simple colorful test pattern (photons)."""
        h, w = self.height, self.width
        y, x = np.mgrid[0:h, 0:w].astype(np.float64)
        # Gradient + some shapes
        r = 80 + 40 * np.sin(x / 80) + 30 * (y / h)
        g = 60 + 50 * np.cos(y / 60) + 20 * (x / w)
        b = 90 + 35 * np.sin((x + y) / 100)
        # Add a bright circle
        cy, cx = h // 3, w // 2
        mask = ((y - cy) ** 2 + (x - cx) ** 2) < (min(h, w) * 0.12) ** 2
        r[mask] += 60
        g[mask] += 40
        b[mask] += 20
        scene = np.stack([r, g, b], axis=-1)
        return np.clip(scene, 0, 255).astype(np.float64) * 8.0  # scale to photon-ish units

    def shoot(
        self,
        scene_photons: Optional[np.ndarray] = None,
        audio_signal: Optional[np.ndarray] = None,
        duration_s: Optional[float] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Full capture cycle.

        Returns
        -------
        rgb_dn : (H, W, 3) digital numbers from the 3CCD
        audio  : mono float32 audio
        """
        if scene_photons is None:
            scene_photons = self._make_test_scene()

        # 1. Lens
        through_lens = self.lens.apply(scene_photons)

        # 2. Prism split
        pr, pg, pb = self.prism.split(through_lens)

        # 3. 3CCD capture
        r_dn, g_dn, b_dn = self.sensor.capture(pr, pg, pb)
        rgb_dn = np.stack([r_dn, g_dn, b_dn], axis=-1)

        # 4. Audio
        if duration_s is None:
            duration_s = self.exposure_s
        audio = self.mic.capture(duration_s, signal=audio_signal)
        audio = self.mic.process_for_broadcast(audio)

        # 5. Dual storage
        # Normalize a preview 8-bit version for cassette path
        preview = rgb_dn.copy()
        pmin, pmax = preview.min(), preview.max()
        if pmax > pmin:
            preview = ((preview - pmin) / (pmax - pmin) * 255).astype(np.uint8)
        else:
            preview = np.zeros_like(preview, dtype=np.uint8)

        self.cassette.write_frame(preview, audio_chunk=audio)
        self.memory.write_frame(rgb_dn, audio_chunk=audio, extra_meta={
            "width": self.width,
            "height": self.height,
            "exposure_s": self.exposure_s,
        })

        return rgb_dn, audio

    def save_all(self, output_dir: str | Path) -> None:
        """Write both cassette and memory-card contents to disk."""
        output_dir = Path(output_dir)
        self.cassette.save(output_dir / "cassette")
        self.memory.save(output_dir / "memory_card")
        print(f"Saved cassette path → {output_dir / 'cassette'}")
        print(f"Saved memory card  → {output_dir / 'memory_card'}")
