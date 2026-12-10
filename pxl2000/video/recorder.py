"""
Recorder – the camera's 'dual storage' for video.

The original design wrote a heritage CassetteTape and a modern MemoryCard (both in RAM).
For video both are streamed to disk instead:

    master   -> <name>_master.mp4    full-res H.264 (or the PXL look, for the pxl2000 preset)
    cassette -> <name>_cassette.mp4  native 120x90 @ 15 fps tape copy (optional)

Several shots can be recorded back to back into one continuous clip.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

import cv2
import numpy as np
from scipy.io import wavfile

from .camera import VideoCamera
from .encoder import FFmpegWriter, mux_audio
from .retime import retime


class Cancelled(Exception):
    """Raised when a render is cancelled part-way."""


@dataclass
class RecordingResult:
    master: Path
    cassette: Optional[Path]
    frames: int
    duration_s: float
    has_audio: bool


class Recorder:
    def __init__(self, camera: VideoCamera, out_dir: Path, name: str = "clip"):
        self.cam = camera
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.name = name
        s = camera.settings
        self._master_tmp = self.out_dir / f".{name}_master.video.mp4"
        self._master = FFmpegWriter(self._master_tmp, s.width, s.height, s.fps,
                                    chroma=s.chroma, crf=s.crf, preset=s.x264_preset)
        self._cassette = None
        self._cassette_tmp = None
        self._tape_fps = s.heritage.fps
        if s.record_cassette and s.look != "heritage":
            h = s.heritage
            self._cassette_tmp = self.out_dir / f".{name}_cassette.video.mp4"
            self._cassette = FFmpegWriter(self._cassette_tmp, h.native_width, h.native_height,
                                          h.fps, chroma="420", crf=20, preset=s.x264_preset)
        self._audio: list[np.ndarray] = []
        self._n = 0            # master frames written
        self._tape_n = 0       # cassette frames written
        self._done = False

    # ------------------------------------------------------------------
    def add_shot(self, frames: Iterable[np.ndarray], fps_in: float, *,
                 audio: Optional[np.ndarray] = None, audio_rate: Optional[int] = None,
                 on_frame: Optional[Callable[[int], None]] = None,
                 cancel: Optional[threading.Event] = None) -> int:
        """Shoot a stream of generated frames. Returns the number of output frames written."""
        cam, s = self.cam, self.cam.settings
        cam.reset()  # new shot -> tape lag / AGC state starts fresh
        wrote = 0
        for frame in retime(frames, fps_in, s.fps, s.retime):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            master = cam.process(frame)
            self._master.write(master)
            self._n += 1
            wrote += 1
            if self._cassette is not None:
                # emit tape frames on the 15 fps timeline (nearest-earlier master frame)
                due = int(self._n * self._tape_fps / s.fps)
                if due > self._tape_n:
                    self._cassette.write(cv2.cvtColor(cam.tape_frame(master), cv2.COLOR_GRAY2RGB))
                    self._tape_n += 1
            if on_frame:
                on_frame(wrote)
        if s.audio and wrote:
            self._audio.append(cam.record_audio(wrote / s.fps, audio, audio_rate))
        return wrote

    def finish(self) -> RecordingResult:
        s = self.cam.settings
        self._master.close()
        if self._cassette is not None:
            self._cassette.close()

        master_out = self.out_dir / f"{self.name}_master.mp4"
        wav = None
        if s.audio and self._audio:
            audio = self.cam.mic.process_for_broadcast(np.concatenate(self._audio))
            wav = self.out_dir / f".{self.name}.wav"
            wavfile.write(wav, self.cam.mic.sample_rate,
                          (np.clip(audio, -1, 1) * 32767).astype(np.int16))
        mux_audio(self._master_tmp, wav, master_out)

        cassette_out = None
        if self._cassette is not None:
            cassette_out = self.out_dir / f"{self.name}_cassette.mp4"
            mux_audio(self._cassette_tmp, wav, cassette_out)
        if wav is not None:
            wav.unlink(missing_ok=True)
        self._done = True
        return RecordingResult(master_out, cassette_out, self._n, self._n / s.fps, wav is not None)

    def abort(self) -> None:
        if self._done:
            return
        for w, tmp in ((self._master, self._master_tmp), (self._cassette, self._cassette_tmp)):
            if w is not None:
                w.abort()
                if tmp is not None:
                    Path(tmp).unlink(missing_ok=True)
        self._done = True
