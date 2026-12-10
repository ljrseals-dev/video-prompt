# Cinematic camera-movement skill pack

This is a prompt-planning reference for text-to-video models. It describes virtual camera motion in the generated scene; it is not a claim that the current 3CCD/PXL sensor simulator physically moves a lens or camera rig. Put one primary move, one subject action, and one spatial relationship in each shot prompt.

## Motion vocabulary

| Move | Prompt language | Best use |
|---|---|---|
| Locked-off / tripod | camera locked, absolutely static frame | Establishing compositions, dialogue, product detail |
| Slow push-in / dolly-in | slow, smooth dolly forward toward the subject; constant speed | Emotional emphasis, reveal detail |
| Pull-back / dolly-out | camera slowly retreats, widening the environment | Reveal scale, isolation, endings |
| Truck / tracking left-right | camera tracks laterally parallel to the subject | Side-follow action, parallax |
| Follow / chase | stabilized camera follows behind at a fixed distance | Walking, running, vehicles |
| Lead / reverse follow | camera glides backward ahead of the subject | Faces and movement toward camera |
| Pan | smooth pan left/right from a fixed tripod position | Reveal a neighboring subject or location |
| Tilt | slow tilt up/down from a fixed position | Architecture, height, vertical reveal |
| Pedestal | camera rises/descends vertically without tilting | Change eye-line, reveal over an obstacle |
| Crane / jib | graceful rising crane shot, gently arcing over the scene | Grand reveals, geography |
| Boom-down | camera descends from overhead to eye level | Transition from scale to character |
| Orbit / arc | camera makes a slow 90-degree arc around the subject | Character/product hero shots |
| 360 orbit | one continuous, level 360-degree orbit at constant radius | Turntable/hero reveal; use sparingly |
| Dutch roll | subtle controlled roll, then level horizon | Unease; avoid accidental wobble |
| Handheld | restrained documentary handheld, human-operated micro-movement | Intimacy, reportage |
| Steadicam / gimbal | fluid stabilized walk-and-talk tracking shot | Moving through spaces |
| Whip pan | very fast whip-pan left, brief directional motion blur, settle on target | Energetic transitions; difficult for consistency |
| Snap zoom | quick optical zoom-in, camera position fixed | Emphasis, stylized broadcast |
| Slow zoom | slow optical zoom, no camera translation | Compression and tension |
| Rack focus | camera fixed; focus shifts smoothly from foreground to background | Direct attention; not camera translation |
| Dolly zoom | camera dollies backward while lens zooms in; subject size stays constant, background perspective expands | Vertigo effect; advanced / often unstable |
| Top-down / overhead | camera directly overhead, looking straight down; slow vertical drift | Blocking, choreography, maps |
| FPV / aerial | smooth FPV-style aerial dive, controlled banking, horizon remains coherent | Dynamic geography |
| Drone reveal | drone rises and pulls backward over the ridge to reveal the valley | Landscape scale |
| Parallax slide | short lateral slide with strong foreground-to-background parallax | Depth and dimensionality |

## Shot grammar

Use this order so the model has a clear hierarchy:

1. Shot size + angle: extreme wide, wide, medium, close-up, extreme close-up; eye-level, low-angle, high-angle, overhead.
2. Subject + action: one visible action with a beginning and end.
3. Camera rig + move: choose one primary move from the table.
4. Path + speed: direction, distance, speed, and whether the move eases in/out.
5. Focus + lens character: deep focus, shallow depth of field, rack focus; wide/normal/telephoto look.
6. Continuity constraints: subject identity, screen direction, horizon, background layout, and no cuts.
7. Light + texture: motivated lighting, exposure, color palette, atmosphere.

### Prompt pattern

[shot size and angle] of [subject doing one action], [camera rig] [single move] [direction and speed], [focus behavior], [lens character], [lighting], [composition]. One continuous take, stable subject identity, coherent geometry, consistent screen direction, no unintended cuts or camera shake.

Example:

> Medium-wide, eye-level shot of a violinist crossing a quiet rehearsal room toward a sunlit window. A stabilized dolly tracks slowly left-to-right, parallel to the violinist, maintaining a constant medium distance and easing gently to a stop. Shallow depth of field, 50mm cinema-lens character, warm late-afternoon window light, natural film grain. One continuous take; preserve the violinist's face, instrument geometry, room layout, and screen direction.

