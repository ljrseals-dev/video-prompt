# PXL Director — Cinematic Video Production & Virtual Camera Studio

<p align="center">
  <img src="docs/images/pxl-director-overview.svg" alt="PXL Director production pipeline" width="100%" />
</p>

**PXL Director** is an extensible prompt-to-video production toolkit combining cinematic shot planning, camera and optics knowledge, local generation backends, a virtual 3CCD camera pipeline, and reproducible media delivery.

It separates creative planning from rendering, makes model selection explicit, and preserves technical metadata alongside generated media. A built-in procedural backend exercises the pipeline without requiring a GPU or model weights.

## Geospatial scene intelligence

<p align="center">
  <img src="docs/images/geospatial-camera-scout.svg" alt="ArcGIS geospatial ingestion and camera-scoring architecture" width="100%" />
</p>

The optional ArcGIS integration provides bounded, read-only terrain, building and road ingestion; local-coordinate scene normalization; elevation and viewshed analysis; scene interchange; and camera-scout obstacle proxies. Live services require an authorized ArcGIS application and configured service endpoints.

## Capability map

| Area | What it provides | Important boundary |
|---|---|---|
| Prompt and shot planning | Duration-aware shot plans, continuity and editorial structure | Planning cannot guarantee a model's visual output |
| Cinematography | Lens language, camera movement, sports and documentary coverage | Prompt direction is not physical camera control |
| Virtual camera | 3CCD-style image character, exposure and encoding pipeline | Creative emulation, not physical sensor calibration |
| Generation backends | Procedural, file-based and optional local Diffusers integration | Model weights are configured separately |
| CLI and service | Local commands and HTTP integration surfaces | Configure authentication and deployment controls |
| Geospatial integration | ArcGIS elevation, feature layers, roads, buildings, viewshed and scene export | Live services require credentials; engine payloads are not native runtime bindings |

| Production metadata | Shot cards, continuity, provenance, media inspection and timeline foundations | Not a complete non-linear editor or automated semantic QA system |

## Project principles

- **Local-first:** no model weights or data corpora are silently downloaded.
- **Explicit configuration:** choose compatible model, accelerator and service settings.
- **Reproducibility:** deterministic components and sidecar metadata support inspection.
- **Provenance-aware:** distinguish source data, generated material and editorial intent.
- **Honest boundaries:** documented foundations are not described as finished renderers or certified engineering tools.

## Quick start

