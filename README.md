# PXL-2000 → Broadcast Camera → Video Generation Studio

The original PXL-2000-evolved 3CCD camera model, now the **virtual video camera** at the end of
a generation pipeline. A video model (run fully offline) hands over frames; the camera shoots
them through lens → dichroic prism → 3CCD (shot/read/dark noise, PRNU, QE, full well) →
auto-gain → encoder, and writes **master** + optional PXL-2000 **cassette** copies as mp4.

```
prompt ─► Planner (offline LLM or rules) ─► ShotPlan ─► VideoBackend (local diffusion model)
                                                              │ frames
                                  mp4 + sidecar json ◄─ Recorder ◄─ VideoCamera
```

Needs no GPU or model to try: a built-in test-pattern backend runs the whole chain.

## Quick start

```bash
pip install -r requirements-server.txt      # + ffmpeg (with libx264) on PATH
python -m pxl2000 doctor
python -m pxl2000 render "a lighthouse at dusk" -o out --duration 3 --preset broadcast_dual
python -m pxl2000 render "1987 pixelvision birthday party" -o out_pxl --duration 3
python -m pxl2000 shoot some_clip.mp4 -o out --preset pxl2000      # camera as post-process
python -m pytest                                                   # 108 tests
```

Real generation + offline LLM: see **docs/OFFLINE_MODELS.md**. System design, API and how to plug
in your own generator: **docs/VIDEO_SYSTEM.md**.

## What changed from the original package
* Package renamed `src` → `pxl2000` (a top-level `src` collides with almost any host project).
* Fixed for video: sensor fixed-pattern noise was seeded with `hash()` (different every run);
  stills path normalised each frame by its own min/max (flicker); mic high-pass was a Python loop
  and reset per chunk; "posterize" was a no-op; blur wrapped frame edges; frames lived in RAM.
* New: `VideoCamera` (fixed physical exposure, auto-gain, white balance), temporal PXL look
  (lag, AGC pumping, dropouts), streaming ffmpeg `Recorder`, frame-rate retiming,
  `VideoBackend` interface (procedural / diffusers / file), planners, `Studio`, HTTP API, CLI,
  offline guard, model manifest tooling.
* Original classes (`FullBroadcastCamera`, `CassetteTape`, `MemoryCard`, …) still work.

## Camera presets
| preset | output | look |
|---|---|---|
| `broadcast` | 1920×1080 @ 24 | clean 3CCD |
| `broadcast_720p` | 1280×720 @ 24 | clean 3CCD |
| `broadcast_dual` | 1920×1080 @ 24 + 120×90 @ 15 tape copy | clean + heritage cassette |
| `pxl2000` | 640×480 @ 15 (120×90 sensor, 4:3) | Pixelvision-style |

Per-shot controls: `light_level` (0.005–1; low = grainier), `aperture_f` (2.8–16).

## Heritage
Original sensor 120 × 90 @ ~15 fps (US Patent 4,875,107), Sanyo LA7306M ASIC, FM-on-cassette.
The tape look here is an aesthetic emulation, not a signal-accurate model. MIT licence.

## Offline lexical references

The planner service exposes `GET /v1/lexicon/{word}` with separate results for
Webster's 1913 historical dictionary (`WEBSTER_1913`) and Open English WordNet
2025 (`OPEN_ENGLISH_WORDNET_2025`). Configure local JSONL data files with
`PXL2000_WEBSTER_JSONL` and `PXL2000_OEWN_JSONL`; neither dataset is downloaded
or bundled. WordNet LMF XML can be converted offline with
`pxl2000.planning.lexicon.convert_oewn_lmf`. The endpoint performs lookup, not
contextual sense selection; definitions are never merged. See
[`docs/LEXICON_SOURCES.md`](docs/LEXICON_SOURCES.md) for data formats and provenance.


## Short and long prompt-to-video renders

The default planning budget is now **up to 120 seconds across 24 shots**. Prompts that say\n"short clip/video" default to 8 seconds, "medium clip/video" to 30 seconds, and\n"long clip/video" to 90 seconds; numeric durations such as "12 seconds" or\n"2-minute video" are parsed directly. An explicit CLI/API duration always takes priority. Set
`STUDIO_MAX_SECONDS` and `STUDIO_MAX_SHOTS` to lower or raise that budget (the
plan schema currently supports at most 24 shots). Every generated shot is kept within
the selected model profile's per-shot frame limit; longer requests are split into
sequential shots and assembled into one MP4. A supplied `duration_s` is treated as
the target total duration, and the planner expands or trims its shot list to cover it.

Example short render:

```sh
pxl2000 render "a red fox crossing a snowy forest" --duration 8 --name fox-short
```

Example longer render:

```sh
pxl2000 render "a red fox crossing a snowy forest" --duration 90 --name fox-long
```

