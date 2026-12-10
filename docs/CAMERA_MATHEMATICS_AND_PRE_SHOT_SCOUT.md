# Camera Mathematics and Pre-Shot Scout

**Purpose:** evolve PXL-2000 from camera-language prompt generation into a mathematically grounded virtual cinematography system for games. This is a design and implementation contract, not a claim that the solver or engine adapter already exists.

## Research basis

The design draws on established virtual cinematography and computational geometry:

- Litteneker and Terzopoulos, *Virtual Cinematography Using Optimization and Temporal Smoothing*: combine composition objectives and optimize a temporally smooth camera path. https://doi.org/10.1145/3136457.3136467
- Litteneker, *Towards Intelligent Computational Tools for Virtual Cinematography* (2022): compositional objective functions, spline-based path smoothing, automatic differentiation and range analysis. https://escholarship.org/uc/item/8tb8d0kq
- Burg, Lino and Christie, *Real-time Anticipation of Occlusions for Automated Camera Control in Toric Space*: predict occlusions over a time window instead of reacting only after a target disappears. https://doi.org/10.1111/cgf.13949
- Geva, Katz and Packer, *Computing Optimal Virtual Camera Trajectories*: optimize trajectories in highly dynamic scenes while retaining plausible geometric paths. https://computational-geometry.org/abstracts/eurocg/2021.pdf
- Burelli, *Implementing Game Cinematography*: shot planning, camera composition and camera animation are distinct but coupled responsibilities. https://doi.org/10.2312/wiced.20151080
- *Camera Trajectory Generation: A Comprehensive Survey of Methods, Metrics, and Future Directions* (2026): recent survey of trajectory representations, optimization, learning and evaluation. https://doi.org/10.1016/j.cviu.2026.104872

These sources inform the architecture; they do not establish that any particular method is universally best. Use deterministic optimization first, then benchmark any learned or hybrid solver against it.

## Mathematical core

### 1. Coordinate and pose representation

Use the engine's declared right-handed, Y-up, column-major convention and [0, 1] projection depth. Every adapter must declare units, world origin, image origin, handedness, matrix layout, and depth convention.

Represent a camera pose as position (p \in \mathbb{R}^3) and unit quaternion (q \in SO(3)). Do not linearly interpolate quaternion components. Use shortest-arc SLERP for orientation and a C1/C2 spline for position. For higher-order orientation continuity, use quaternion spline/SQUAD or Lie-algebra interpolation on (SO(3)), with explicit angular-velocity limits.

### 2. Screen-space composition

Project subject landmarks through the camera view-projection matrix. Express composition as measurable penalties, not vague labels:

- normalized screen-space target position and safe-frame margins;
- subject bounding-box occupancy and headroom/lead-room;
- horizon and vertical-line constraints;
- face/weapon/ball/prop visibility weights when those landmarks exist;
- separation between subjects and avoidance of unintended overlaps;
- lens/FOV and depth-of-field constraints.

A composition objective can be written:

\[
E_{frame}=w_c E_{center}+w_s E_{scale}+w_m E_{margin}
+w_o E_{overlap}+w_h E_{horizon}+w_l E_{landmark}.
\]

Weights are profile-specific and exposed for tuning. Missing landmarks are omitted, not fabricated.

### 3. Visibility and occlusion

Use frustum tests and engine-provided ray/shape casts for actual visibility. For a planning preview, approximate occlusion only when scene geometry is explicitly supplied. Score important targets over a future horizon, not just at the current frame. The solver must distinguish:
- fully visible;
- partially occluded but compositionally acceptable;
- temporarily occluded by an intentional foreground element;
- undesirably hidden.

Never label a target visible from bounding-box overlap alone. A future GPU path may use depth/ID buffers or a Toric-space visibility atlas; the current PXL-2000 prompt planner has no such scene query.

### 4. Camera path geometry

Optimize a sequence of poses or spline control points. Use a composite objective:

\[
E = \lambda_f E_{frame}
+\lambda_v E_{visibility}
+\lambda_c E_{collision}
+\lambda_s E_{speed}
+\lambda_a E_{acceleration}
+\lambda_j E_{jerk}
+\lambda_r E_{rotation}
+\lambda_e E_{edit}.
\]

Penalize acceleration and jerk to suppress camera vibration; bound speed, angular velocity, acceleration and jerk. Collision constraints use camera-volume sweeps, not a point-only camera. A hard collision/near-plane failure must invalidate a candidate rather than be hidden by a soft score.

### 5. Candidate search and optimization

Use a layered solver, not one monolithic algorithm:

