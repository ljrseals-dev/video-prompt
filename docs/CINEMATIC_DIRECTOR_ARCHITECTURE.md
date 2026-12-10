# PXL-2000 Cinematic Director — architecture and delivery plan

This document defines the complete production-system target. It distinguishes implemented prompt direction from future engine capabilities so that documentation never overstates what a backend can do.

## Product contract

PXL-2000 remains an offline-first video production pipeline:

`prompt → director → storyboard/shot plan → local model backend → temporal/visual processing → PXL-2000/3CCD camera stage → recorder → MP4 + provenance`

- No telemetry, analytics beacons, advertising, hosted rendering dependency, or automatic model downloads.
- Model and adapter acquisition is an explicit operator action. Local paths and hashes are recorded.
- Each backend advertises capabilities; the director must not request unsupported controls as if they were guaranteed.
- Deterministic planning is always available without an LLM. LLM output is untrusted and schema-validated.
- The PXL-2000 camera stage is a post-generation sensor/look simulation. It is not a physical virtual-camera renderer.

## Implemented in this branch

- Prompt-based camera movement vocabulary and cinematography recipes: `docs/CINEMATIC_CAMERA_MOVEMENT_SKILLS.md`.
- Deterministic camera/lens catalog and sports-action prompt director: `pxl2000/cinematography.py`.
- Sports prompt enrichment in the rule-based shot planner; LLM planner instructions include sports continuity and broadcast coverage rules.
- Sports profiles for basketball, American football, soccer, baseball, hockey, tennis, motorsport, combat sports, gymnastics, skateboarding, and track & field.
- Prompt-level direction only. No geometric camera paths, player tracking, pose estimation, or real-model motion verification is claimed.

## Target package boundaries

| Package | Responsibility |
|---|---|
| `pxl2000/cinematography.py` | Camera/lens vocabulary and deterministic sports prompt direction (implemented baseline) |
| `pxl2000/director/` | Shot grammar, composition, lens, lighting, focus and movement planning |
| `pxl2000/storyboard/` | Storyboard frames, shot cards, sequence ordering and approval |
| `pxl2000/continuity/` | Character, wardrobe, prop, location, lighting and screen-direction state |
| `pxl2000/trajectory/` | Typed camera paths, splines, coordinate systems, easing and camera transforms |
| `pxl2000/tracking/` | Optional subject/ball/puck tracking, pose and optical-flow analysis |
| `pxl2000/generation/` | Capability-described model adapters and local checkpoint execution |
| `pxl2000/post/` | Stabilization, interpolation, depth/parallax, transitions and color pipeline |
| `pxl2000/audio/` | Dialogue, ambience, foley, beat markers, ducking and sync |
| `pxl2000/timeline/` | Timeline, tracks, trims, transitions and sequence assembly |
| `pxl2000/quality/` | Temporal, visual, audio and technical QA reports |
| `pxl2000/provenance/` | Input, model, dependency and output hashes; reproducibility manifest |

These are target boundaries, not a claim that every package exists today.

## Cinematography director

The director should compose each shot from independent, typed decisions:

1. Shot size and angle: establishing, extreme wide, wide, medium, close-up, insert; eye-level, low, high, overhead.
2. Lens/look: focal length, perspective, depth of field, aperture character and optional LUT.
3. Camera move: locked, pan, tilt, pedestal, dolly, truck, follow, lead, crane, orbit, handheld, gimbal, aerial.
4. Trajectory: start/end pose, coordinate frame, duration, velocity profile, easing and collision constraints.
5. Focus: fixed focus, rack focus, subject tracking, focus distance and transition.
6. Lighting: key/fill/rim, practical sources, time-of-day, exposure intent and continuity.
7. Composition: subject placement, headroom, leading room, horizon, foreground/midground/background.
8. Continuity: identity, wardrobe, props, geography, action state, screen direction and lighting direction.

One primary camera move per shot is the default. Compound moves must be explicitly requested and represented as an ordered trajectory, not ambiguous prose.

## Camera trajectory contract (future capability)

