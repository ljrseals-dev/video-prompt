import json

import pytest

from pxl2000.camera_math import (
    CameraCandidate, Subject, look_at_basis, project_point, score_candidate, scout_scene,
)
from pxl2000.director_assistant import answer


def test_look_at_basis_is_orthonormal_and_right_handed():
    right, up, forward = look_at_basis((0, 0, 0), (0, 0, 1))
    assert right == pytest.approx((1, 0, 0))
    assert up == pytest.approx((0, 1, 0))
    assert forward == pytest.approx((0, 0, 1))
    assert float(right @ up) == pytest.approx(0)
    assert float(__import__("numpy").cross(right, up) @ forward) == pytest.approx(1)


def test_projection_centers_target():
    candidate = CameraCandidate("front", (0, 0, 0), (0, 0, 10))
    x, y, depth = project_point((0, 0, 10), candidate)
    assert (x, y, depth) == pytest.approx((0.5, 0.5, 10))


def test_camera_candidate_rejects_subject_behind_camera():
    candidate = CameraCandidate("front", (0, 0, 0), (0, 0, 10))
    result = score_candidate(candidate, [Subject("actor", (0, 0, -2))])
    assert result.rejected
    assert result.visible_estimate == "unknown"


def test_collision_obstacle_hard_rejects_candidate():
    candidate = CameraCandidate("front", (0, 0, 0), (0, 0, 10))
    result = score_candidate(candidate, [Subject("actor", (0, 0, 10))],
                             obstacles=[{"name": "wall", "center": [0, 0, 5], "radius_m": 1}])
    assert result.rejected
    assert any("wall" in reason for reason in result.reasons)


def test_scene_scout_ranks_and_discloses_unknown_visibility():
    report = scout_scene({"subjects": [{"name": "hero", "center": [0, 0, 0]}]})
    assert report["ranked_cameras"]
    assert report["visibility_evidence"] == "not_supplied"
    assert all(item["visible_estimate"] == "unknown" for item in report["ranked_cameras"])


def test_invalid_candidate_values_are_rejected():
    with pytest.raises(ValueError):
        CameraCandidate("bad", (0, 0, 0), (0, 0, 0)).validate()


def test_director_assistant_returns_public_scope_disclosure():
    result = answer("How should I use a dolly move and lens for a dramatic reveal?")
    assert result["guidance"]
    assert "confidential" in result["disclosure"]
    assert any(item["topic"] in {"camera movement", "lens and perspective"}
               for item in result["guidance"])


def test_quaternion_slerp_and_eased_pose_interpolation():
    from pxl2000.camera_math import quaternion_slerp, interpolate_camera_pose
    q = quaternion_slerp((0, 0, 0, 1), (0, 0, 0, -1), 0.5)
    assert sum(v * v for v in q) == pytest.approx(1)
    pose = interpolate_camera_pose((0, 0, 0), (10, 0, 0),
                                   (0, 0, 0, 1), (0, 0, 0, 1), 0.5)
    assert pose["position_m"] == pytest.approx((5, 0, 0))
    assert pose["orientation_xyzw"] == pytest.approx((0, 0, 0, 1))


def test_focal_length_changes_projection_when_fov_is_not_overridden():
    wide = CameraCandidate("wide", (0, 0, 0), (0, 0, 10), focal_length_mm=24)
    long = CameraCandidate("long", (0, 0, 0), (0, 0, 10), focal_length_mm=135)
    wide_x = project_point((1, 0, 10), wide)[0]
    long_x = project_point((1, 0, 10), long)[0]
    assert abs(long_x - 0.5) > abs(wide_x - 0.5)
