"""Subject-specific camera direction for dominoes, aerial/drone, baby monitoring and Westerns."""
from __future__ import annotations
from typing import Optional

CAMERA_SUBJECT_DIRECTORS = {
    "domino_computing": {
        "terms": ("domino computing", "domino computer", "falling dominoes", "domino chain", "domino toppling", "domino effect"),
        "approach": "precision tabletop science-documentary coverage of a domino chain reaction, treating each tile as a discrete state transition",
        "coverage": (
            "locked overhead master showing the complete domino path, spacing and destination",
            "low side-on macro tracking shot showing the first tiles tipping in sequence",
            "high-frame-rate close detail of contact, rotation and transfer of motion between adjacent tiles",
            "overhead return showing the full chain completion and final stable state",
        ),
        "guardrails": "preserve tile count, spacing, orientation, scale and direction between shots; do not invent measured timings or claim a computation is physically validated unless measured; keep camera movement outside the domino path",
    },
    "aerial_drone": {
        "terms": ("aerial photography", "drone camera", "drone footage", "uav camera", "aerial drone", "drone cinematography"),
        "approach": "stabilized aerial cinematography with a clear geographic establishing frame, smooth legal flight path and consistent horizon",
        "coverage": (
            "high wide establishing orbit or static overview from a lawful launch area",
            "controlled oblique approach revealing terrain and subject scale",
            "top-down mapping-style pass at a safe altitude with stable speed",
            "slow pull-away to a wide orientation frame, keeping horizon and geography coherent",
        ),
        "guardrails": "operator must verify local aviation rules, airspace authorization, registration and remote-ID requirements where applicable; maintain visual line of sight unless specifically authorized; never fly over people or emergency scenes unlawfully; respect privacy, property boundaries, wildlife and restricted sites; no stalking or covert recording",
    },
    "baby_monitor_camera": {
        "terms": ("baby camera", "baby monitor camera", "infant monitor", "nursery camera", "crib camera", "baby monitoring"),
        "approach": "privacy-first nursery monitor demonstration, with a fixed, wide, non-intrusive camera view and clear caregiver-facing context",
        "coverage": (
            "wide nursery establishing frame showing camera placement outside the crib and room layout",
            "medium fixed view demonstrating the caregiver monitor interface using fictional, non-identifying sample UI",
            "close product detail of camera lens, status indicator and privacy shutter without recording an infant",
            "wide caregiver-perspective view emphasizing secure placement and privacy controls",
        ),
        "guardrails": "do not generate or expose identifiable infants; use a doll or empty nursery for demonstrations; never place devices, cords or mounts inside the crib or within an infant's reach; avoid unsafe sleep advice; require strong unique passwords, current firmware, encryption and access controls; disable unnecessary cloud sharing and audio recording; obtain guardian consent; never enable covert surveillance",
    },
    "western_cinematography": {
        "terms": ("western", "westerns", "old west", "frontier western", "spaghetti western", "cowboy film", "western film"),
        "approach": "classic Western visual grammar: expansive landscape geography, deliberate eyelines, patient wide masters, restrained push-ins and period-consistent production design",
        "coverage": (
            "extreme wide landscape establishing the town, ranch or frontier terrain with readable geography",
            "medium two-shot at a respectful distance with matched eyelines and screen direction",
            "measured close-up portrait using natural side light and period-appropriate lens character",
            "wide tableau resolving the beat with consistent blocking, horizon and environmental continuity",
        ),
        "guardrails": "keep wardrobe, props, architecture, vehicles and lighting period-consistent; preserve screen direction and eyeline continuity across cuts; avoid anachronisms unless intentional; keep firearm props non-operational and safely handled by qualified production staff; no glorification of real-world violence or misleading historical claims",
    },
}

def detect_camera_subject(prompt: str) -> Optional[str]:
    """Return the most specific camera-subject profile matched by a prompt."""
    text = prompt.casefold()
    matches = [(len(term), name) for name, profile in CAMERA_SUBJECT_DIRECTORS.items()
               for term in profile["terms"] if term in text]
    return max(matches)[1] if matches else None

def direct_camera_subject_action(prompt: str, shot_index: int = 0) -> str:
    """Append a profile-specific textbook coverage beat and operational safeguards."""
    name = detect_camera_subject(prompt)
    if name is None:
        return prompt
    profile = CAMERA_SUBJECT_DIRECTORS[name]
    beat = shot_index % len(profile["coverage"])
    return (f"{prompt}. Camera field-guide direction ({name}): {profile['approach']}. "
            f"{profile['coverage'][beat]}. {profile['guardrails']}. "
            "Maintain shot-to-shot continuity, realistic optics, stable exposure and clear subject geography.")
