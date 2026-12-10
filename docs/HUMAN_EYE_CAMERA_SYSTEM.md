# Human-eye and physiological camera system

## Purpose

The PXL-2000 camera pipeline models a physical imaging device. A game camera has a different job: it must represent a player's viewpoint and communicate depth, gaze, adaptation, movement and comfort. This module adds a renderer-neutral human-eye response model without replacing the existing lens, 3CCD sensor, exposure, or recording pipeline.

## Implemented model

`pxl2000.physiology.HumanEyeCamera` is deterministic and dependency-free. Call `update(dt, eye_input, body_input)` once per frame. It returns a `CameraFrameState` for an engine adapter.

- **Binocular geometry:** left/right eye offsets from interpupillary distance. Use parallel/off-axis stereo projection in the renderer; do not toe-in the cameras.
- **Central and peripheral field of view:** separate central high-detail and wider peripheral coverage values. The renderer should implement foveated shading or peripheral detail falloff; this module does not render either region.
- **Gaze and focus:** optional gaze yaw/pitch and accommodation in diopters from focus distance. Hardware eye tracking must be supplied by an explicit engine/runtime provider.
- **Pupil and light adaptation:** smoothed pupil diameter and a normalized exposure-adaptation hint. These are art/renderer controls, not clinical physiology or a replacement for the PXL sensor exposure model.
- **Body motion:** gait-phase head bob, acceleration/impact shake, motion blur hint and bounded vestibulo-ocular yaw compensation.
- **Comfort controls:** independent motion, bob and shake scales, peripheral vignette, horizon lock and snap-turn preference. Defaults are intentionally restrained; users must be able to disable simulated motion.

## Engine adapter contract

The module does not depend on Unity, Unreal, Godot, OpenXR or a proprietary renderer. An adapter maps the returned fields to:

1. camera rig world pose and eye offsets;
2. per-eye off-axis projection and stereo render targets;
3. foveated/peripheral rendering and gaze focus;
4. post-process exposure, motion blur and vignette;
5. body-motion offsets, stabilization and accessibility settings.

The adapter must own coordinate-system conversion, near/far clipping, render-target dimensions, late-latching, frame pacing and device-specific eye-tracking permissions. Do not interpret the offsets as a complete world-space camera transform.

## Sensor and optics integration

The existing PXL-2000 lens/prism/3CCD pipeline remains a separate physical-camera path for generated video. The physiological camera returns hints; it does not silently alter sensor noise, shutter, gain, lens distortion or encoded footage. A future game adapter may intentionally route a rendered frame through the physical-camera pipeline as an optional stylistic effect.

## Accuracy and safety boundaries

This is a real-time gameplay approximation, not a validated model of human vision, vestibular physiology, eye disease, or medical imaging. FOV, pupil response, accommodation and vestibulo-ocular response are configurable approximations. Peripheral vision is not uniformly high acuity; use foveated detail rather than pretending a single wide-angle image is equivalent to human sight. Avoid strong artificial blur, camera bob and vignette by default. Never require head motion or eye tracking to play; provide controller-based gaze and full comfort overrides.

## Verification status

Unit tests cover parameter validation, stereo offsets, adaptation direction, focus response, motion signals, comfort overrides and FOV conversion. Tests must be run in CI or a checked-out environment before this module is described as validated.