A trajectory object should include:
- Coordinate convention and units (meters; right/up/forward; declared handedness).
- Start and end camera pose (position + orientation).
- Optional spline control points and look-at target.
- Lens/focal length and focus settings, separate from camera translation.
- Duration and normalized time curve; monotonic easing and bounded acceleration.
- Collision/scene bounds where geometry is available.
- Deterministic serialization and validation.

The renderer must reject malformed or unsupported trajectories. If the model backend lacks camera-control conditioning, it may receive a textual approximation, but the manifest must record `trajectory_mode: "prompt_only"`. Depth-based parallax or post transforms must be labeled as approximations and must not be represented as true 3D camera motion.

## Sports-action director

Sports are a first-class content category, not just a generic "fast action" preset. The director should preserve:

- Athlete identity, uniforms, equipment and team-color references supplied by the user.
- Court/field/rink/track geometry, markings, orientation and camera-side continuity.
- Ball, puck, racket, bat, board, vehicle or apparatus visibility and physically plausible contact.
- Plausible biomechanics, footwork, balance, takeoff, rotation, landing and recovery.
- Play progression: setup → movement → decisive action → result/reaction.
- Broadcast coverage grammar: wide tactical master, sideline tracking, long-lens action detail, overhead tactical view, goal/finish/reaction.
- Readable screen direction and temporal continuity; avoid duplicated players, equipment morphing, impossible ball trajectories and camera teleportation.

Sport profiles should be independently testable and extendable. Initial profiles cover basketball, American football, soccer, baseball, hockey, tennis, motorsport, combat sports, gymnastics, skateboarding and track & field. Future additions can include volleyball, rugby, cricket, swimming, cycling, skiing, surfing, lacrosse, esports and other disciplines.

Sports action is staged fictional generation unless the user supplies licensed reference footage/data. The system must not invent live scores, team rosters, real match results or claim documentary accuracy.

## Temporal consistency

The continuity subsystem should maintain a per-sequence state ledger:
- Character and athlete reference IDs, appearance descriptions and wardrobe.
- Props/equipment and object ownership/position.
- Location map, field orientation, time-of-day and lighting direction.
- Action state and previous/next action beats.
- Screen direction, camera side and shot coverage.
- Reference frame/image IDs and their provenance.

Each shot records the continuity state it consumes and emits. A continuity checker should flag contradictions before render and report identity/geometry drift after render. Reference-image conditioning is backend capability-dependent.

## Model adapter registry

Every local backend/profile should publish a machine-readable capability manifest:
- Supported task: text-to-video, image-to-video, video-to-video, frame interpolation, audio/video.
- Accepted dimensions, frame counts, fps and maximum duration.
- Prompt/negative-prompt support, seed semantics, image conditioning and audio outputs.
- Camera-control adapters, depth/pose/flow conditioning, LoRA/adapter support.
- Dtype, quantization, attention and offload support.
- Model license, source, revision, local path, file hashes and expected VRAM/RAM.

Candidate adapters to evaluate include Wan, LTX, CogVideoX, HunyuanVideo and Mochi, plus generic Diffusers pipelines. They are candidates, not guaranteed compatible models. Add each only after checkpoint-specific local smoke tests, license review and documented resource measurements.

## Storyboard and timeline workflow

- Generate a storyboard and shot list before expensive inference.
- Let the operator approve, reorder, edit or reject shots.
- Preserve a stable shot ID when a shot is edited.
- Render shots independently and resume only missing/failed shots.
- Assemble shots on an explicit timeline with trims, cuts, dissolves and transitions.
- Keep audio tracks separate until final mux; retain source and timing metadata.
- Export a review proxy and a final master using declared codec, resolution, fps, audio sample rate and loudness target.

## Audio pipeline

Audio should be optional and modular: dialogue/narration, ambience, foley, music, beat/transient markers, ducking, loudness measurement and sample-accurate synchronization. A model's audio output must be declared by its capability manifest. Do not silently synthesize or replace user-provided audio.

