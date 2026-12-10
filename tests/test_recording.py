import json
import subprocess
import threading
from pathlib import Path

import numpy as np
import pytest

from pxl2000.generation.file_backend import VideoFileBackend
from pxl2000.generation.procedural import ProceduralBackend
from pxl2000.generation.base import GenRequest
from pxl2000.studio import Studio, shoot_video_file
from pxl2000.planning.schema import Shot, ShotPlan
from pxl2000.video.camera import VideoCamera
from pxl2000.video.recorder import Cancelled, Recorder
from pxl2000.video.settings import get_preset

from conftest import probe


def _frames(n, h=90, w=160):
    for i in range(n):
        yield np.full((h, w, 3), (i * 9) % 250, np.uint8)


def test_recorder_writes_playable_mp4_with_audio(tmp_path):
    cam = VideoCamera(get_preset("broadcast", width=160, height=90, fps=24), seed=1)
    rec = Recorder(cam, tmp_path, "t")
    rec.add_shot(_frames(24), 24)
    res = rec.finish()
    info = probe(res.master)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert (v["width"], v["height"], v["codec_name"], v["pix_fmt"]) == (160, 90, "h264", "yuv420p")
    assert v["color_space"] == "bt709"
    assert v["nb_frames"] == "24" and a["codec_name"] == "aac"
    assert abs(float(info["format"]["duration"]) - 1.0) < 0.1
    assert not list(tmp_path.glob(".*")), "temp files must be cleaned up"


def test_multi_shot_is_one_continuous_clip_and_retimes(tmp_path):
    cam = VideoCamera(get_preset("broadcast", width=160, height=90, fps=24), seed=1)
    rec = Recorder(cam, tmp_path, "t")
    rec.add_shot(_frames(16), 16)       # 1 s @16 fps -> 24 frames
    cam.set_exposure(light_level=0.2)
    rec.add_shot(_frames(8), 8)         # 1 s @8 fps  -> 24 frames
    res = rec.finish()
    assert res.frames == 48 and abs(res.duration_s - 2.0) < 1e-6
    assert probe(res.master)["streams"][0]["nb_frames"] == "48"


def test_cassette_copy_is_120x90_at_15fps(tmp_path):
    cam = VideoCamera(get_preset("broadcast_dual", width=320, height=180), seed=1)
    rec = Recorder(cam, tmp_path, "t")
    rec.add_shot(_frames(48, 180, 320), 24)
    res = rec.finish()
    v = next(s for s in probe(res.cassette)["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"], v["r_frame_rate"]) == (120, 90, "15/1")
    assert v["nb_frames"] == "30"


def test_silent_when_audio_disabled(tmp_path):
    cam = VideoCamera(get_preset("broadcast", width=160, height=90, audio=False), seed=1)
    rec = Recorder(cam, tmp_path, "t")
    rec.add_shot(_frames(10), 24)
    res = rec.finish()
    assert not res.has_audio
    assert all(s["codec_type"] != "audio" for s in probe(res.master)["streams"])


def test_backend_audio_is_used_and_resampled(tmp_path):
    cam = VideoCamera(get_preset("broadcast", width=160, height=90), seed=1)
    rec = Recorder(cam, tmp_path, "t")
    tone = np.sin(2 * np.pi * 440 * np.arange(16000) / 16000) * 0.5   # 1 s @ 16 kHz
    rec.add_shot(_frames(24), 24, audio=tone.astype(np.float32), audio_rate=16000)
    res = rec.finish()
    a = next(s for s in probe(res.master)["streams"] if s["codec_type"] == "audio")
    assert a["sample_rate"] == "48000"
    wav = tmp_path / "x.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(res.master), "-ac", "1",
                    "-ar", "48000", str(wav)], check=True)
    from scipy.io import wavfile
    sr, data = wavfile.read(wav)
    spec = np.abs(np.fft.rfft(data[: sr].astype(float)))
    assert abs(np.argmax(spec) - 440) <= 3          # the 440 Hz tone survived the mic + AAC


def test_cancel_aborts_and_leaves_no_files(tmp_path):
    cam = VideoCamera(get_preset("broadcast", width=160, height=90), seed=1)
    rec = Recorder(cam, tmp_path, "t")
    ev = threading.Event()
    seen = []

    def on_frame(n):
        seen.append(n)
        if n == 5:
            ev.set()

    with pytest.raises(Cancelled):
        rec.add_shot(_frames(100), 24, cancel=ev, on_frame=on_frame)
    rec.abort()
    assert seen[-1] == 5 and not list(tmp_path.iterdir())


def test_studio_render_end_to_end_with_sidecar(tiny, tmp_path):
    studio = Studio(ProceduralBackend())
    plan = ShotPlan(preset=tiny, aspect="16:9", seed=11, shots=[
        Shot(prompt="a red kettle", duration_s=1.0),
        Shot(prompt="the kettle at night", duration_s=1.0, light_level=0.05, aperture_f=5.6)])
    res = studio.render(plan, tmp_path)
    assert res.recording.frames == 48
    side = json.loads(res.sidecar.read_text())
    assert side["plan"]["seed"] == 11 and side["camera"]["width"] == 320
    assert side["output"]["frames"] == 48 and side["backend"]["name"] == "procedural"


def test_render_is_reproducible_for_same_seed(tiny, tmp_path):
    studio = Studio(ProceduralBackend())
    plan = ShotPlan(preset=tiny, seed=5, shots=[Shot(prompt="x", duration_s=0.5)])
    studio.render(plan, tmp_path / "a")
    studio.render(plan, tmp_path / "b")

    def first_frame(p):
        import cv2
        cap = cv2.VideoCapture(str(p / "clip_master.mp4"))
        ok, f = cap.read()
        cap.release()
        return f

    assert np.array_equal(first_frame(tmp_path / "a"), first_frame(tmp_path / "b"))


def test_shoot_existing_video_file_keeps_audio_and_duration(tmp_path):
    src = tmp_path / "in.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc=size=320x180:rate=24:duration=1", "-f", "lavfi", "-i",
                    "sine=frequency=330:duration=1", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(src)], check=True)
    res = shoot_video_file(src, tmp_path / "o", get_preset("broadcast", width=320, height=180),
                           light_level=0.5, seed=1)
    assert res.frames == 24 and res.has_audio


def test_file_backend_missing_file():
    with pytest.raises(FileNotFoundError):
        VideoFileBackend("/nope.mp4")


def test_procedural_is_deterministic_and_prompt_dependent():
    b = ProceduralBackend()
    mk = lambda p: next(iter(b.generate(GenRequest(p, 320, 180, 0.2, seed=1)).frames))
    assert np.array_equal(mk("a"), mk("a")) and not np.array_equal(mk("a"), mk("b"))
