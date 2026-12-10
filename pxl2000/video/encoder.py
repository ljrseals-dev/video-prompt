"""Streaming H.264 encoding through ffmpeg (frames are piped in, never held in RAM)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import numpy as np


def ffmpeg_bin() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found on PATH (needed to write mp4 files)")
    return exe


class FFmpegWriter:
    """Pipe raw RGB frames into libx264. Tags the stream as BT.709 and converts with the
    BT.709 matrix so colours match what players assume for HD content."""

    def __init__(self, path: Path, width: int, height: int, fps: float, *,
                 chroma: str = "420", crf: int = 16, preset: str = "veryfast"):
        self.path, self.width, self.height = Path(path), width, height
        pix = "yuv444p" if chroma == "444" else "yuv420p"
        cmd = [
            ffmpeg_bin(), "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", f"{fps}",
            "-i", "-",
            "-vf", f"scale=out_color_matrix=bt709:out_range=tv,format={pix}",
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart",
            str(self.path),
        ]
        self._err = tempfile.TemporaryFile()
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=self._err)
        self.frames = 0

    def write(self, frame: np.ndarray) -> None:
        if frame.shape != (self.height, self.width, 3) or frame.dtype != np.uint8:
            raise ValueError(f"frame must be uint8 {self.height}x{self.width}x3, "
                             f"got {frame.dtype} {frame.shape}")
        try:
            self.proc.stdin.write(np.ascontiguousarray(frame).data)
        except (BrokenPipeError, OSError):
            raise RuntimeError(f"ffmpeg died: {self._stderr_tail()}") from None
        self.frames += 1

    def close(self) -> None:
        try:
            if self.proc.stdin and not self.proc.stdin.closed:
                self.proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass
        rc = self.proc.wait()
        tail = self._stderr_tail()
        self._err.close()
        if rc != 0:
            raise RuntimeError(f"ffmpeg exited with {rc}: {tail}")

    def abort(self) -> None:
        try:
            self.proc.kill()
        except Exception:
            pass
        self.proc.wait()
        self._err.close()

    def _stderr_tail(self) -> str:
        try:
            self._err.flush()
            self._err.seek(0)
            return self._err.read()[-800:].decode("utf-8", "replace").strip()
        except Exception:
            return ""


def mux_audio(video: Path, wav: Optional[Path], out: Path) -> None:
    """Attach an audio track (AAC) to a video-only file without re-encoding the video."""
    if wav is None:
        shutil.move(str(video), str(out))
        return
    cmd = [ffmpeg_bin(), "-y", "-loglevel", "error", "-i", str(video), "-i", str(wav),
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
           "-shortest", "-movflags", "+faststart", str(out)]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg mux failed: {res.stderr.decode('utf-8', 'replace')[-800:]}")
    video.unlink(missing_ok=True)
