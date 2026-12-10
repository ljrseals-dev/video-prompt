import math

import pytest

from pxl2000.physiology import (
    BodyInput,
    ComfortSettings,
    EyeInput,
    HumanEyeCamera,
    HumanVisionProfile,
    vertical_fov_from_horizontal,
)


def test_stereo_eye_offsets_match_ipd():
    camera = HumanEyeCamera(HumanVisionProfile(interpupillary_distance_m=0.066))
    state = camera.update(1 / 60)
    assert state.left_eye_offset_m == pytest.approx((-0.033, 0.0, 0.0))
    assert state.right_eye_offset_m == pytest.approx((0.033, 0.0, 0.0))


def test_pupil_adapts_smaller_in_bright_scene():
    camera = HumanEyeCamera()
    dark = camera.update(0.1, EyeInput(luminance=0.01)).eye.pupil_diameter_mm
    bright = camera.update(0.1, EyeInput(luminance=10.0)).eye.pupil_diameter_mm
    assert bright < dark


def test_accommodation_tracks_focus_distance():
    camera = HumanEyeCamera()
    near = camera.update(0.1, EyeInput(focus_distance_m=0.5)).eye.accommodation_diopters
    far = camera.update(0.1, EyeInput(focus_distance_m=50.0)).eye.accommodation_diopters
    assert near > far


def test_body_motion_drives_bob_vor_blur_and_shake():
    camera = HumanEyeCamera()
    state = camera.update(
        1 / 60,
        body_input=BodyInput(
            speed_mps=6.0,
            vertical_accel_mps2=10.0,
            angular_velocity_dps=90.0,
            gait_phase_rad=math.pi / 4,
            impact_intensity=0.8,
        ),
    )
    assert state.head_bob_m > 0
    assert state.vestibulo_ocular_yaw_compensation_deg < 0
    assert state.motion_blur_strength > 0
    assert state.shake_strength > 0


def test_comfort_settings_can_disable_motion_effects():
    camera = HumanEyeCamera(comfort=ComfortSettings(
        motion_scale=0.0,
        head_bob_scale=0.0,
        camera_shake_scale=0.0,
    ))
    state = camera.update(
        1 / 60,
        body_input=BodyInput(
            speed_mps=8.0,
            vertical_accel_mps2=20.0,
            angular_velocity_dps=120.0,
            gait_phase_rad=1.0,
            impact_intensity=1.0,
        ),
    )
    assert state.head_bob_m == 0.0
    assert state.vestibulo_ocular_yaw_compensation_deg == 0.0
    assert state.motion_blur_strength == 0.0
    assert state.shake_strength == 0.0


def test_fov_conversion():
    assert vertical_fov_from_horizontal(90.0, 16 / 9) == pytest.approx(58.7155, abs=0.001)


@pytest.mark.parametrize("dt", [0.0, -0.1, 0.3, float("nan")])
def test_invalid_delta_time_is_rejected(dt):
    with pytest.raises(ValueError):
        HumanEyeCamera().update(dt)


def test_invalid_profile_is_rejected():
    with pytest.raises(ValueError):
        HumanEyeCamera(HumanVisionProfile(
            central_fov_horizontal_deg=210.0,
            peripheral_fov_horizontal_deg=190.0,
        ))
