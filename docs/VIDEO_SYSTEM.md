# Video system guide

## Pipeline
1. **Plan** – `Planner.plan(PlanRequest) -> ShotPlan`. Rules planner always works. LLM planners
   (llama.cpp GGUF in-process, or Ollama on loopback) return JSON constrained by a schema; output
   is clamped by `sanitize()`; any failure falls back to rules. The LLM is unloaded after
   planning so it never holds memory the video model needs. Explicit request fields (preset,
   aspect, duration, seed) always override the LLM.
2. **Generate** – `VideoBackend.generate(GenRequest) -> GenClip(frames, fps, audio?)`.
3. **Shoot** – `VideoCamera` per frame; `Recorder` retimes to the camera fps, streams to ffmpeg,
   writes master / cassette mp4 and a `<name>_shot.json` sidecar (plan, camera, seed, timings).

Shots of one job are recorded back-to-back into one continuous clip. The sensor's fixed pattern
persists across shots; `light_level` / `aperture_f` change per shot.

## Camera model (what the numbers mean)
* Input frames are sRGB, decoded to linear light and scaled to photons so that white fills 85 %
  of full well at nominal exposure (`light_level=1`, f/2.8, 180° shutter). Exposure is physical
  and constant – no per-frame normalisation, so no flicker.
* Auto-gain restores brightness when light drops, up to `max_gain` (16× ≈ +24 dB). Beyond that
  the picture gets darker and noisier – like a real camera. `auto_gain=false` gives manual
  gain where brightness follows light.
* Per-channel white balance compensates the R/G/B QE and prism differences; blue ends up
  noisier than green, as on real 3CCD cameras.
* Performance (2-core CPU, no GPU): ~0.3 s per 1080p frame (≈35 s for 5 s @ 24 fps), PXL
  preset ~0.01 s/frame. Use `broadcast_720p` or run the camera on a bigger box if the
  camera stage, rather than the model, limits throughput.
* Not simulated: focal length / depth of field (framing belongs in the prompt), rolling
  shutter, lens distortion, motion-blur beyond what the generator produced. Frame-rate
  conversion is a cross-fade; swap in optical-flow interpolation for fast motion.

## Plugging in your own generator
```python
from pxl2000.generation.base import VideoBackend, GenRequest, GenClip
class MyBackend(VideoBackend):
    name = "mine"; max_shot_s = 5.0
    def native_size(self, aspect): return (832, 480)
    def generate(self, req: GenRequest) -> GenClip:
        frames = my_model(req.prompt, ...)          # iterable of (H, W, 3) uint8 RGB
        return GenClip(frames=frames, fps=16.0)     # optional: audio=ndarray, audio_rate=Hz
studio = Studio(MyBackend()); plan = studio.plan("..."); studio.render(plan, "out/")
```
Or skip all of it: `pxl2000 shoot generated.mp4 --preset broadcast_dual` /
`pxl2000.studio.shoot_video_file(...)` treats the camera as a post-process on existing video.

## HTTP API (`pxl2000 serve`)
| | |
|---|---|
| `POST /v1/videos` | `{prompt, duration_s?, preset?, aspect?, seed?, plan?}` → 202 `{id}` |
| `GET /v1/videos/{id}` | status (`queued/planning/generating/shooting/encoding/done/failed/cancelled/interrupted`), progress, plan, file links |
| `GET /v1/videos/{id}/files/{master\|cassette\|sidecar}` | download |
| `DELETE /v1/videos/{id}` | cancel |
| `GET /v1/presets`, `GET /v1/health` | |

One job runs at a time (one GPU, one model). Jobs persist in `$STUDIO_HOME/jobs/<id>/`; jobs
running at a crash are marked `interrupted`, never silently re-run. Set `STUDIO_API_KEY`
(`X-API-Key` header); the server refuses to bind a non-loopback address without it. There is
retention, queue and disk limits, probes and metrics: see docs/OPERATIONS.md.
`serve` requires `STUDIO_BACKEND` to be set explicitly so a misconfigured production server
cannot silently return test patterns (`/v1/health` also warns when the procedural backend is on).

## Tested vs. not tested
Tested here (108 tests): sensor noise statistics, determinism, exposure/auto-gain/flicker,
retiming, heritage look, ffmpeg output (resolution, fps, BT.709 tags, audio), multi-shot,
cancellation, API lifecycle/auth/validation/restart, planner fallbacks, offline guard, manifests.
**Not tested (no GPU, weights or network in the build sandbox):** loading a real diffusers
checkpoint, real llama.cpp / Ollama servers (exercised with stand-ins that mimic their
interfaces), model profiles against actual weights. Run `pxl2000 doctor` and a 1-shot render
on your hardware first, and adjust the profile JSON if a model rejects an argument.
