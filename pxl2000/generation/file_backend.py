"""Run any existing video file through the camera (post-process another generator's output)."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Iterator, Optional, Tuple

import cv2
import numpy as np
from scipy.io import wavfile

from ..video.encoder import ffmpeg_bin
from .base import GenClip, GenRequest, VideoBackend


class VideoFileBackend(VideoBackend):
    name = "file"
    max_shot_s = 3600.0

    def __init__(self, path: str | Path, with_audio: bool = True):
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.with_audio = with_audio

    def native_size(self, aspect: str) -> Tuple[int, int]:
        cap = cv2.VideoCapture(str(self.path))
        try:
            return int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        finally:
            cap.release()

    def generate(self, req: Optional[GenRequest] = None) -> GenClip:
        cap = cv2.VideoCapture(str(self.path))
        if not cap.isOpened():
            raise RuntimeError(f"cannot open {self.path}")
        fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
        audio, rate = (self._extract_audio() if self.with_audio else (None, None))
        return GenClip(frames=self._frames(cap), fps=fps, audio=audio, audio_rate=rate)

    @staticmethod
    def _frames(cap) -> Iterator[np.ndarray]:
        try:
            while True:
                ok, bgr = cap.read()
                if not ok:
                    return
                yield cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        finally:
            cap.release()

    def _extract_audio(self):
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "a.wav"
            res = subprocess.run([ffmpeg_bin(), "-y", "-loglevel", "error", "-i", str(self.path),
                                  "-vn", "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(wav)],
                                 capture_output=True)
            if res.returncode != 0 or not wav.exists():
                return None, None          # no audio stream
            rate, data = wavfile.read(wav)
            return data.astype(np.float32) / 32768.0, rate
