"""Deterministic cinematography and sports-action prompt direction.

This module writes instructions for generative video models. It does not claim to
move a physical camera or guarantee that a checkpoint obeys the requested motion.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class CameraMove:
    name: str
    instruction: str
    risk: str = "low"


@dataclass(frozen=True)
class LensLook:
    name: str
    focal_length_mm: int
    instruction: str


CAMERA_MOVES = {
    "locked": CameraMove("locked-off", "camera locked on a stable tripod; absolutely no camera translation"),
    "push": CameraMove("dolly-in", "slow stabilized dolly forward; constant speed with a gentle ease-in"),
    "pull": CameraMove("dolly-out", "slow stabilized dolly backward to reveal more of the environment"),
    "track": CameraMove("lateral-track", "smooth lateral tracking move parallel to the subject; preserve screen direction"),
    "follow": CameraMove("follow", "stabilized follow camera at a constant distance behind the subject"),
    "lead": CameraMove("lead", "camera glides backward ahead of the moving subject, maintaining eye-line and distance"),
    "pan": CameraMove("pan", "smooth level pan from a fixed tripod position"),
    "crane": CameraMove("crane", "controlled rising crane move with a level horizon"),
    "orbit": CameraMove("orbit", "slow 90-degree arc around the subject at a constant radius", "medium"),
    "handheld": CameraMove("handheld", "restrained documentary handheld movement; no excessive shake"),
    "gimbal": CameraMove("gimbal", "fluid stabilized gimbal tracking; smooth operator movement"),
    "aerial": CameraMove("aerial", "smooth aerial tracking with controlled banking and a stable horizon", "medium"),
    "whip": CameraMove("whip-pan", "brief fast whip-pan that settles cleanly on the target", "high"),
    "overhead": CameraMove("overhead", "high overhead camera looking straight down with a slow controlled drift"),
}

LENS_LOOKS = {
    "wide": LensLook("wide", 24, "24mm wide cinema-lens look, deep spatial context, controlled edge distortion"),
    "normal": LensLook("normal", 35, "35mm natural perspective, balanced subject and environment"),
    "portrait": LensLook("portrait", 50, "50mm natural perspective, controlled shallow depth of field"),
    "telephoto": LensLook("telephoto", 85, "85mm telephoto compression, isolate the subject from the background"),
    "broadcast": LensLook("broadcast", 70, "broadcast sports telephoto look, fast readable action and clear subject separation"),
    "macro": LensLook("macro", 100, "100mm macro detail, shallow focus on the key object"),
}

# Sport profiles describe visual coverage and safe continuity cues, not rules or live data.
SPORT_DIRECTORS = {
    "basketball": {
        "terms": ("basketball", "hoops", "dunk", "layup", "three-pointer"),
        "action": "show readable footwork, ball-hand coordination, takeoff and landing; preserve court markings and player identity",
        "moves": ("track", "follow", "telephoto", "overhead"),
        "coverage": ("wide half-court establishing view", "sideline tracking medium shot", "telephoto rim-side finish", "overhead tactical court view"),
    },
    "american_football": {
        "terms": ("american football", "nfl", "quarterback", "touchdown", "gridiron"),
        "action": "preserve field orientation, player spacing, ball possession and believable blocking; keep the ball visible during the play",
        "moves": ("aerial", "track", "telephoto", "follow"),
        "coverage": ("high wide formation view", "sideline tracking play coverage", "telephoto receiver or quarterback detail", "end-zone finish"),
    },
    "soccer": {
        "terms": ("soccer", "football match", "footballer", "goalkeeper", "penalty kick"),
        "action": "preserve pitch orientation, team kit identity, ball position and plausible foot-to-ball contact; show the full scoring action",
        "moves": ("aerial", "track", "follow", "telephoto"),
        "coverage": ("wide tactical pitch view", "sideline tracking run", "low field-level ball follow", "telephoto goalmouth finish"),
    },
    "baseball": {
        "terms": ("baseball", "pitcher", "batter", "home run", "baseball game"),
        "action": "keep pitcher, batter, ball flight and base paths spatially coherent; show a readable pitch, swing and result",
        "moves": ("locked", "telephoto", "pan", "follow"),
        "coverage": ("center-field locked pitching view", "home-plate batter close-up", "smooth pan tracking ball flight", "wide base-running finish"),
    },
    "hockey": {
        "terms": ("ice hockey", "hockey", "slapshot", "goalie", "puck"),
        "action": "keep puck visibility, skating direction, rink markings and player spacing coherent; avoid duplicated sticks or limbs",
        "moves": ("track", "follow", "telephoto", "overhead"),
        "coverage": ("high wide rink view", "low boards-side tracking", "telephoto puck and goalie view", "overhead zone-play view"),
    },
    "tennis": {
        "terms": ("tennis", "serve", "forehand", "backhand", "tennis match"),
        "action": "preserve court geometry, player positions, racket grip and ball trajectory; show contact and recovery footwork",
        "moves": ("locked", "track", "telephoto", "pan"),
        "coverage": ("baseline wide master", "sideline lateral rally track", "telephoto racket-ball contact", "player reaction close-up"),
    },
    "motorsport": {
        "terms": ("motorsport", "formula 1", "f1 race", "race car", "racing car", "motogp"),
        "action": "preserve vehicle identity, racing direction, track boundaries and relative positions; show plausible tire contact and cornering",
        "moves": ("aerial", "track", "pan", "follow"),
        "coverage": ("wide circuit establishing view", "long-lens panning pass", "low trackside follow", "aerial corner exit reveal"),
    },
    "combat_sport": {
        "terms": ("boxing", "mma", "mixed martial arts", "kickboxing", "wrestling match"),
        "action": "keep both athletes' anatomy, stance, guard, distance and ring orientation consistent; choreograph readable non-graphic sporting exchanges",
        "moves": ("track", "gimbal", "telephoto", "handheld"),
        "coverage": ("wide ring or cage master", "balanced lateral tracking two-shot", "medium close-up of defensive footwork", "referee-safe wide resolution"),
    },
    "gymnastics": {
        "terms": ("gymnastics", "gymnast", "floor routine", "balance beam", "vault"),
        "action": "preserve apparatus geometry, athlete anatomy, takeoff, rotation and controlled landing; maintain full-body visibility",
        "moves": ("track", "follow", "locked", "telephoto"),
        "coverage": ("wide apparatus establishing view", "full-body lateral tracking", "controlled telephoto skill detail", "stable landing and finish"),
    },
    "skateboarding": {
        "terms": ("skateboard", "skateboarding", "skater", "halfpipe", "skate park"),
        "action": "preserve board-foot contact, wheel geometry, obstacle layout and landing mechanics; keep the entire trick in frame",
        "moves": ("follow", "track", "gimbal", "aerial"),
        "coverage": ("wide park establishing view", "low gimbal follow approach", "side tracking trick in full frame", "wide landing and roll-away"),
    },
    "track_field": {
        "terms": ("track and field", "sprinter", "100 meter", "hurdles", "long jump", "pole vault"),
        "action": "preserve lane markings, running direction, stride mechanics and finish-line geometry; avoid changing athlete identity",
        "moves": ("track", "follow", "telephoto", "pan"),
        "coverage": ("wide lanes establishing view", "parallel sprint tracking", "telephoto effort detail", "finish-line wide view"),
    },
}

def detect_sport(prompt: str) -> Optional[str]:
    text = prompt.casefold()
    matches = []
    for sport, profile in SPORT_DIRECTORS.items():
        for term in profile["terms"]:
            if term in text:
                matches.append((len(term), sport))
    return max(matches)[1] if matches else None


def direct_sports_action(prompt: str, shot_index: int = 0) -> str:
    """Append deterministic sport-specific shot direction; leave non-sport prompts unchanged."""
    sport = detect_sport(prompt)
    if sport is None:
        return prompt
    profile = SPORT_DIRECTORS[sport]
    beat = shot_index % len(profile["coverage"])
    coverage = profile["coverage"][beat]
    move_key = profile["moves"][beat]
    move = CAMERA_MOVES.get(move_key)
    lens = LENS_LOOKS.get(move_key)
    move_text = move.instruction if move else "controlled stabilized camera movement"
    lens_text = lens.instruction if lens else LENS_LOOKS["broadcast"].instruction
    return (
        f"{prompt}. Sports cinematography: {coverage}; {move_text}; {lens_text}. "
        f"{profile['action']}. One continuous readable sporting action, realistic biomechanics, "
        "consistent uniforms and equipment, coherent field or court geography, stable screen direction, "
        "no jump cuts or duplicated athletes."
    )
