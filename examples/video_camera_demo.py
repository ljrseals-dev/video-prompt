#!/usr/bin/env python3
"""Video demo: shoot test-pattern 'generated' video through both cameras. No model needed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pxl2000.studio import Studio
from pxl2000.generation.procedural import ProceduralBackend

studio = Studio(ProceduralBackend())
out = Path(__file__).resolve().parents[1] / "output_video"
for preset in ("broadcast_dual", "pxl2000"):
    plan = studio.plan("a lighthouse at dusk", duration_s=3, preset=preset, seed=1)
    r = studio.render(plan, out / preset)
    print(preset, "->", r.recording.master, f"({r.timings['total_s']}s)")
