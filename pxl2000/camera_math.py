"""Deterministic CPU camera scoring and pre-shot scouting.

This module ranks camera candidates from explicit scene inputs. It does not
claim visibility unless a scene-query provider supplies that evidence.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
from typing import Any, Iterable

import numpy as np


@dataclass(frozen=True)
class CameraCandidate:
    name: str
    position: tuple[float, float, float]
    target: tuple[float, float, float]
    focal_length_mm: float = 50.0
    distance_m: float | None = None
    movement: str = "locked"
    rationale: str = ""

    def validate(self) -> None:
        if not self.name.strip():
            raise ValueError("candidate name is required")
        for label, values in (("position", self.position), ("target", self.target)):
            if len(values) != 3 or not all(math.isfinite(float(v)) for v in values):
                raise ValueError(f"{label} must contain three finite values")
        if not math.isfinite(self.focal_length_mm) or self.focal_length_mm <= 0:
            raise ValueError("focal_length_mm must be positive and finite")
        if np.linalg.norm(np.asarray(self.target) - np.asarray(self.position)) < 1e-6:
            raise ValueError("camera position and target must differ")


@dataclass(frozen=True)
class Subject:
    name: str
    center: tuple[float, float, float]
    radius_m: float = 0.5
    importance: float = 1.0


@dataclass(frozen=True)
class CameraScore:
    name: str
    total: float
    components: dict[str, float]
    screen_center: tuple[float, float] | None
    visible_estimate: str
    rejected: bool
    reasons: tuple[str, ...]


def _unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    if n < 1e-10:
        raise ValueError("cannot normalize a zero-length vector")
    return v / n


def look_at_basis(position: Iterable[float], target: Iterable[float],
                  world_up: Iterable[float] = (0.0, 1.0, 0.0)) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Right-handed camera basis: right, up, forward; Y-up world."""
    p, t, up0 = map(lambda x: np.asarray(tuple(x), dtype=float), (position, target, world_up))
    forward = _unit(t - p)
    right = _unit(np.cross(up0, forward))
    up = _unit(np.cross(forward, right))
    return right, up, forward


def project_point(point: Iterable[float], candidate: CameraCandidate,
                  sensor_aspect: float = 16 / 9, vertical_fov_deg: float | None = None
                  ) -> tuple[float, float, float]:
    """Project a world point to normalized screen coordinates and positive depth."""
    if sensor_aspect <= 0:
        raise ValueError("invalid projection parameters")
    # Full-frame 36x24 mm sensor convention unless an explicit FOV is supplied.
    if vertical_fov_deg is None:
        vertical_fov_deg = math.degrees(2 * math.atan(24.0 / (2 * candidate.focal_length_mm)))
    if not 1 < vertical_fov_deg < 179:
        raise ValueError("vertical_fov_deg must be between 1 and 179 degrees")
    right, up, forward = look_at_basis(candidate.position, candidate.target)
    delta = np.asarray(tuple(point), dtype=float) - np.asarray(candidate.position, dtype=float)
    x, y, z = float(delta @ right), float(delta @ up), float(delta @ forward)
    if z <= 1e-8:
        return (math.inf, math.inf, z)
    tan_v = math.tan(math.radians(vertical_fov_deg) / 2)
    nx = 0.5 + 0.5 * x / (z * tan_v * sensor_aspect)
    ny = 0.5 - 0.5 * y / (z * tan_v)
    return nx, ny, z


