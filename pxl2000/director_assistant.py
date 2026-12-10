"""Terminal cinematography director assistant built from public technical knowledge.

The assistant is an explainable local reference, not a model of confidential studio
information. It offers craft guidance, shot diagnostics, and pre-shot scout access.
"""
from __future__ import annotations

import argparse
import json
import re
from typing import Iterable


KNOWLEDGE = [
    ("camera movement", ("dolly", "truck", "pan", "tilt", "crane", "orbit", "handheld", "gimbal", "steadicam", "movement"),
     "Choose movement for story information, not decoration. A dolly changes camera-to-subject distance and perspective; a zoom changes focal length from a fixed optical center. Track the subject's screen-space position and headroom through the move. Plan acceleration and deceleration with eased curves; avoid abrupt velocity changes unless motivated. For interactive cameras, use a look-ahead horizon and collision/occlusion checks."),
    ("lens and perspective", ("lens", "focal", "wide", "telephoto", "anamorphic", "depth of field", "bokeh", "compression"),
     "Focal length, sensor size, camera distance, and aperture work together. Moving the camera changes perspective; changing focal length alone changes framing and field of view. Wide lenses exaggerate near/far size differences and are useful for spatial energy; longer lenses narrow the field and compress apparent depth when the camera is repositioned to hold framing. Record focal length, focus distance, T-stop/f-number, sensor format, and intended focus behavior."),
    ("composition", ("composition", "rule of thirds", "leading", "headroom", "eyeline", "negative space", "horizon", "frame"),
     "Compose around the action vector, eyeline, silhouette separation, negative space, and readable subject hierarchy. Rule of thirds is a starting heuristic, not a law. Keep screen-space margins stable during movement; check horizon placement, tangencies, overlap, and safe areas. For dialogue, preserve eyeline direction and screen direction across coverage."),
    ("lighting", ("lighting", "key", "fill", "rim", "backlight", "motivated", "contrast", "exposure"),
     "Build from motivation and control: define source direction, key-to-fill ratio, contrast, color temperature, background separation, and practical sources. Shape with diffusion, bounce, negative fill, flags, grids, and controlled spill. Protect highlights and skin exposure; match lighting continuity across reverse angles. State whether the look is naturalistic, high-key, low-key, silhouette-led, or stylized."),
    ("blocking and coverage", ("blocking", "coverage", "master", "over the shoulder", "insert", "two shot", "reverse", "continuity"),
     "Block actors and action before selecting coverage. Establish geography with a master, then capture motivated singles, two-shots, over-shoulders, inserts, and reaction shots. Maintain the 180-degree axis unless a deliberate crossing is motivated and shown. Track props, screen direction, eyelines, entrances/exits, hand continuity, and action match points."),
    ("editing and shot design", ("editing", "cut", "match cut", "montage", "transition", "pacing", "coverage", "sequence"),
     "Plan shots as an edit system: define the beat, information revealed, entry/exit action, cut motivation, and continuity anchors. Use match on action, eyeline matches, graphic matches, L-cuts/J-cuts, and motivated inserts. Vary shot size and rhythm while preserving geography. Do not rely on transitions to repair missing coverage."),
    ("visual effects and virtual production", ("vfx", "visual effects", "green screen", "virtual production", "led wall", "compositing", "tracking", "matchmove"),
     "For VFX, preserve camera metadata and solve requirements: lens distortion, focal length, focus, sensor size, shutter angle, frame rate, camera transform, color pipeline, and reference measurements. Capture clean plates, witness/reference views, lighting references, and tracking markers when appropriate. For LED volumes, manage moire, refresh/genlock, color calibration, frustum tracking, parallax, and interactive light integration."),
    ("game camera engineering", ("game", "engine", "collision", "occlusion", "camera rig", "third person", "first person", "cinematic camera", "mcp"),
     "Separate director intent, camera rig, scene queries, trajectory solver, and renderer adapter. Enforce frustum and collision constraints; predict occlusion over a short future horizon; use hysteresis to avoid rapid camera switching. Use quaternion or SO(3) orientation interpolation, bounded acceleration/jerk, fixed-step evaluation, and deterministic tie-breaking. A scene-query result is required before calling an object visible."),
    ("documentary craft", ("documentary", "pbs", "natural history", "wildlife", "interview", "investigative", "archival"),
     "Use evidence-led coverage. Establish place and context, observe behavior without staging false evidence, capture clean interviews and relevant details, and preserve source provenance. Distinguish observed footage, reenactment, archival material, illustration, and generated imagery. Never present synthetic footage as authentic documentary evidence."),
    ("sound and dialogue", ("sound", "audio", "dialogue", "foley", "ambience", "music", "mix"),
     "Plan production sound as part of shot design: dialogue intelligibility, room tone, perspective, wild tracks, ambience, and motivated effects. Record clean dialogue and sync references; leave headroom and avoid clipping. Sound perspective should agree with camera distance and scene geography. Music should support, not obscure, dialogue and evidence."),
    ("production workflow", ("workflow", "call sheet", "shot list", "storyboard", "preproduction", "safety", "schedule"),
     "Translate creative intent into a shot list, storyboard, lens/lighting notes, location constraints, schedule, and continuity plan. Rehearse camera and blocking; scout access, power, weather, sound, and safety. Keep a change log and identify dependencies. Never trade physical safety for a shot."),
]


def answer(query: str) -> dict:
    q = query.strip().lower()
    if not q:
        raise ValueError("ask requires a non-empty question")
    scored = []
    for topic, keywords, guidance in KNOWLEDGE:
        score = sum(1 for word in keywords if re.search(r"\b" + re.escape(word) + r"\b", q))
        if score:
            scored.append((score, topic, guidance))
    scored.sort(key=lambda item: (-item[0], item[1]))
    if not scored:
        scored = [(0, "director's framework",
                   "Start with story beat and audience information. Define subject, action, geography, point of view, shot size, lens intent, camera position, movement, lighting motivation, sound perspective, and edit point. For game cameras, add scene-query evidence, collision constraints, and a measurable acceptance test.")]
    return {
        "assistant": "PXL Director",
        "mode": "local_public_knowledge_reference",
        "question": query,
        "guidance": [{"topic": topic, "advice": advice} for _, topic, advice in scored[:3]],
        "disclosure": "Uses curated, publicly documented craft and engineering practices. It does not possess or reveal confidential studio trade secrets, private production documents, or proprietary methods.",
        "next_inputs_that_improve_precision": ["genre and story beat", "subject/action", "camera format or game engine", "shot duration and intended cut"],
    }


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pxl2000 director",
        description="Local cinematography and virtual-camera craft assistant")
    parser.add_argument("question", nargs="+", help="Ask a cinematography, production, VFX, or game-camera question")
    parser.add_argument("--json", action="store_true", help="emit structured JSON")
    args = parser.parse_args(argv)
    result = answer(" ".join(args.question))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("PXL DIRECTOR — public craft and technical reference\n")
        print("Question:", result["question"], "\n")
        for item in result["guidance"]:
            print(item["topic"].upper())
            print(item["advice"], "\n")
        print("SCOPE:", result["disclosure"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
