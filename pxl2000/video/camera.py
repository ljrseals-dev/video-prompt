"""
VideoCamera – the PXL-2000 → 3CCD broadcast camera, as a *stage* in a video pipeline.

A generative video model hands over display-referred RGB frames. The camera treats each
frame as the scene it is looking at and shoots it:

    generated frame (sRGB)
      -> fit to sensor, decode to linear light
      -> scale to photons (light level, shutter)
      -> BroadcastLens (vignette, aperture)  -> DichroicPrism  -> 3CCD (noise, QE, full well)
      -> auto-gain + per-channel white balance ("develop")
      -> sRGB encode  ->  [clean look]  or  [PXL-2000 heritage look]

Unlike ``FullBroadcastCamera.shoot`` (stills), exposure is *fixed by physics* – never
normalised per frame – so the picture cannot flicker.
"""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np
from scipy.signal import resample_poly
from math import gcd

from ..audio.microphone import Microphone
from ..optics.lens_prism import BroadcastLens, DichroicPrism
from ..sensor.ccd import ThreeCCD
from . import color
from .heritage import HeritageLook, _crop_to_aspect
from .settings import CameraSettings


class VideoCamera:
    # Fraction of full well that a white (1.0) pixel fills at nominal exposure.
    REF_FILL = 0.85

    def __init__(self, settings: CameraSettings, seed: Optional[int] = None):
        s = self.settings = settings
        seed = s.seed if seed is None else seed
        sw, sh = s.sensor_size

        self.lens = BroadcastLens(aperture_f=s.aperture_f, vignette_strength=s.vignette)
        self.prism = DichroicPrism()
        self.sensor = ThreeCCD(width=sw, height=sh, exposure_s=s.shutter, seed=seed)
        self.mic = Microphone(seed=None if seed is None else seed + 7)

        need_tape = s.look == "heritage" or s.record_cassette
        self.heritage = HeritageLook(s.heritage, seed=seed) if need_tape else None

        # --- calibration: choose the photon budget so nominal white fills REF_FILL -----
        chans = self.sensor.channels
        t = (self.prism.t_r, self.prism.t_g, self.prism.t_b)
        eff = [ch.quantum_efficiency * tc for ch, tc in zip(chans, t)]  # per-channel throughput
        g_eff = eff[1]
        centre_nominal = self.lens.center_factor(2.8)
        self._white_photons = self.REF_FILL * chans[1].full_well / (g_eff * centre_nominal)
        # white balance: equalise channel response to neutral input
        self._wb = np.array([g_eff / e for e in eff], dtype=np.float32)
        self._max_dn = float((1 << chans[1].bit_depth) - 1)

        self._light = s.light_level
        self.set_exposure()

    # ------------------------------------------------------------------ exposure
    def set_exposure(self, light_level: Optional[float] = None,
                     aperture_f: Optional[float] = None) -> None:
        """Change scene light / aperture between shots (the sensor's fixed pattern persists)."""
        s = self.settings
        if light_level is not None:
            self._light = float(np.clip(light_level, 0.005, 1.0))
        if aperture_f is not None:
            self.lens.aperture_f = float(np.clip(aperture_f, 2.8, 16.0))

        shutter_rel = s.shutter / (0.5 / s.fps)             # vs. a 180° shutter
        # light reaching the sensor, relative to nominal (aperture is applied by the lens)
        self.exposure_rel = self._light * shutter_rel * self.lens.aperture_factor()
        self._photon_scale = self._white_photons * self._light * shutter_rel

        ev = 2.0 ** s.ev_comp
        if s.auto_gain:
            # AE: restore brightness with gain, up to the cap. Noise gets amplified too.
            gain = float(np.clip(ev / self.exposure_rel, 0.25, s.max_gain))
        else:
            gain = ev
        self.gain = gain
        self.sensor.set_gain(gain)
        for ch in self.sensor.channels:
            ch.exposure_s = s.shutter

    # ------------------------------------------------------------------ video
    def _fit(self, frame: np.ndarray, w: int, h: int) -> np.ndarray:
        fh, fw = frame.shape[:2]
        if (fh, fw) == (h, w):
            return frame
        mode = self.settings.fit
        if mode == "crop":
            frame = _crop_to_aspect(frame, w / h)
        elif mode == "letterbox":
            scale = min(w / fw, h / fh)
            nw, nh = max(1, round(fw * scale)), max(1, round(fh * scale))
            small = cv2.resize(frame, (nw, nh), interpolation=_interp(fw, nw))
            out = np.zeros((h, w, 3), np.uint8)
            y0, x0 = (h - nh) // 2, (w - nw) // 2
            out[y0:y0 + nh, x0:x0 + nw] = small
            return out
        return cv2.resize(frame, (w, h), interpolation=_interp(frame.shape[1], w))

    def expose(self, frame: np.ndarray) -> np.ndarray:
        """Shoot one frame. (H, W, 3) uint8 in -> (sensor_h, sensor_w, 3) uint8 developed out."""
        sw, sh = self.settings.sensor_size
        if frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("expected an (H, W, 3) uint8 RGB frame")
        fitted = self._fit(frame, sw, sh)

        photons = color.decode(fitted)
        photons *= np.float32(self._photon_scale)
        through = self.lens.apply(photons)
        pr, pg, pb = self.prism.split(through)
        r, g, b = self.sensor.capture(pr, pg, pb)

        lin = np.stack([r, g, b], axis=-1)
        lin *= (self._wb / np.float32(self._max_dn * self.REF_FILL))
        return color.encode(lin)

    def process(self, frame: np.ndarray) -> np.ndarray:
        """Full path for one frame -> master RGB frame at the output size."""
        s = self.settings
        dev = self.expose(frame)
        if s.look == "heritage":
            tape = self.heritage.to_tape(dev)
            return self.heritage.render(tape, s.width, s.height)
        if dev.shape[:2] != (s.height, s.width):
            dev = cv2.resize(dev, (s.width, s.height), interpolation=cv2.INTER_LANCZOS4)
        return dev

    def tape_frame(self, master: np.ndarray) -> np.ndarray:
        """Derive the 120x90 cassette frame from a developed master frame."""
        return self.heritage.to_tape(master)

    def reset(self) -> None:
        if self.heritage is not None:
            self.heritage.reset()

    # ------------------------------------------------------------------ audio
    def record_audio(self, duration_s: float, signal: Optional[np.ndarray] = None,
                     signal_rate: Optional[int] = None) -> np.ndarray:
        """Mic capture for one shot (raw, un-filtered; the recorder filters the whole clip)."""
        if signal is not None and signal_rate and signal_rate != self.mic.sample_rate:
            sig = np.asarray(signal, dtype=np.float64)
            g = gcd(int(signal_rate), self.mic.sample_rate)
            signal = resample_poly(sig, self.mic.sample_rate // g, int(signal_rate) // g, axis=0)
        return self.mic.capture(duration_s, signal=signal)


def _interp(src: int, dst: int) -> int:
    return cv2.INTER_AREA if dst < src else cv2.INTER_CUBIC
