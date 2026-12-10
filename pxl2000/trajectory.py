"""Validated camera trajectory data; no renderer integration is implied."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
from typing import List, Optional, Tuple

Vector3 = Tuple[float, float, float]
Quaternion = Tuple[float, float, float, float]


@dataclass(frozen=True)
class Pose:
    position_m: Vector3
    orientation_xyzw: Quaternion

    def validate(self) -> None:
        if len(self.position_m) != 3 or len(self.orientation_xyzw) != 4:
            raise ValueError("pose requires 3D position and XYZW quaternion")
        if not all(math.isfinite(v) for v in (*self.position_m, *self.orientation_xyzw)):
            raise ValueError("pose values must be finite")
        norm = math.sqrt(sum(v * v for v in self.orientation_xyzw))
        if abs(norm - 1.0) > 1e-3:
            raise ValueError("orientation quaternion must be normalized")


@dataclass(frozen=True)
class TrajectoryPoint:
    time_s: float
    pose: Pose
    look_at_m: Optional[Vector3] = None

    def validate(self) -> None:
        if not math.isfinite(self.time_s) or self.time_s < 0:
            raise ValueError("trajectory time must be finite and non-negative")
        self.pose.validate()
        if self.look_at_m is not None and (
            len(self.look_at_m) != 3 or not all(math.isfinite(v) for v in self.look_at_m)
        ):
            raise ValueError("look_at_m must be a finite 3D point")


@dataclass
class CameraTrajectory:
    shot_id: str
    duration_s: float
    points: List[TrajectoryPoint] = field(default_factory=list)
    coordinate_system: str = "right_up_forward_meters"
    mode: str = "prompt_only"

    def validate(self) -> None:
        if not self.shot_id.strip() or not math.isfinite(self.duration_s) or self.duration_s <= 0:
            raise ValueError("trajectory requires shot_id and positive finite duration")
        if self.mode not in {"prompt_only", "renderer_controlled", "post_transform_approximation"}:
            raise ValueError("unsupported trajectory mode")
        if not self.coordinate_system.strip():
            raise ValueError("coordinate_system must be declared")
        previous = -1.0
        for point in self.points:
            point.validate()
            if point.time_s <= previous or point.time_s > self.duration_s:
                raise ValueError("trajectory point times must increase within shot duration")
            previous = point.time_s
        if self.mode == "renderer_controlled" and len(self.points) < 2:
            raise ValueError("renderer-controlled trajectory requires at least two points")

    def to_json(self) -> str:
        self.validate()
        return json.dumps(asdict(self), indent=2, sort_keys=True)