## 12 ready-to-use cinematic recipes

1. Prestige drama: 50mm medium close-up; very slow 30 cm dolly-in; eye-level; shallow focus; restrained natural light.
2. Epic landscape reveal: wide aerial drone rises and pulls back over a foreground ridge; slow, stable, horizon level.
3. Character introduction: low-angle medium-wide; gentle 90-degree arc; subject remains centered; background parallax.
4. Documentary intimacy: 35mm handheld, restrained operator sway; stay at conversational distance; no exaggerated shake.
5. Walk-and-talk: gimbal lead shot gliding backward; maintain eye-line and distance; background moves naturally.
6. Suspense approach: locked symmetrical wide; slow push-in down a corridor; no pan, no tilt, no cut.
7. Action follow: lateral tracking shot parallel to runner; constant speed and screen direction; keep full body in frame.
8. Product hero: locked camera then slow 45-degree orbit around stationary object; controlled reflections; no object deformation.
9. Architecture reveal: crane rises from behind foreground columns; tilt only if explicitly required; keep vertical lines straight.
10. Emotional isolation: begin medium, slow dolly-out to wide; subject remains alone in frame; preserve composition.
11. Music performance: slow side-truck across performers; keep instruments and hands anatomically stable; no sudden zooms.
12. Broadcast/news: locked tripod, medium shot, eye-level, deep focus, no cinematic drift; stable headroom.

## Multi-shot continuity rules

- Assign each shot exactly one primary camera move. Secondary motion is allowed only when explicitly subordinate.
- Keep screen direction consistent across adjacent shots unless the edit intentionally reverses it.
- Carry subject identity, wardrobe, props, location, time of day, and key light direction forward.
- Change only one major visual variable between coverage shots: shot size, angle, or camera path.
- Use an establishing wide before close coverage; return to a stable master when geography becomes unclear.
- Prefer slow, short, physically plausible moves. Long compound moves, fast whip pans, 360-degree orbits, and dolly zooms are higher-risk for temporal drift.
- State one continuous take when cuts are unwanted. If cuts are intended, describe the edit and each shot separately.
- Do not ask a video model to move the camera and the subject in contradictory directions.

## Negative constraints (use selectively)

no unintended cuts, no jump cuts, no camera teleportation, no sudden focal-length changes, no horizon wobble, no rolling-shutter wobble, no subject duplication, no identity drift, no warped architecture, no melting props, no inconsistent screen direction

Negative prompts are model-dependent. Some pipelines do not accept a negative prompt; the backend filters call arguments against the pipeline signature. These phrases are guidance, not guaranteed controls.

## Model and simulator limits

- Camera motion is expressed in the generation prompt. The current post-generation VideoCamera models sensor/exposure/3CCD/PXL characteristics; it does not synthesize true dolly, crane, orbit, focus pulls, or lens movement.
- The model may approximate or ignore camera instructions. Short, single-move shots are more reliable than complex choreography.
- The existing Diffusers backend sends the shot prompt, dimensions, frame count, seed, and profile kwargs to the local pipeline. It does not yet provide geometric camera trajectories, depth-conditioned control, optical-flow stabilization, or a dedicated camera-control adapter.
- Do not describe the skill pack as a tested camera-control engine. Validate motion visually with a real local checkpoint.

## Quick prompt examples

```text
A cinematic wide shot of a lone cyclist riding along a coastal road at dawn.
The camera tracks parallel from the rider's left at a constant distance,
smooth stabilized lateral dolly, slow and level, ocean visible in the background.
One continuous take, coherent wheel rotation, consistent screen direction.

A close-up of a chef's hands finishing a plate. Camera locked on tripod,
shallow depth of field, slow rack focus from the garnish to the chef's face
in the background. Warm practical kitchen light. No camera translation.

A wide shot of a red fox emerging from a snowy pine forest. Camera begins
locked behind a foreground tree, then slowly dollies right to reveal the fox.
Gentle parallax, level horizon, continuous movement, no cut.
```