For actual prompt-generated imagery, configure `STUDIO_BACKEND=diffusers`,
`STUDIO_VIDEO_MODEL`, and a matching `STUDIO_VIDEO_PROFILE`. The
`procedural` backend is a moving test pattern only; it is useful for checking
camera, frame transport, encoding, and API behavior, not for semantic image generation.
The output MP4 contains the rendered frames, and the JSON sidecar records the plan,
camera, backend, frame count, duration, and timing. No model weights or dictionary
corpora are bundled or fetched automatically.


## Diffusers install and cinematic camera skills

Install a PyTorch wheel that matches the host OS, Python version, and CUDA/ROCm/CPU target first; the project intentionally does not guess the accelerator wheel index:

```sh
python -m pip install --upgrade pip
python -m pip install -e '.[gen,server]'
# or: python -m pip install -r requirements-gen.txt -r requirements-server.txt
pxl2000 doctor
```

For an offline host, stage all compatible wheels on a connected machine with `pip download -r requirements-gen.txt -r requirements-server.txt -d wheels/`, transfer the wheels and model files, then install with `pip install --no-index --find-links wheels -r requirements-gen.txt -r requirements-server.txt`. Install the matching PyTorch accelerator wheel separately if it is not present in the wheelhouse. No model weights are installed by pip.

See [Cinematic Camera Movement Skills](docs/CINEMATIC_CAMERA_MOVEMENT_SKILLS.md) for dolly, truck, pan/tilt, crane, orbit, gimbal, handheld, aerial, rack-focus, continuity, and ready-to-use shot recipes. These are prompt skills for the video model, not a geometric camera-control engine; verify actual motion with your checkpoint.


## Cinematic Director and sports action

The deterministic planner now recognizes sports-action prompts for basketball, American football, soccer, baseball, hockey, tennis, motorsport, combat sports, gymnastics, skateboarding, and track & field. It adds sport-specific coverage beats, camera movement, broadcast lens language, and continuity constraints while preserving the user's original prompt. This is prompt direction; it does not provide live sports data, athlete tracking, geometric camera control, or guaranteed biomechanical correctness.

- [Cinematic camera movement skills](docs/CINEMATIC_CAMERA_MOVEMENT_SKILLS.md)
- [Cinematic Director architecture and delivery gates](docs/CINEMATIC_DIRECTOR_ARCHITECTURE.md)
- Python API: `pxl2000.cinematography.detect_sport()` and `direct_sports_action()`.

The architecture document also specifies the planned storyboard, continuity ledger, camera trajectory, model capability registry, timeline/audio workflow, quality gates, resource management, and reproducibility manifest. Those are staged engineering targets; do not treat the specification as implementation evidence.


## Documentary camera direction

The shot planner recognizes broad documentary formats and adds corresponding coverage, lens, camera-movement and editorial guardrails:

- **Public television / PBS-style:** patient establishing wides, stable interviews, observational detail, measured push/pull moves and evidence-led context.
- **Natural history / National Geographic-style:** habitat-first coverage, respectful long-lens observation, macro detail, aerial geography and plausible animal behavior.
- **Human-interest / Reader's Digest-style:** character-led scenes, warm natural light, conversational interviews, meaningful everyday inserts and restrained handheld/follow coverage.
- **Investigative:** neutral interviews, sourced document inserts and clear separation of allegations from verified facts.
- **Historical / biographical:** period-aware locations, sourced artifacts and clearly identified archival or reenactment material.

These are broad documentary conventions, not official presets or a claim to reproduce proprietary productions. The system does not invent interviews, archival footage, evidence or historical facts. Generated illustrative scenes must not be misrepresented as authentic documentary footage.

See [Documentary Camera Skills](docs/DOCUMENTARY_CAMERA_SKILLS.md). The Python API exposes `detect_documentary()` and `direct_documentary_action()` from `pxl2000.cinematography`.


## Production pipeline foundations

The branch now includes serializable Python foundations for:
- Storyboard shot cards with stable IDs, ordering, approval flags, and JSON import/export.
- A continuity ledger for character/prop/location state and missing-state reports.
- Typed camera trajectory points with coordinate declarations, normalized quaternion validation, and explicit `prompt_only`, `renderer_controlled`, or approximation modes.
- An offline model capability registry with explicit local paths and optional SHA-256 verification of declared checkpoint files.
- A non-rendering edit timeline for clip placement and duration calculation.
- Audio track/mix-plan metadata for dialogue, narration, ambience, foley, music and effects.
- Render provenance metadata and local file hashing.
- A technical media inspection helper that invokes local `ffprobe` when available.

These are data contracts and local utilities, not yet a connected end-to-end editor, audio mixer, model marketplace, subject tracker, visual continuity detector, or geometric camera renderer. The audio plan does not synthesize or mix sound. The quality helper does not assess semantic correctness or visual quality. See [the director architecture and delivery gates](docs/CINEMATIC_DIRECTOR_ARCHITECTURE.md).
