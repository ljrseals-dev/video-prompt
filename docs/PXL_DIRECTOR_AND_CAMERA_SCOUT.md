# PXL Director and deterministic camera scout

## CLI

Ask the local, curated craft assistant:

```sh
pxl2000 director "How do I stage a dramatic dolly reveal?"
pxl2000 director "Explain anamorphic lenses and focus pulls" --json
```

The assistant is an offline reference built from publicly documented cinematography,
production, lighting, editing, sound, VFX, virtual-production, documentary, and game-camera
principles. It does not claim access to confidential studio methods or private production
documents. It is not an LLM and does not invent a source citation for an answer.

## Pre-shot scene survey

Provide explicit scene-space coordinates in meters. Example `scene.json`:

```json
{
  "aspect": 1.7777777778,
  "vertical_fov_deg": 35,
  "safe_margin": 0.06,
  "candidate_radius_m": 5,
  "subjects": [
    {"name": "hero", "center": [0, 1, 0], "radius_m": 0.9, "importance": 1.0},
    {"name": "objective", "center": [0, 1, 8], "radius_m": 0.5, "importance": 0.7}
  ],
  "obstacles": [
    {"name": "pillar", "center": [1, 1, 3], "radius_m": 0.4}
  ]
}
```

Run:

```sh
pxl2000 scout scene.json --out camera-options.json
```

The scout projects subject centers into normalized screen space, scores framing,
safe margins and apparent subject scale, checks camera-to-target segment intersections
against supplied spherical obstacles, and ranks deterministic candidate families.
Lower score is better. Hard constraint failures are demoted.

## Optional authenticated HTTP endpoints

When the existing FastAPI service is enabled, the same local capabilities are available:

- `POST /v1/camera/scout` with JSON body `{"scene": {...}}` returns ranked camera candidates.
- `POST /v1/director/ask` with JSON body `{"question": "..." }` returns craft guidance.

Both routes use the service's existing API-key dependency when `STUDIO_API_KEY` is configured.
The scout runs synchronously on CPU and does not queue or render a video. Keep the service on
loopback unless the API key and deployment network controls are configured.

## Evidence boundaries

- Subject positions, radii, importance, and obstacles must be supplied by the caller.
- The current obstacle test is a conservative sphere/segment approximation, not a
  mesh collision system.
- Visibility remains `unknown` unless a future engine scene-query provider supplies
  visibility evidence. A projected point inside the frustum is not proof of visibility.
- This first CPU implementation scores static candidate poses. It does not yet solve
  time-varying trajectories, spline optimization, predictive occlusion, actor tracking,
  lens distortion, depth-of-field simulation, or renderer control.
- No server-side service is required for local use. A future service wrapper should call
  the same pure core and validate/authenticate inputs at its boundary.

## Next engineering layers

1. Add quaternion/SO(3) interpolation and time-parameterized spline evaluation.
2. Add action trajectories and receding-horizon candidate evaluation.
3. Define a scene-query protocol for mesh raycasts, shape casts, and future visibility.
4. Add renderer adapters for Modern Cinema, Fight-Game, and other engines only after
   their actual coordinate and camera APIs are verified.
5. Benchmark deterministic CPU tiers before adding GPU acceleration.
