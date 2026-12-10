import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from pxl2000.audio.microphone import Microphone
from pxl2000.sensor.ccd import CCDChannel, ThreeCCD

ROOT = Path(__file__).resolve().parents[1]


def test_prnu_pattern_is_stable_across_processes():
    """The original seeded PRNU with hash(name), which Python randomises per process."""
    code = ("import hashlib;from pxl2000.sensor.ccd import CCDChannel;"
            "c=CCDChannel('G',64,48);print(hashlib.md5(c._prnu_map.tobytes()).hexdigest())")
    outs = set()
    for hs in ("1", "2", "3"):
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                           env={"PYTHONHASHSEED": hs, "PATH": "/usr/bin:/bin"}, check=True)
        outs.add(r.stdout.strip())
    assert len(outs) == 1


def test_channels_have_different_fixed_patterns():
    r, g = CCDChannel("R", 32, 32), CCDChannel("G", 32, 32)
    assert not np.allclose(r._prnu_map, g._prnu_map)


def test_seeded_capture_is_reproducible_and_unseeded_is_not():
    ph = np.full((40, 60), 3000.0)
    a = CCDChannel("G", 60, 40, seed=5).capture(ph)
    b = CCDChannel("G", 60, 40, seed=5).capture(ph)
    c = CCDChannel("G", 60, 40, seed=6).capture(ph)
    assert np.array_equal(a, b) and not np.array_equal(a, c)


def test_shot_noise_matches_poisson_statistics():
    # bright flat field: variance of (electrons) ~ mean, so SNR ~ sqrt(N)
    ch = CCDChannel("G", 400, 300, prnu=0.0, read_noise=0.0, dark_current=0.0, seed=1,
                    quantum_efficiency=1.0, full_well=1e6, bit_depth=16)
    mean_e = 10_000.0
    dn = ch.capture(np.full((300, 400), mean_e))
    e = dn / ((1 << 16) - 1) * 1e6
    assert abs(e.mean() - mean_e) / mean_e < 0.01
    assert abs(e.var() / mean_e - 1.0) < 0.05


def test_dim_pixels_use_exact_poisson():
    ch = CCDChannel("G", 300, 300, prnu=0.0, read_noise=0.0, dark_current=0.0, seed=2,
                    quantum_efficiency=1.0, full_well=1e6, bit_depth=16)
    e = ch.capture(np.full((300, 300), 2.0)) / ((1 << 16) - 1) * 1e6
    # Poisson(2) has P(0)=e^-2=0.135; a clipped Gaussian approximation would differ markedly
    assert abs((np.round(e) == 0).mean() - np.exp(-2)) < 0.01


def test_wrong_shape_is_a_clear_error():
    with pytest.raises(ValueError, match="photon image"):
        CCDChannel("G", 10, 10).capture(np.zeros((5, 5)))


def test_threeccd_gain_setter():
    s = ThreeCCD(16, 16)
    s.set_gain(4.0)
    assert all(c.gain == 4.0 for c in s.channels)


def test_highpass_matches_original_loop():
    m = Microphone(seed=1)
    a = m.capture(0.25, signal=np.sin(np.linspace(0, 120, 12000)))
    alpha, y, px, py = 0.995, np.zeros_like(a), 0.0, 0.0
    for i, x in enumerate(a):
        y[i] = alpha * (py + x - px)
        px, py = x, y[i]
    y = y * min(0.9 / (np.max(np.abs(y)) + 1e-8), 3.0)
    assert np.max(np.abs(m.process_for_broadcast(a) - y)) < 1e-4


def test_mic_folds_stereo_and_pads():
    m = Microphone(seed=1)
    out = m.capture(1.0, signal=np.random.default_rng(0).normal(size=(1000, 2)))
    assert out.shape == (48000,) and out.dtype == np.float32