## Performance and resource management

- Detect CPU, GPU, accelerator runtime, VRAM and available RAM without network access.
- Estimate memory before loading; refuse or require explicit override when a profile exceeds configured limits.
- Expose sequential/model CPU offload and supported quantization as profile capabilities, not universal flags.
- Provide progress, cancellation, checkpointing and restart-safe shot boundaries.
- Serialize access to a GPU; unload the planner before loading the video model.
- Report per-shot generation time, peak memory when available, throughput, and backend warnings.
- Never silently fetch model weights, custom code, wheels or adapters.

## Quality gates

- Technical: decodable output, expected dimensions/fps/duration, valid audio stream, no truncated file.
- Temporal: frame-to-frame flicker, scene/identity drift, duplicate or missing frames, optical-flow discontinuity.
- Sports: athlete/equipment identity, ball/puck visibility, plausible contact and action readability; human review remains required.
- Camera: requested move versus observed motion; report prompt-only intent separately from measured motion.
- Audio: clipping, silence, sync offset and loudness.
- Reproducibility: stable seed and complete input/model/dependency/output provenance.

Automated visual QA is advisory until validated against a labeled evaluation set. Never claim a quality score is ground truth without calibration.

## Provenance manifest

Every render should write a versioned JSON manifest containing:
- Application version, git commit if available, Python and dependency lock/hash.
- Prompt and negative prompt (or hashes if the operator chooses private redaction).
- Shot plan, shot IDs, durations, seed(s), aspect, output preset.
- Camera/lens/lighting/focus instructions and trajectory mode.
- Backend name, model family, local model revision, checkpoint file hashes, profile and adapters.
- Device, dtype, offload, dimensions, fps and generation kwargs.
- Audio sources and processing chain.
- Output file paths, sizes and SHA-256 hashes.
- Test/QA results, warnings, timestamps and operator overrides.

Do not put secrets, API keys or credentials in the manifest.

## Delivery gates

1. **Director foundation:** typed shot/camera/lens/sports structures, deterministic planner integration and tests.
2. **Storyboard:** stable shot IDs, export/import JSON and operator approval before render.
3. **Continuity:** state ledger and pre-render contradiction checks.
4. **Adapter registry:** capability manifests and offline smoke tests for each supported checkpoint.
5. **Trajectory:** validated spline schema, then a real renderer/conditioning integration; prompt-only fallback labeled.
6. **Post and audio:** tested transforms, timeline and sync.
7. **Quality and provenance:** measurable gates, reproducible manifests and human review.
8. **Production UI:** timeline and review tools after APIs stabilize.

No stage is complete merely because its schema or documentation exists. Each stage requires unit tests, integration tests with a real local checkpoint where applicable, and a written NOT RUN record where hardware/model evidence is unavailable.


## Implemented production foundations (data contracts)

The current branch adds the following tested-by-design foundations; CI evidence is tracked separately and must be checked against the latest head before claiming tests passed:

- `pxl2000.storyboard`: stable shot cards, ordering, validation and JSON round-trip.
- `pxl2000.continuity`: explicit entity/shot state ledger and missing-state diagnostics. It does not inspect rendered pixels.
- `pxl2000.trajectory`: validated 3D pose/trajectory records. `renderer_controlled` is a declared mode only; no renderer consumes it yet.
- `pxl2000.model_registry`: local capability manifests and opt-in SHA-256 checks. It does not download, install, or load models.
- `pxl2000.timeline`: edit decision list primitives and timeline duration calculation. It does not render or mux clips.
- `pxl2000.audio`: audio track/mix-plan metadata. It does not synthesize, process, or mix audio.
- `pxl2000.provenance`: versioned render metadata and streaming local SHA-256 helper. Existing render paths are not yet all wired to emit this schema.
- `pxl2000.quality`: local ffprobe-based technical inspection. Perceptual, temporal, sports, and audio QA are not implemented by this helper.

The modules intentionally use explicit contracts so later renderers and UI layers can integrate without pretending that schemas alone deliver the underlying capability.
