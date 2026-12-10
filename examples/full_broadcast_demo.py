#!/usr/bin/env python3
"""
Full broadcast demo – capture one frame through the complete pipeline
and write both the heritage cassette path and the modern memory-card path.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running from the project root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pxl2000.pipeline.camera import FullBroadcastCamera


def main() -> None:
    print("Initializing FullBroadcastCamera (3CCD + lens + mic + dual storage)...")
    cam = FullBroadcastCamera(width=1280, height=720, exposure_s=1.0 / 30.0)

    print("Shooting test frame...")
    rgb, audio = cam.shoot()

    print(f"  3CCD frame shape : {rgb.shape}")
    print(f"  Audio samples   : {len(audio)} ({cam.mic.sample_rate} Hz)")
    print(f"  Cassette frames : {len(cam.cassette.frames)}")
    print(f"  Memory frames   : {len(cam.memory.frames)}")

    out = Path(__file__).resolve().parents[1] / "output"
    cam.save_all(out)

    print("\nDone. Preview images are in the 'output/' directory.")
    print("  • output/cassette/     – low-res PXL-style heritage frames")
    print("  • output/memory_card/  – full-resolution 3CCD frames")


if __name__ == "__main__":
    main()
