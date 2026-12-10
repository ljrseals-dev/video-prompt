import numpy as np
import pytest

from pxl2000.generation.base import GenRequest, nearest_aspect_size
from pxl2000.generation.diffusers_backend import DiffusersBackend, to_uint8_frames
from pxl2000.generation.profiles import PROFILES, ModelProfile, load_profile


@pytest.mark.parametrize("name,secs", [("wan2.2-ti2v-5b", 3), ("wan2.1-480p", 5), ("ltx-video", 4),
                                       ("cogvideox-5b", 6), ("generic", 2.5)])
def test_profile_frame_counts_obey_model_rules(name, secs):
    p = PROFILES[name]
    n = p.num_frames(secs)
    assert (n - p.frame_offset) % p.frame_multiple == 0
    assert 1 <= n <= p.max_frames


def test_profile_caps_long_requests():
    p = PROFILES["wan2.2-ti2v-5b"]
    assert p.num_frames(60) == 121 and p.max_shot_s == pytest.approx(121 / 24)


def test_nearest_aspect_size():
    sizes = PROFILES["wan2.1-480p"].sizes
    assert nearest_aspect_size(sizes, "16:9") == (832, 480)
    assert nearest_aspect_size(sizes, "4:3") in sizes.values()
    assert nearest_aspect_size(PROFILES["cogvideox-5b"].sizes, "9:16") == (720, 480)


def test_profile_json_loading_and_unknown_keys(tmp_path):
    f = tmp_path / "p.json"
    f.write_text('{"family":"x","fps":12,"sizes":{"16:9":[640,360]},"max_frames":25}')
    assert load_profile(str(f)).sizes["16:9"] == (640, 360)
    f.write_text('{"family":"x","fps":12,"sizes":{},"bogus":1}')
    with pytest.raises(ValueError, match="bogus"):
        load_profile(str(f))
    with pytest.raises(KeyError):
        load_profile("does-not-exist")


class FakeOut:
    def __init__(self, frames):
        self.frames = [frames]


class FakePipe:
    """Stands in for a diffusers pipeline. Records the kwargs it actually received."""
    def __init__(self, strict=True):
        self.calls = []
        self.strict = strict

    def __call__(self, prompt, negative_prompt=None, height=64, width=64, num_frames=9,
                 output_type="pil", guidance_scale=1.0):
        self.calls.append(dict(prompt=prompt, negative_prompt=negative_prompt, height=height,
                               width=width, num_frames=num_frames, output_type=output_type,
                               guidance_scale=guidance_scale))
        return FakeOut(np.random.default_rng(0).random((num_frames, height, width, 3)).astype(np.float32))


def test_diffusers_backend_with_injected_pipeline_filters_unsupported_kwargs():
    prof = ModelProfile(family="t", fps=8, sizes={"16:9": (64, 32)}, frame_multiple=4,
                        frame_offset=1, max_frames=17,
                        call_kwargs={"guidance_scale": 4.5, "num_inference_steps": 30})  # steps unsupported
    pipe = FakePipe()
    be = DiffusersBackend("/unused", prof, pipeline=pipe)
    w, h = be.native_size("16:9")
    clip = be.generate(GenRequest("a cat", w, h, 1.0, negative_prompt="blur", seed=3))
    frames = list(clip.frames)
    call = pipe.calls[0]
    assert call["num_frames"] == 9 and call["guidance_scale"] == 4.5 and call["output_type"] == "np"
    assert len(frames) == 9 and frames[0].shape == (32, 64, 3) and frames[0].dtype == np.uint8
    assert clip.fps == 8 and be.max_shot_s == pytest.approx(17 / 8)


def test_diffusers_backend_clear_error_when_model_dir_missing(tmp_path):
    be = DiffusersBackend(tmp_path / "nope", PROFILES["generic"])
    with pytest.raises(FileNotFoundError, match="never downloads"):
        be.generate(GenRequest("x", 64, 64, 1.0))


@pytest.mark.parametrize("make", [
    lambda a: a,                                              # float [0,1] (T,H,W,3)
    lambda a: (a * 255).astype(np.uint8),                     # uint8
    lambda a: a * 2 - 1,                                      # float [-1,1]
    lambda a: np.transpose(a, (0, 3, 1, 2)),                  # (T,C,H,W)
    lambda a: a[None],                                        # (B,T,H,W,C)
])
def test_to_uint8_frames_handles_layouts_and_ranges(make):
    base = np.random.default_rng(1).random((3, 8, 10, 3)).astype(np.float32)
    out = to_uint8_frames(make(base))
    assert len(out) == 3 and out[0].shape == (8, 10, 3) and out[0].dtype == np.uint8
    assert abs(float(out[0].mean()) - float(base[0].mean() * 255)) < 3


def test_to_uint8_frames_pil_list():
    from PIL import Image
    ims = [Image.fromarray(np.full((6, 6, 3), 10 * i, np.uint8)) for i in range(4)]
    assert len(to_uint8_frames(ims)) == 4