def score_candidate(candidate: CameraCandidate, subjects: Iterable[Subject], *,
                    aspect: float = 16 / 9, vertical_fov_deg: float | None = None,
                    safe_margin: float = 0.06, preferred_center: tuple[float, float] = (0.5, 0.5),
                    obstacles: Iterable[dict[str, Any]] = (),
                    scene_query: Any = None) -> CameraScore:
    """Score framing and explicit geometric constraints; unknown occlusion stays unknown."""
    candidate.validate()
    subjects = tuple(subjects)
    if not subjects:
        raise ValueError("at least one subject is required")
    components = {"framing": 0.0, "margin": 0.0, "scale": 0.0, "collision": 0.0, "visibility": 0.0}
    reasons: list[str] = []
    weighted_centers = []
    total_weight = 0.0
    rejected = False
    camera = np.asarray(candidate.position, dtype=float)

    for subject in subjects:
        if len(subject.center) != 3 or subject.radius_m <= 0 or subject.importance <= 0:
            raise ValueError(f"invalid subject: {subject.name}")
        nx, ny, depth = project_point(subject.center, candidate, aspect, vertical_fov_deg)
        w = subject.importance
        if depth <= 0 or not (0 <= nx <= 1 and 0 <= ny <= 1):
            rejected = True
            reasons.append(f"{subject.name}: outside camera frustum or behind camera")
            continue
        weighted_centers.append((nx * w, ny * w))
        total_weight += w
        dx, dy = nx - preferred_center[0], ny - preferred_center[1]
        components["framing"] += w * (dx * dx + dy * dy)
        edge = min(nx, 1 - nx, ny, 1 - ny)
        if edge < safe_margin:
            components["margin"] += w * (safe_margin - edge) ** 2
        apparent_radius = subject.radius_m / max(depth, 1e-6)
        components["scale"] += w * max(0.015 - apparent_radius, 0) ** 2

    for obstacle in obstacles:
        center = np.asarray(obstacle.get("center", ()), dtype=float)
        radius = float(obstacle.get("radius_m", 0))
        if center.shape != (3,) or radius <= 0 or not np.all(np.isfinite(center)):
            raise ValueError("obstacles require finite center[3] and positive radius_m")
        # Conservative camera-to-target segment vs sphere collision test.
        end = np.asarray(candidate.target, dtype=float)
        segment = end - camera
        denom = float(segment @ segment)
        t = min(1.0, max(0.0, float((center - camera) @ segment) / denom))
        closest = camera + t * segment
        clearance = float(np.linalg.norm(center - closest)) - radius
        if clearance < 0:
            components["collision"] += abs(clearance) ** 2
            rejected = True
            reasons.append(f"camera path intersects obstacle {obstacle.get('name', 'unnamed')}")

    if total_weight:
        components["framing"] /= total_weight
        components["margin"] /= total_weight
        components["scale"] /= total_weight
        center = (sum(x for x, _ in weighted_centers) / total_weight,
                  sum(y for _, y in weighted_centers) / total_weight)
    else:
        center = None

    visibility = "unknown"
    if scene_query is not None:
        report = scene_query.visibility(candidate, subjects)
        visibility = str(report.get("status", "unknown"))
        if visibility == "occluded":
            components["visibility"] = float(report.get("penalty", 1.0))
            reasons.append("scene-query provider reports occlusion")
        elif visibility not in {"visible", "partial", "intentional_occlusion", "unknown"}:
            raise ValueError("scene-query provider returned an unsupported visibility status")

    # Lower is better. Hard constraint failures sort after every feasible candidate.
    total = (4.0 * components["framing"] + 3.0 * components["margin"] +
             1.5 * components["scale"] + 8.0 * components["collision"] +
             5.0 * components["visibility"])
    if rejected:
        total += 1_000_000.0
    return CameraScore(candidate.name, total, components, center, visibility, rejected, tuple(reasons))


def generate_candidate_families(subject: Subject, radius_m: float = 5.0) -> list[CameraCandidate]:
    """Create deterministic establishing, profile, low-angle and elevated options."""
    x, y, z = subject.center
    return [
        CameraCandidate("hero_three_quarter", (x + radius_m, y + 1.4, z + radius_m),
                        subject.center, 50, movement="slow_dolly_in",
                        rationale="Three-quarter hero coverage with moderate perspective."),
        CameraCandidate("profile_tracking", (x + radius_m, y + 1.2, z),
                        subject.center, 65, movement="parallel_track",
                        rationale="Profile axis for lateral action and readable movement."),
        CameraCandidate("low_angle_power", (x + radius_m, y + 0.45, z + radius_m),
                        subject.center, 40, movement="subtle_crane_up",
                        rationale="Low camera height emphasizes scale; check distortion and horizon."),
        CameraCandidate("elevated_geography", (x + radius_m, y + radius_m, z + radius_m),
                        subject.center, 35, movement="crane_reveal",
                        rationale="Elevated view clarifies spatial relationships."),
        CameraCandidate("long_lens_observation", (x + radius_m * 2, y + 1.6, z + radius_m * 2),
                        subject.center, 135, movement="locked_or_micro_pan",
                        rationale="Compressed observational coverage; requires longer clear sightline."),
    ]