```bash
pip install -r requirements-server.txt      # + ffmpeg (with libx264) on PATH
python -m pxl2000 doctor
python -m pxl2000 render "a lighthouse at dusk" -o out --duration 3 --preset broadcast_dual
python -m pxl2000 render "1987 pixelvision birthday party" -o out_pxl --duration 3
python -m pxl2000 shoot some_clip.mp4 -o out --preset pxl2000      # camera as post-process
python -m pytest                                                   # run the test suite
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

The default planning budget is now **up to 120 seconds across 24 shots**. Prompts that say
"short clip/video" default to 8 seconds, "medium clip/video" to 30 seconds, and
"long clip/video" to 90 seconds; numeric durations such as "12 seconds" or
"2-minute video" are parsed directly. An explicit CLI/API duration always takes priority. Set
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

The deterministic planner recognizes sports-action prompts for basketball, American football, soccer, baseball, hockey, tennis, motorsport, combat sports, gymnastics, skateboarding, and track & field. It adds sport-specific coverage beats, camera movement, broadcast lens language, and continuity constraints while preserving the user's original prompt. This is prompt direction; it does not provide live sports data, athlete tracking, geometric camera control, or guaranteed biomechanical correctness.

- [Cinematic camera movement skills](docs/CINEMATIC_CAMERA_MOVEMENT_SKILLS.md)
- [Cinematic Director architecture and delivery gates](docs/CINEMATIC_DIRECTOR_ARCHITECTURE.md)
- Python API: `pxl2000.cinematography.detect_sport()` and `direct_sports_action()`.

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

The branch includes serializable foundations for storyboard shot cards, continuity ledgers, typed camera trajectories, offline model capability metadata, edit timelines, audio plans, provenance hashes, and technical media inspection. These are data contracts and local utilities, not yet a connected end-to-end editor, audio mixer, subject tracker, visual continuity detector, or geometric camera renderer.

## PXL Director CLI and executable pre-shot scout

The terminal includes a local craft assistant and a deterministic CPU camera scorer:

```sh
pxl2000 director "Plan a dramatic low-angle action reveal"
pxl2000 scout scene.json --out camera-options.json
```

The director assistant covers publicly documented Hollywood and production craft:
camera movement, lenses, composition, blocking, coverage, lighting, editing, sound,
VFX/virtual production, documentary practice, and game-camera engineering. It does not
claim access to confidential studio trade secrets. The scout ranks candidate camera
poses from explicit scene JSON, scoring screen-space framing, margins, scale, and
supplied obstacle spheres. It does not claim occlusion visibility without a scene-query
provider and does not yet control a renderer. See
[ PXL Director and Camera Scout ](docs/PXL_DIRECTOR_AND_CAMERA_SCOUT.md).

## Game engines and cinematic camera mathematics

- [Game-engine integration contract](docs/GAME_ENGINE_INTEGRATION.md) connects planning profiles to `game-engine-docs`, Modern Cinema / Engine Cinema, Fight-Game, and The City of the Eye without copying or falsely claiming to execute their C++ code.
- [Camera Mathematics and Pre-Shot Scout](docs/CAMERA_MATHEMATICS_AND_PRE_SHOT_SCOUT.md) specifies the mathematical director: screen-space composition objectives, quaternion/SO(3) motion, spline paths, visibility and occlusion prediction, collision-aware trajectory optimization, temporal smoothing, and a pre-shot scene survey that returns ranked camera alternatives.
- Engine coordinate contract: right-handed Y-up, column-major matrices, [0, 1] depth. Any future adapter must validate coordinate conversion and renderer consumption.
- **Implementation status:** the game profiles and camera-math/scout documents are specifications only. No geometric camera solver, scene-query provider, server-side scout service, or engine renderer integration is claimed yet.

## Camera heritage, digital cinema and period production

PXL Director includes an offline, curated catalog spanning early Hollywood 35mm cameras,
16mm documentary systems, 35mm/65mm film systems, modern digital cinema bodies, broadcast
camera classes and high-speed/action systems. It also catalogs lens families, ND/diffusion/
creative filters, rig accessories, sensor/gate reference formats and artistic camera-look
profiles. See [Camera Heritage and Period Production](docs/CAMERA_HERITAGE_AND_PERIOD_PRODUCTION.md).

Period selector examples:

    pxl2000 optics cameras --medium Digital
    pxl2000 optics period 1940
    pxl2000 optics period 1985
    pxl2000 optics period 2026
    pxl2000 optics fov --camera sony_venice2 --focal 50
    pxl2000 optics rig --camera arri_alexa35 --mount LPL --accessory matte_box --filter nd_09

Historical/family entries are labeled as references rather than complete engineering sheets.
Period lists are curated, not exhaustive. Mount compatibility is catalog-level only, and
camera-look profiles are artistic emulations—not calibrated film/sensor equivalence. The
catalog does not yet control a renderer or validate physical rig clearance/payload.

## Optional Google integrations and consent

Optional dependency groups are available for Gemini, Vertex AI, YouTube, Drive and Cloud Storage.
Install only the integrations you need; the core pipeline remains local-first and does not
silently fall back to cloud services. See [Google Integrations, Dependencies and Consent](docs/GOOGLE_INTEGRATIONS_AND_CONSENT.md)
for setup, scopes, OAuth verification, privacy disclosures, billing, token handling and release gates.

    pip install -e '.[google]'
    # or: python -m pip install -r requirements-google.txt

Google features are disabled until explicit local opt-in is configured. The consent registry
is in `pxl2000.google_consent`; this is an operator-side safety gate, not a substitute for
Google OAuth consent or Google verification. No Google credentials or cloud projects are bundled.


## ArcGIS geospatial integration

PXL Director includes explicit live ArcGIS adapters for PKCE sign-in, bounded FeatureServer
ingestion, ephemeral elevation sampling, terrain line-of-sight, asynchronous viewshed jobs,
and local ENU scene export. Buildings and roads are normalized from authorized feature layers;
the scene export retains GIS coordinates and emits the documented right-handed Y-up game-engine
coordinate contract. Building footprints can also become coarse camera-scout subjects and
obstacle proxies.

See [ArcGIS Architecture](docs/ARCGIS_ARCHITECTURE.md),
[Geospatial Camera Mathematics](docs/GEOSPATIAL_CAMERA_MATHEMATICS.md), and
[ArcGIS Authentication and Data Governance](docs/ARCGIS_AUTH_AND_DATA_GOVERNANCE.md).

Install the optional Esri Python API only when needed:

    pip install -e '.[arcgis]'

The REST adapters use the existing HTTPX dependency; the Esri Python API extra is not required
for these CLI workflows. Register an ArcGIS OAuth application and configure:

    export PXL_ARCGIS_CLIENT_ID="your-app-id"
    export PXL_ARCGIS_REDIRECT_URI="http://127.0.0.1:8765/callback"
    # Optional for ArcGIS Enterprise:
    export PXL_ARCGIS_PORTAL_URL="https://your-enterprise-portal.example.com"

Then explicitly sign in:

    pxl2000 arcgis login
    pxl2000 arcgis status

Feature ingestion and scene export:

    pxl2000 arcgis ingest --buildings-url "https://host/arcgis/rest/services/Buildings/FeatureServer/0" --roads-url "https://host/arcgis/rest/services/Roads/FeatureServer/0" --origin-lon -89.4 --origin-lat 35.1 --origin-alt 0 --vertical-datum "verified source datum" --height-field HEIGHT_M --height-unit m --out production-scene.json --engine-target game_engine_docs --engine-out engine-scene.json --scout-out camera-scout.json

Elevation point input JSON uses a points array of [longitude, latitude] pairs. Terrain-check input
contains origin, grid dimensions, observer and target in local ENU metres. Viewshed observers
input contains an observers array of [longitude, latitude] pairs. Example schemas are in the
ArcGIS architecture guide. Use:

    pxl2000 arcgis elevation --points-file elevation-points.json
    pxl2000 arcgis terrain-check --points-file terrain-request.json
    pxl2000 arcgis viewshed-submit --observers-file observers.json
    pxl2000 arcgis viewshed-status JOB_ID
    pxl2000 arcgis viewshed-result JOB_ID

Live elevation and viewshed services can consume credits. Esri's current Elevation at-many-points
terms prohibit permanently storing returned elevation values; terrain grids are in-memory only
and excluded from scene export. Verify all service pricing, licenses, data attribution, source
WKIDs and vertical datums before use. No live ArcGIS account or engine renderer was exercised
by CI; these adapters are mocked in tests. The generic engine scene contract is implemented,
while direct native runtime/renderer bindings remain future work.


## Property, design, engineering and directory modules

The industry registry covers commercial real-estate listings, property/3D model asset references,
fashion collections, architecture blueprint registers, multi-discipline engineering projects,
Yellow Pages-style public business listings, and a privacy-limited White Pages-style professional
directory. These are validated data contracts and module boundaries; no live listing provider,
CAD/BIM engine, fashion simulation, or people-search provider is connected.

- `pxl2000 industry modules` — list modules and current implementation state.
- `pxl2000 industry policy` — show provider licensing and privacy rules.

See [Property, Design, Directory and Engineering Modules](docs/PROPERTY_DESIGN_DIRECTORY_MODULES.md).
Professional directory records are limited to public work identity/contact channels. Residential
addresses, personal phone numbers, family links, sensitive traits and private-person lookup are
out of scope. Use licensed APIs, authorized feeds or operator-owned datasets only.


## Photojournalism field guide

The photojournalism field-guide configuration adds textbook editorial coverage for insurance documentation, investigative reporting, police public-information announcements, homicide news, and burger/food features. It uses a repeatable wide / medium / detail / context sequence with available-light realism, neutral color, source metadata and human editorial review.

- Photojournalism Field Guide: docs/PHOTOJOURNALISM_FIELD_GUIDE.md
- Machine-readable configuration: profiles/photojournalism_field_guide.json
- Python API: pxl2000.photojournalism.detect_photojournalism() and direct_photojournalism_action()

The guardrails prohibit fabricated evidence, quotes, official insignia and captions; require attribution for official statements; preserve the presumption of innocence; exclude graphic homicide imagery; protect private data; and require truthful food presentation. Generated imagery is illustrative only and must never be represented as authentic news photography or insurance evidence. This is prompt direction, not fact verification or an authenticated photojournalism workflow.


## Camera subject field guide

Four new textbook camera profiles cover domino computing and falling-domino tracking, aerial/drone photography, baby-monitor demonstrations, and Western cinematography. The planner adds matching four-beat coverage and operational safeguards.

- Guide: docs/CAMERA_SUBJECT_FIELD_GUIDE.md
- Configuration: profiles/camera_subject_field_guide.json
- Python API: pxl2000.camera_subjects.detect_camera_subject() and direct_camera_subject_action()

Drone profiles require operator verification of applicable aviation rules, airspace and privacy restrictions. Baby-monitor demonstrations use an empty nursery or doll, avoid unsafe crib/device placement, and emphasize security and guardian consent. Domino coverage preserves the physical sequence and avoids unsupported scientific claims. Western coverage preserves period and screen-direction continuity.


## Life-journey and first-person POV field guide

The optional life-journey director follows one consistent young Black man through church (including seated fifth/sixth-row POV), school, college, master's and PhD study, work, a home creative studio, first-person basketball dunks, non-operational military specialty training, and a peaceful symbolic Christian Templar-inspired chapter. It preserves identity and chronology without racial stereotyping or invented credentials. See `docs/LIFE_JOURNEY_FIELD_GUIDE.md` and `profiles/life_journey_field_guide.json`.
