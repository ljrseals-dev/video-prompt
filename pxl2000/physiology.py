"""Human-eye and physiological camera model for immersive game adapters.

This is a deterministic, renderer-neutral approximation. It does not claim to
simulate clinical vision, replace a headset runtime, or read eye-tracking hardware.
All angles are degrees, distances metres, time seconds, and quaternions XYZW.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Optional


def _finite(name: str, value: float) -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _approach(current: float, target: float, dt: float, time_constant: float) -> float:
    if time_constant <= 0:
        return target
    return current + (target - current) * (1.0 - math.exp(-dt / time_constant))


@dataclass(frozen=True)
class HumanVisionProfile:
    """Approximate human visual envelope and stereo geometry."""

    central_fov_horizontal_deg: float = 110.0
    peripheral_fov_horizontal_deg: float = 200.0
    vertical_fov_deg: float = 100.0
    binocular_overlap_deg: float = 120.0
    interpupillary_distance_m: float = 0.064
    near_focus_m: float = 0.10
    far_focus_m: float = 1000.0
    pupil_min_mm: float = 2.0
    pupil_max_mm: float = 8.0
    pupil_response_s: float = 0.45
    accommodation_response_s: float = 0.25

    def validate(self) -> None:
        for name in ("central_fov_horizontal_deg", "peripheral_fov_horizontal_deg",
                     "vertical_fov_deg", "binocular_overlap_deg"):
            v = _finite(name, getattr(self, name))
            if not 1.0 <= v < 220.0:
                raise ValueError(f"{name} must be in [1, 220)")
        if self.central_fov_horizontal_deg > self.peripheral_fov_horizontal_deg:
            raise ValueError("central FOV cannot exceed peripheral FOV")
        if self.interpupillary_distance_m <= 0:
            raise ValueError("interpupillary distance must be positive")
        if not 0 < self.near_focus_m < self.far_focus_m:
            raise ValueError("focus distances must be positive and ordered")
        if not 0 < self.pupil_min_mm < self.pupil_max_mm:
            raise ValueError("pupil diameter limits are invalid")
        if self.pupil_response_s <= 0 or self.accommodation_response_s <= 0:
            raise ValueError("eye response time constants must be positive")


@dataclass(frozen=True)
class ComfortSettings:
    """User controls that reduce simulator sickness and unwanted camera motion."""

    motion_scale: float = 1.0
    head_bob_scale: float = 0.35
    camera_shake_scale: float = 0.25
    peripheral_vignette: float = 0.0
    horizon_lock: float = 0.0
    snap_turn: bool = False

    def validate(self) -> None:
        for name in ("motion_scale", "head_bob_scale", "camera_shake_scale",
                     "peripheral_vignette", "horizon_lock"):
            value = _finite(name, getattr(self, name))
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be in [0, 1]")


@dataclass(frozen=True)
class EyeInput:
    """Per-frame scene and optional gaze input supplied by the game engine."""

    luminance: float = 0.18
    focus_distance_m: float = 10.0
    gaze_yaw_deg: Optional[float] = None
    gaze_pitch_deg: Optional[float] = None


@dataclass(frozen=True)
class BodyInput:
    """World-space player motion; acceleration is in metres per second squared."""

    speed_mps: float = 0.0
    vertical_accel_mps2: float = 0.0
    angular_velocity_dps: float = 0.0
    gait_phase_rad: float = 0.0
    impact_intensity: float = 0.0


@dataclass(frozen=True)
class EyeState:
    pupil_diameter_mm: float
    accommodation_diopters: float
    gaze_yaw_deg: float
    gaze_pitch_deg: float
    central_fov_horizontal_deg: float
    peripheral_fov_horizontal_deg: float
    exposure_adaptation: float


@dataclass(frozen=True)
class CameraFrameState:
    """Values an engine adapter maps to its camera, post-process and stereo views."""

    left_eye_offset_m: tuple[float, float, float]
    right_eye_offset_m: tuple[float, float, float]
    head_bob_m: float
    vestibulo_ocular_yaw_compensation_deg: float
    motion_blur_strength: float
    shake_strength: float
    peripheral_vignette: float
    horizon_lock: float
    eye: EyeState


class HumanEyeCamera:
    """Stateful, deterministic approximation of eye/body camera response.

    Call update once per rendered frame with a positive delta time. The engine
    owns world pose, projection matrices, render targets, eye-tracking devices,
    and physical camera sensor processing.
    """

    def __init__(
        self,
        vision: HumanVisionProfile | None = None,
        comfort: ComfortSettings | None = None,
    ) -> None:
        self.vision = vision or HumanVisionProfile()
        self.comfort = comfort or ComfortSettings()
        self.vision.validate()
        self.comfort.validate()
        self._pupil_mm = 4.0
        self._accommodation_d = 0.1
        self._exposure_adaptation = 1.0

    def update(
        self,
        dt: float,
        eye_input: EyeInput | None = None,
        body_input: BodyInput | None = None,
    ) -> CameraFrameState:
        dt = _finite("dt", dt)
        if not 0.0 < dt <= 0.25:
            raise ValueError("dt must be in (0, 0.25]")
        eye = eye_input or EyeInput()
        body = body_input or BodyInput()
        luminance = _finite("luminance", eye.luminance)
        focus_m = _finite("focus_distance_m", eye.focus_distance_m)
        if luminance < 0 or focus_m <= 0:
            raise ValueError("luminance must be non-negative and focus distance positive")

        # Pupil response: brighter scene -> smaller pupil.
        normalized_light = luminance / (luminance + 0.18) if luminance else 0.0
        pupil_target = self.vision.pupil_max_mm - normalized_light * (
            self.vision.pupil_max_mm - self.vision.pupil_min_mm
        )
        self._pupil_mm = _approach(
            self._pupil_mm, pupil_target, dt, self.vision.pupil_response_s
        )

        focus_m = _clamp(focus_m, self.vision.near_focus_m, self.vision.far_focus_m)
        accommodation_target = 1.0 / focus_m
        self._accommodation_d = _approach(
            self._accommodation_d, accommodation_target, dt,
            self.vision.accommodation_response_s,
        )

        # Exposure adaptation is a normalized renderer hint, not physical sensor exposure.
        exposure_target = 1.0 / max(luminance, 0.02)
        exposure_target = _clamp(exposure_target, 0.25, 8.0)
        self._exposure_adaptation = _approach(
            self._exposure_adaptation, exposure_target, dt, 0.8
        )

        gaze_yaw = 0.0 if eye.gaze_yaw_deg is None else _finite("gaze_yaw_deg", eye.gaze_yaw_deg)
        gaze_pitch = 0.0 if eye.gaze_pitch_deg is None else _finite("gaze_pitch_deg", eye.gaze_pitch_deg)
        gaze_yaw = _clamp(gaze_yaw, -self.vision.peripheral_fov_horizontal_deg / 2,
                          self.vision.peripheral_fov_horizontal_deg / 2)
        gaze_pitch = _clamp(gaze_pitch, -self.vision.vertical_fov_deg / 2,
                            self.vision.vertical_fov_deg / 2)

        speed = max(0.0, _finite("speed_mps", body.speed_mps))
        vertical_accel = _finite("vertical_accel_mps2", body.vertical_accel_mps2)
        angular_velocity = _finite("angular_velocity_dps", body.angular_velocity_dps)
        gait_phase = _finite("gait_phase_rad", body.gait_phase_rad)
        impact = _clamp(_finite("impact_intensity", body.impact_intensity), 0.0, 1.0)

        bob = (math.sin(gait_phase * 2.0) * min(speed, 8.0) * 0.012
               * self.comfort.head_bob_scale * self.comfort.motion_scale)
        # Approximate vestibulo-ocular reflex: counter-rotate against head angular motion.
        vor = -angular_velocity * 0.12 * self.comfort.motion_scale
        vor = _clamp(vor, -18.0, 18.0)
        shake = (min(abs(vertical_accel) / 20.0, 1.0) * 0.35 + impact * 0.65)
        shake *= self.comfort.camera_shake_scale * self.comfort.motion_scale
        blur = _clamp((speed / 12.0 + abs(angular_velocity) / 180.0) * 0.5, 0.0, 1.0)
        blur *= self.comfort.motion_scale

        half_ipd = self.vision.interpupillary_distance_m / 2.0
        eye_state = EyeState(
            pupil_diameter_mm=self._pupil_mm,
            accommodation_diopters=self._accommodation_d,
            gaze_yaw_deg=gaze_yaw,
            gaze_pitch_deg=gaze_pitch,
            central_fov_horizontal_deg=self.vision.central_fov_horizontal_deg,
            peripheral_fov_horizontal_deg=self.vision.peripheral_fov_horizontal_deg,
            exposure_adaptation=self._exposure_adaptation,
        )
        return CameraFrameState(
            left_eye_offset_m=(-half_ipd, 0.0, 0.0),
            right_eye_offset_m=(half_ipd, 0.0, 0.0),
            head_bob_m=bob,
            vestibulo_ocular_yaw_compensation_deg=vor,
            motion_blur_strength=blur,
            shake_strength=shake,
            peripheral_vignette=self.comfort.peripheral_vignette,
            horizon_lock=self.comfort.horizon_lock,
            eye=eye_state,
        )


def vertical_fov_from_horizontal(horizontal_fov_deg: float, aspect: float) -> float:
    """Convert horizontal to vertical FOV for a pinhole projection."""
    horizontal_fov_deg = _finite("horizontal_fov_deg", horizontal_fov_deg)
    aspect = _finite("aspect", aspect)
    if not 0 < horizontal_fov_deg < 179 or aspect <= 0:
        raise ValueError("FOV must be in (0, 179) and aspect must be positive")
    h = math.radians(horizontal_fov_deg)
    return math.degrees(2.0 * math.atan(math.tan(h / 2.0) / aspect))
