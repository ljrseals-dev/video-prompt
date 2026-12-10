import numpy as np
import pytest

from pxl2000.video import color
from pxl2000.video.camera import VideoCamera
from pxl2000.video.retime import retime
from pxl2000.video.settings import CameraSettings, get_preset


def test_srgb_lut_roundtrip_is_lossless():
    v = np.arange(256, dtype=np.uint8)
    assert np.array_equal(color.encode(color.decode(v)), v)


def _scene(h=180, w=320):
    y, x = np.mgrid[0:h, 0:w]
    return np.stack([x / w * 255, y / h * 255, (x + y) / (w + h) * 255], -1).astype(np.uint8)


def test_nominal_exposure_reproduces_the_input_without_colour_cast():
    s = get_preset("broadcast", width=320, height=180, vignette=0.0)
    out = VideoCamera(s, seed=1).process(_scene()).astype(float)
    err = out[40:140, 60:260] - _scene().astype(float)[40:140, 60:260]
    assert np.abs(err.mean(axis=(0, 1))).max() < 3.0       # per-channel bias, 8-bit codes
    assert np.sqrt((err ** 2).mean()) < 6.0


def test_no_flicker_on_static_scene():
    """Per-frame min/max normalisation (the stills path) flickers; fixed exposure must not."""
    cam = VideoCamera(get_preset("broadcast", width=320, height=180), seed=2)
    means = [cam.process(_scene()).mean() for _ in range(15)]
    assert np.std(means) < 0.05


def test_noise_grows_as_light_falls():
    flat = np.full((180, 320, 3), 128, np.uint8)
    stds = []
    for light in (1.0, 0.1, 0.02):
        cam = VideoCamera(get_preset("broadcast", width=320, height=180, vignette=0.0), seed=3)
        cam.set_exposure(light_level=light)
        stds.append(cam.process(flat).astype(float)[:, :, 1].std())
    assert stds[0] < stds[1] < stds[2]


def test_auto_gain_restores_brightness_until_capped():
    flat = np.full((90, 160, 3), 128, np.uint8)

    def mean_at(light):
        cam = VideoCamera(get_preset("broadcast", width=160, height=90, vignette=0.0), seed=4)
        cam.set_exposure(light_level=light)
        return cam.process(flat).mean(), cam.gain

    m1, g1 = mean_at(1.0)
    m2, g2 = mean_at(0.25)
    m3, g3 = mean_at(0.01)
    assert g1 == pytest.approx(1.0) and g2 == pytest.approx(4.0)
    assert abs(m1 - m2) < 4                      # brightness held by gain
    assert g3 == pytest.approx(16.0) and m3 < m1 - 20   # gain cap reached -> image goes dark


def test_manual_gain_follows_physical_exposure():
    s = get_preset("broadcast", width=160, height=90, auto_gain=False, vignette=0.0)
    flat = np.full((90, 160, 3), 128, np.uint8)
    cam = VideoCamera(s, seed=5)
    bright = cam.process(flat).mean()
    cam.set_exposure(light_level=0.2)
    assert cam.process(flat).mean() < bright - 30


def test_same_seed_same_video_and_fixed_pattern_persists_across_shots():
    s = get_preset("broadcast", width=160, height=90)
    f = _scene(90, 160)
    a = VideoCamera(s, seed=9).process(f)
    b = VideoCamera(s, seed=9).process(f)
    assert np.array_equal(a, b)
    cam = VideoCamera(s, seed=9)
    pat = cam.sensor.g._prnu_map.copy()
    cam.set_exposure(light_level=0.3, aperture_f=5.6)
    assert np.array_equal(cam.sensor.g._prnu_map, pat)


def test_vignette_darkens_corners():
    flat = np.full((180, 320, 3), 200, np.uint8)
    out = VideoCamera(get_preset("broadcast", width=320, height=180, vignette=0.5), seed=1).process(flat)
    assert out[90, 160].mean() > out[2, 2].mean() + 25


def test_fit_modes_and_resize_to_output():
    wide = _scene(180, 320)
    for fit in ("crop", "letterbox", "stretch"):
        s = get_preset("broadcast", width=240, height=240, fit=fit)
        assert VideoCamera(s, seed=1).process(wide).shape == (240, 240, 3)
    s = get_preset("broadcast", width=240, height=240, fit="letterbox")
    out = VideoCamera(s, seed=1).process(wide)
    assert out[:10].max() < 30 and out[-10:].max() < 30      # black bars


def test_rejects_non_uint8_frames():
    with pytest.raises(ValueError):
        VideoCamera(get_preset("broadcast", width=64, height=64)).process(np.zeros((8, 8, 3), np.float32))


def test_heritage_look_shape_levels_and_lag():
    s = get_preset("pxl2000")
    cam = VideoCamera(s, seed=1)
    flash = np.zeros((120, 160, 3), np.uint8)
    white = np.full((120, 160, 3), 255, np.uint8)
    o1 = cam.process(flash)
    assert o1.shape == (480, 640, 3)
    cam.process(white)
    after = cam.process(flash)                 # frame-transfer lag: still brighter than frame 1
    assert after.mean() > o1.mean() + 5
    tape = cam.heritage.to_tape(white)
    assert tape.shape == (90, 120) and len(np.unique(tape)) <= s.heritage.gray_levels


def test_settings_validation():
    with pytest.raises(ValueError):
        CameraSettings(width=1921, height=1080)
    with pytest.raises(ValueError):
        CameraSettings(fps=24, shutter_s=0.5)
    with pytest.raises(KeyError):
        get_preset("nope")


def test_with_aspect_keeps_long_side_and_even_dims():
    s = get_preset("broadcast")
    assert (s.with_aspect("16:9").width, s.with_aspect("16:9").height) == (1920, 1080)
    v = s.with_aspect("9:16")
    assert (v.width, v.height) == (1080, 1920)
    sq = s.with_aspect("1:1")
    assert sq.width == sq.height == 1920
    assert get_preset("pxl2000").with_aspect("16:9").width == 640     # heritage stays 4:3


@pytest.mark.parametrize("fps_in,fps_out,n_in", [(24, 24, 24), (16, 24, 81), (8, 24, 49),
                                                 (24, 15, 72), (30, 24, 31)])
@pytest.mark.parametrize("mode", ["blend", "nearest"])
def test_retime_preserves_duration(fps_in, fps_out, n_in, mode):
    frames = [np.full((4, 4, 3), i % 250, np.uint8) for i in range(n_in)]
    out = list(retime(iter(frames), fps_in, fps_out, mode))
    assert len(out) == int(np.ceil(n_in * fps_out / fps_in - 1e-9))


def test_retime_identity_and_blend_values():
    frames = [np.full((2, 2, 3), v, np.uint8) for v in (0, 100, 200)]
    assert all(np.array_equal(a, b) for a, b in zip(retime(iter(frames), 24, 24), frames))
    out = list(retime(iter(frames), 12, 24, "blend"))     # upsample x2
    assert [int(o[0, 0, 0]) for o in out[:4]] == [0, 50, 100, 150]
    assert list(retime(iter([]), 24, 24)) == []
