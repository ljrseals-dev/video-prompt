"""Offline elevation-grid sampling and conservative terrain line-of-sight checks."""
from __future__ import annotations
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class ElevationGrid:
    values_m: tuple[tuple[float, ...], ...]
    origin_x_m: float
    origin_y_m: float
    cell_size_x_m: float
    cell_size_y_m: float
    nodata: float | None = None
    def __post_init__(self):
        if not self.values_m or not self.values_m[0] or any(len(r) != len(self.values_m[0]) for r in self.values_m):
            raise ValueError("elevation grid must be a non-empty rectangle")
        if self.cell_size_x_m <= 0 or self.cell_size_y_m <= 0:
            raise ValueError("cell sizes must be positive")
        if not all(math.isfinite(v) for row in self.values_m for v in row):
            raise ValueError("elevation values must be finite")

def sample_elevation(grid: ElevationGrid, x_m: float, y_m: float) -> float | None:
    col = (x_m-grid.origin_x_m)/grid.cell_size_x_m
    row = (y_m-grid.origin_y_m)/grid.cell_size_y_m
    if col < 0 or row < 0 or col > len(grid.values_m[0])-1 or row > len(grid.values_m)-1:
        return None
    c0, r0 = int(math.floor(col)), int(math.floor(row))
    c1, r1 = min(c0+1, len(grid.values_m[0])-1), min(r0+1, len(grid.values_m)-1)
    q = ((r0,c0,(1-(row-r0))*(1-(col-c0))),
         (r0,c1,(1-(row-r0))*(col-c0)),
         (r1,c0,(row-r0)*(1-(col-c0))),
         (r1,c1,(row-r0)*(col-c0)))
    total = weight = 0.0
    for rr, cc, w in q:
        v = grid.values_m[rr][cc]
        if grid.nodata is not None and v == grid.nodata:
            return None
        total += v*w; weight += w
    return total/weight if weight else None

def line_of_sight(grid: ElevationGrid, observer: tuple[float,float,float],
                  target: tuple[float,float,float], samples: int = 64,
                  clearance_m: float = 0.0) -> dict:
    """Check sampled terrain between ENU observer and target; not buildings/vegetation."""
    if samples < 2 or clearance_m < 0:
        raise ValueError("samples must be >=2 and clearance_m non-negative")
    ox, oy, oz = observer; tx, ty, tz = target
    unknown = False
    for i in range(1, samples):
        t = i/samples
        x, y = ox+(tx-ox)*t, oy+(ty-oy)*t
        terrain = sample_elevation(grid, x, y)
        if terrain is None:
            unknown = True
            continue
        ray_z = oz+(tz-oz)*t
        if terrain + clearance_m >= ray_z:
            return {"visible": False, "reason": "terrain_obstruction", "sample": i,
                    "unknown_samples": unknown}
    if unknown:
        return {"visible": None, "reason": "incomplete_terrain_coverage",
                "unknown_samples": True}
    return {"visible": True, "reason": "terrain_clear", "unknown_samples": False}
