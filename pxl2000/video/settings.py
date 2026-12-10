"""Camera settings and presets for the video camera."""

from __future__ import annotations

from typing import Dict, Literal, Optional, Tuple

from pydantic import BaseModel, Field, field_validator, model_validator

Aspect = Literal["16:9", "4:3", "9:16", "1:1"]
ASPECTS: Dict[str, float] = {"16:9": 16 / 9, "4:3": 4 / 3, "9:16": 9 / 16, "1:1": 1.0}


class HeritageSettings(BaseModel):
    """The PXL-2000 'tape' look (aesthetic emulation, not a signal-accurate model)."""

    native_width: int = 120
    native_height: int = 90
    fps: float = 15.0
    gray_levels: int = Field(16, ge=2, le=256)
    lag: float = Field(0.35, ge=0.0, lt=1.0)         # frame-transfer smear / persistence
    black: float = Field(0.08, ge=0.0, lt=0.5)       # contrast crush
    white: float = Field(0.92, gt=0.5, le=1.0)
    agc_strength: float = Field(0.6, ge=0.0, le=1.0)  # auto gain control pumping
    line_jitter: float = Field(0.02, ge=0.0, le=0.2)  # per-row level wobble
    dropout_rate: float = Field(0.0008, ge=0.0, le=0.05)  # tape dropouts per pixel
    streak_rate: float = Field(0.01, ge=0.0, le=0.5)      # share of rows with a smear
    soften: float = Field(0.6, ge=0.0, le=3.0)        # blur (px) applied after upscaling


class CameraSettings(BaseModel):
    preset: str = "broadcast"
    look: Literal["clean", "heritage"] = "clean"

    # Output frame (what is encoded)
    width: int = 1920
    height: int = 1080
    fps: float = Field(24.0, ge=1.0, le=120.0)
    # Sensor frame; defaults to the output size. Heritage uses the 120x90 tape size.
    sensor_width: Optional[int] = None
    sensor_height: Optional[int] = None
    fit: Literal["crop", "letterbox", "stretch"] = "crop"
    retime: Literal["blend", "nearest"] = "blend"

    # Exposure. light_level 1.0 = well-lit studio; 0.05 = dim room. Lower light means
    # fewer photons -> more shot noise (and the auto-gain pushes the noise up further).
    light_level: float = Field(1.0, ge=0.005, le=1.0)
    aperture_f: float = Field(2.8, ge=2.8, le=16.0)     # 2.8 is this lens's widest
    shutter_s: Optional[float] = Field(None, gt=0.0)    # None = 180 degree shutter
    auto_gain: bool = True
    max_gain: float = Field(16.0, ge=1.0, le=64.0)      # 16x ~ +24 dB
    ev_comp: float = Field(0.0, ge=-3.0, le=3.0)
    vignette: float = Field(0.10, ge=0.0, le=0.8)

    seed: Optional[int] = None

    # Encoding / storage
    chroma: Literal["420", "444"] = "420"
    crf: int = Field(16, ge=0, le=40)
    x264_preset: str = "veryfast"
    audio: bool = True
    record_cassette: bool = False       # also write the 120x90 heritage 'tape' copy

    heritage: HeritageSettings = Field(default_factory=HeritageSettings)

    @field_validator("width", "height")
    @classmethod
    def _even(cls, v: int) -> int:
        if v < 16 or v % 2:
            raise ValueError("width/height must be even and >= 16 (H.264 yuv420p)")
        return v

    @model_validator(mode="after")
    def _derive(self) -> "CameraSettings":
        if self.look == "heritage":
            self.sensor_width = self.sensor_width or self.heritage.native_width
            self.sensor_height = self.sensor_height or self.heritage.native_height
        if self.shutter_s is not None and self.shutter_s > 1.0 / self.fps:
            raise ValueError("shutter_s cannot be longer than one frame period")
        return self

    # ---- helpers -------------------------------------------------------
    @property
    def sensor_size(self) -> Tuple[int, int]:
        return (self.sensor_width or self.width, self.sensor_height or self.height)

    @property
    def shutter(self) -> float:
        return self.shutter_s if self.shutter_s else 0.5 / self.fps

    def with_aspect(self, aspect: str) -> "CameraSettings":
        """Re-shape the output to an aspect ratio, keeping the preset's long side."""
        if self.look == "heritage":          # the PXL tape format is always 4:3
            return self
        a = ASPECTS[aspect]
        long_side = max(self.width, self.height)
        if a >= 1:
            w, h = long_side, round(long_side / a)
        else:
            w, h = round(long_side * a), long_side
        w, h = w - w % 2, h - h % 2
        return self.model_copy(update={"width": w, "height": h, "sensor_width": None,
                                       "sensor_height": None})


PRESETS: Dict[str, CameraSettings] = {
    "broadcast": CameraSettings(preset="broadcast"),
    "broadcast_720p": CameraSettings(preset="broadcast_720p", width=1280, height=720),
    # Dual storage like the original design: full-res master + 120x90 tape copy.
    "broadcast_dual": CameraSettings(preset="broadcast_dual", record_cassette=True),
    "pxl2000": CameraSettings(
        preset="pxl2000", look="heritage", width=640, height=480, fps=15.0,
        vignette=0.30, max_gain=8.0,
    ),
}


def get_preset(name: str, **overrides) -> CameraSettings:
    try:
        base = PRESETS[name]
    except KeyError:
        raise KeyError(f"unknown camera preset {name!r}; choose from {sorted(PRESETS)}") from None
    data = base.model_dump()
    data.update({k: v for k, v in overrides.items() if v is not None})
    return CameraSettings(**data)
