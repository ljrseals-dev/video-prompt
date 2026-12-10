# Game-engine and game-cinema integration

This integration adds game-oriented directing profiles to PXL-2000 without conflating a prompt planner, a headless engine, and a frame renderer.

## Upstream projects and roles

| Project | Role in PXL-2000 | Verified boundary |
|---|---|---|
| [game-engine-docs](https://github.com/ljrseals-dev/game-engine-docs) | Canonical engine vocabulary, module map, build conventions, and offline-agent reading order | C++20 headless engine foundation; deterministic Null RHI; no native GPU backend or visible rendering |
| [Engine Cinema](https://github.com/ljrseals-dev/engine-cinema) | Modern Cinema visual-treatment profile and future CPU-renderer adapter target | Nine-stage CPU reference pipeline; single-threaded; not a GPU shader backend |
| [Fight-Game](https://github.com/ljrseals-dev/Fight-Game) | Fighting-game scene grammar and future gameplay-engine integration target | C++20 workspace; documented Phase 2 core/ECS foundation; RHI/windowing/rendering phases remain pending in its README |
| [The City of the Eye](https://github.com/ljrseals-dev/The-City-of-the-Eye) | World-specific environment, narrative, and parallax prompt profile | Mythic-tech action-adventure; seven-layer/six-module world definition; narrative tone contract is cold, clinical, oddly vibrant |

The profile registry lives in `profiles/game_engine_modules.json`. It is descriptive configuration for prompt planning; it does not compile, vendor, clone, or link the upstream C++ repositories.

## Adapter architecture

```
user prompt
  -> deterministic game/content profile selection
  -> shared shot plan + storyboard + continuity ledger
  -> optional local video model
  -> PXL-2000 camera/sensor stage
  -> recorder + provenance
```

The engine references are kept behind optional adapters:

- **Documentation adapter:** reads the engine module map and coordinate/depth conventions as planning constraints. It does not invoke a compiler.
- **Modern Cinema adapter:** maps a selected look to named treatment intent. A future native adapter must consume an explicit frame buffer contract and preserve the upstream nine-stage order. Until then, the profile is prompt metadata only.
- **Fight-Game adapter:** plans readable combat beats (stance, range, initiative, exchange, impact, recovery, aftermath), shot coverage, screen direction, and fighter/equipment continuity. It does not simulate hitboxes, damage, animation, or physics.
- **City of the Eye adapter:** applies the project's named setting, seven-layer parallax vocabulary, six-module world framing, and locked tone. It must not invent unprovided chapter facts, characters, codex text, or world-system behavior.

## Coordinate and render contracts

The engine documentation and Engine Cinema declare right-handed, Y-up coordinates and [0, 1] projection depth. Keep those conventions in any future camera/scene adapter. PXL-2000's prompt-only camera directions are not a substitute for geometric transforms. Any future conversion must explicitly handle handedness, matrix layout, depth range, units, and image origin; never silently reinterpret coordinates.

## Safety and provenance boundaries

- No network access, telemetry, automatic cloning, or model downloads are introduced.
- Upstream code is not copied into this repository by this profile integration.
- Preserve each upstream project's license and attribution if code is later vendored or linked.
- Record exact upstream commit IDs and file hashes before a future source-level integration.
- Do not claim a Modern Cinema render, Fight-Game simulation, GPU frame, or City game build occurred merely because a prompt profile was selected.

## Verification status

This document and registry define planning integration. No C++ engine is built or linked by PXL-2000 through these files. No GPU rendering, game simulation, or real model inference is implied.