def scout_scene(scene: dict[str, Any], *, scene_query: Any = None) -> dict[str, Any]:
    """Return ranked options for a JSON scene description; no inferred scene geometry."""
    subjects = [Subject(str(s["name"]), tuple(s["center"]), float(s.get("radius_m", .5)),
                        float(s.get("importance", 1))) for s in scene.get("subjects", [])]
    if not subjects:
        raise ValueError("scene JSON must provide a non-empty subjects array")
    raw = scene.get("candidates")
    if raw:
        candidates = [CameraCandidate(
            str(c["name"]), tuple(c["position"]), tuple(c["target"]),
            float(c.get("focal_length_mm", 50)), movement=str(c.get("movement", "locked")),
            rationale=str(c.get("rationale", ""))) for c in raw]
    else:
        candidates = generate_candidate_families(subjects[0], float(scene.get("candidate_radius_m", 5)))
    scores = [score_candidate(c, subjects, aspect=float(scene.get("aspect", 16 / 9)),
                              vertical_fov_deg=(float(scene["vertical_fov_deg"]) if "vertical_fov_deg" in scene else None),
                              safe_margin=float(scene.get("safe_margin", .06)),
                              obstacles=scene.get("obstacles", []), scene_query=scene_query)
              for c in candidates]
    scores.sort(key=lambda s: (s.rejected, s.total, s.name))
    return {"schema_version": 1, "coordinate_system": "right_handed_y_up_meters",
            "projection": "normalized_screen_xy_positive_forward_depth",
            "visibility_evidence": "scene_query_provider" if scene_query else "not_supplied",
            "ranked_cameras": [asdict(s) for s in scores],
            "limitations": ["No renderer integration is performed.",
                            "Occlusion is unknown unless a scene-query provider supplies it.",
                            "Candidate families are starting points, not universal best shots."]}


def main_scout(input_path: str, output_path: str | None = None) -> int:
    from pathlib import Path
    data = json.loads(Path(input_path).read_text(encoding="utf-8"))
    result = scout_scene(data)
    rendered = json.dumps(result, indent=2)
    if output_path:
        Path(output_path).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


def quaternion_slerp(q0: Iterable[float], q1: Iterable[float], t: float) -> tuple[float, float, float, float]:
    """Shortest-arc SLERP for XYZW unit quaternions."""
    a, b = np.asarray(tuple(q0), dtype=float), np.asarray(tuple(q1), dtype=float)
    if a.shape != (4,) or b.shape != (4,) or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("quaternions must be four finite XYZW values")
    if not math.isfinite(t) or not 0 <= t <= 1:
        raise ValueError("interpolation t must be in [0, 1]")
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-10 or nb < 1e-10:
        raise ValueError("quaternion norm must be non-zero")
    a, b = a / na, b / nb
    dot = float(a @ b)
    if dot < 0:
        b, dot = -b, -dot
    dot = min(1.0, max(-1.0, dot))
    if dot > 0.9995:
        q = a + t * (b - a)
        q /= np.linalg.norm(q)
        return tuple(float(x) for x in q)
    theta = math.acos(dot)
    q = (math.sin((1 - t) * theta) * a + math.sin(t * theta) * b) / math.sin(theta)
    return tuple(float(x) for x in q)


def smoothstep(t: float) -> float:
    """Cubic ease-in/ease-out parameter with zero endpoint velocity."""
    if not math.isfinite(t) or not 0 <= t <= 1:
        raise ValueError("t must be in [0, 1]")
    return t * t * (3 - 2 * t)


def interpolate_camera_pose(position_a: Iterable[float], position_b: Iterable[float],
                            orientation_a_xyzw: Iterable[float], orientation_b_xyzw: Iterable[float],
                            t: float, *, eased: bool = True) -> dict[str, tuple[float, ...]]:
    """Interpolate translation linearly and orientation on S3 using shortest-arc SLERP."""
    if not math.isfinite(t) or not 0 <= t <= 1:
        raise ValueError("t must be in [0, 1]")
    a, b = np.asarray(tuple(position_a), dtype=float), np.asarray(tuple(position_b), dtype=float)
    if a.shape != (3,) or b.shape != (3,) or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("positions must be three finite values")
    u = smoothstep(t) if eased else t
    position = a + (b - a) * u
    orientation = quaternion_slerp(orientation_a_xyzw, orientation_b_xyzw, u)
    return {"position_m": tuple(float(x) for x in position), "orientation_xyzw": orientation}
