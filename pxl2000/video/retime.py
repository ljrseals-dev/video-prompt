"""Streaming frame-rate conversion (two-frame window, constant memory)."""

from __future__ import annotations

from typing import Iterable, Iterator

import cv2
import numpy as np


def retime(frames: Iterable[np.ndarray], fps_in: float, fps_out: float,
           mode: str = "blend") -> Iterator[np.ndarray]:
    """
    Resample a frame stream from ``fps_in`` to ``fps_out``.

    Frame *i* covers input time [i, i+1). Output frame *k* samples input time
    ``k * fps_in / fps_out``. The clip keeps its duration: ``ceil(n_in * fps_out / fps_in)``
    frames come out. ``blend`` cross-fades the two neighbouring frames (cheap; it ghosts on
    fast motion — swap in optical-flow interpolation such as RIFE if that matters);
    ``nearest`` just holds the earlier frame.
    """
    step = fps_in / fps_out
    it = iter(frames)
    prev = next(it, None)
    if prev is None:
        return
    cur = next(it, None)
    i = 0
    k = 0
    while True:
        t = k * step
        while cur is not None and t >= i + 1:
            prev, i = cur, i + 1
            cur = next(it, None)
        if cur is None and t >= i + 1:
            return
        f = t - i
        if cur is None or f < 1e-6 or mode == "nearest" and f < 0.5:
            yield prev
        elif mode == "nearest":
            yield cur
        else:
            yield cv2.addWeighted(prev, 1.0 - f, cur, f, 0.0)
        k += 1