1. Generate semantically valid shot families and camera-side candidates.
2. Reject candidates violating hard constraints: collision, clipping, forbidden side of the action axis, invalid lens range, or missing required subject.
3. Rank remaining candidates with normalized composition, visibility, motion, and style costs.
4. Optimize the best few candidates with a bounded deterministic optimizer (e.g. SQP/L-BFGS where smooth; derivative-free fallback for discontinuities).
5. Fit a smooth spline through selected poses and re-evaluate at dense temporal samples.
6. Apply hysteresis and cut penalties so small scene changes do not cause camera popping.
7. Return top alternatives with score breakdowns and explainable rejection reasons.

For difficult dynamic scenes, investigate visibility-aware roadmaps, Toric-space parameterization, receding-horizon optimization, and model-predictive control. A learned ranker may propose candidates, but deterministic hard constraints remain authoritative.

### 6. Pre-shot scout (the requested "survey before shots")

Before committing the shot list, run a scout pass across the planned event timeline:

- discover subjects, landmarks, action axis, playable space, hazards and occluders from engine scene data;
- estimate subject trajectories and uncertainty intervals;
- generate camera zones, safe paths, lens/FOV choices and alternate viewpoints;
- predict future occlusion and camera/actor collisions;
- identify coverage gaps and continuity risks;
- reserve camera positions and transition corridors;
- output a scout report with a top-three camera option set per shot, cost breakdowns, and explicit unknowns.

This is planning against declared scene data. If the user means a server-side distributed pre-shot service rather than a pre-shot survey, keep that as a separate deployment adapter; do not make the core solver depend on a network service.

## New camera-work families to support

Profiles should be composable and capability-gated, not a fixed list of hard-coded tricks:

- **Spatial geometry:** impossible-but-valid parallax, constrained orbit, dolly-zoom, non-crossing axis transitions, vertical-axis reveals, architectural fly-throughs, portal and match-axis transitions.
- **Action coverage:** predictive lead camera, orbiting action ring, shoulder/over-shoulder exchange, impact-plane cutaway, projectile/ball tracking, split focus, replay path, tactical overhead and playable-camera handoff.
- **Dynamic worlds:** occlusion-peeking, terrain-aware low tracking, obstacle threading, crowd-safe aerials, vehicle chase/relative-motion cameras, moving-platform stabilization.
- **Editorial grammar:** motivated cut points, shot-size progression, eyeline matching, screen-direction continuity, action-match and motion-vector continuity.
- **Expressive camera:** controlled roll, dutch angle, constrained handheld noise, inertia, parallax exaggeration and speed ramps. Each must have amplitude/frequency/safety bounds and an explicit narrative reason.

"Extraordinary" angles must remain readable, physically feasible when required, and not sacrifice player agency or action visibility.

## Game-specific director profiles

- **Fight-Game:** preserve fighter identity, guard side, foot placement, arena orientation, action axis, hit/recovery timing and readable impact geography. Camera must not obscure the decisive action or imply unimplemented combat simulation.
- **The City of the Eye:** use the seven-layer/six-module world vocabulary and its locked cold, clinical, oddly vibrant tone. Camera moves may reveal hierarchy, optical-algebraic geometry and parallax depth; do not invent canonical world facts.
- **Modern Cinema / Engine Cinema:** map the selected shot to the documented nine-stage visual treatment only when a compatible renderer actually consumes the frame contract. Otherwise emit descriptive treatment metadata.

## Performance architecture

- Separate the **director** (shot intent) from the **solver** (pose/path math), **scene-query provider** (visibility/collision), **camera rig** (engine execution), and **recorder** (frames/provenance).
- Keep a deterministic CPU reference solver for tests and offline operation.
- Add optional SIMD/GPU acceleration only behind measured interfaces; no mandatory GPU SDK or network dependency.
- Use fixed time steps for simulation inputs and continuous-time spline evaluation for camera output.
- Cache static visibility and spatial queries; invalidate on scene changes.
- Support quality tiers: preview, balanced, offline/high quality. Report actual solver time and constraint failures.

## Acceptance gates before calling it implemented

1. Unit tests for projection, frustum classification, quaternion normalization/SLERP, spline endpoint continuity, and degenerate inputs.
2. Property tests for finite outputs, bounded angular velocity/acceleration/jerk, and deterministic replay.
3. Geometry tests for camera collision, swept-volume clearance, occlusion transitions and near-plane clipping.
4. Dynamic-scene tests with moving subjects and occluders; measure target visibility over time.
5. Cinematic metrics: frame occupancy, landmark visibility, screen-space velocity, jerk, cut continuity, and action-axis violations.
6. Performance benchmarks at declared entity counts and frame budgets; record hardware and compiler.
7. Side-by-side human evaluation for readability and style. Mathematical score is not a substitute for editorial judgment.
8. Engine adapter tests prove coordinate conversion and actual renderer consumption. Until then, trajectories remain planning data, not physical camera movement.

## Status

Research and architecture specification only. No camera optimizer, scene-query implementation, GPU visibility atlas, game-engine adapter, or server-side scout service is claimed by this document.
