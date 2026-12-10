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


# Documentary profiles describe broad editorial and camera grammar, not affiliation
# with or reproduction of any broadcaster's proprietary production.
DOCUMENTARY_DIRECTORS = {
    "public_broadcast": {
        "terms": ("pbs", "public television", "public-broadcast documentary", "public broadcasting", "educational documentary"),
        "approach": "measured public-television documentary: evidence-led narration, patient observational coverage, clear geography, contextual interviews, archival material only when supplied or verified",
        "coverage": (
            "patient wide establishing shot that locates the subject in its real environment",
            "eye-level medium observational interview frame with clean headroom and natural background",
            "restrained close-up of hands, tools, documents or meaningful environmental detail",
            "slow contextual pull-back that reconnects the person to the wider community and place",
        ),
        "moves": ("locked", "locked", "push", "pull"),
        "lens": ("wide", "normal", "macro", "normal"),
        "guardrails": "calm pacing, natural motivated light, intelligible spatial geography, respectful distance, balanced context, no sensationalized reenactment, no invented quotations or archival evidence",
    },
    "natural_history": {
        "terms": ("national geographic", "nat geo", "natural history documentary", "wildlife documentary", "nature documentary", "planet earth style"),
        "approach": "cinematic natural-history field documentary: habitat-first storytelling, patient animal observation, ecological context, precise behavior coverage and environmental scale",
        "coverage": (
            "wide habitat establishing view with the animal small in its ecosystem",
            "long-lens observational profile of natural behavior from a respectful distance",
            "macro or telephoto insert of a biologically relevant detail without disturbing the subject",
            "slow aerial or elevated landscape reveal that restores habitat geography",
        ),
        "moves": ("locked", "follow", "locked", "aerial"),
        "lens": ("wide", "telephoto", "macro", "wide"),
        "guardrails": "natural light and weather continuity, realistic animal anatomy and behavior, patient observation, ethical non-intrusive camera distance, no staged interaction presented as wild behavior, no fabricated species facts or location claims",
    },
    "human_interest": {
        "terms": ("reader's digest", "readers digest", "human-interest documentary", "human interest story", "people documentary", "community documentary"),
        "approach": "warm character-led magazine documentary: accessible storytelling, intimate everyday observation, specific human details, concise contextual interviews and an empathetic but unsentimental point of view",
        "coverage": (
            "wide scene-setting view of the person's home, workplace or community",
            "intimate eye-level medium interview with comfortable conversational framing",
            "close observational detail of a meaningful daily task, object or gesture",
            "gentle follow shot accompanying the person through a familiar environment",
        ),
        "moves": ("locked", "locked", "push", "follow"),
        "lens": ("wide", "normal", "portrait", "normal"),
        "guardrails": "dignified representation, natural practical light, truthful context, no poverty or trauma spectacle, no invented testimony, no manipulative reaction inserts",
    },
    "investigative": {
        "terms": ("investigative documentary", "documentary investigation", "journalism documentary", "public-interest investigation"),
        "approach": "careful investigative documentary: evidence-centered visual storytelling, source-aware interviews, document and location inserts, neutral explanatory coverage",
        "coverage": (
            "locked wide establishing shot of the relevant institution or location",
            "neutral interview medium shot with stable eye-line and uncluttered background",
            "top-down insert of records or artifacts supplied by the producer, with sensitive details obscured",
            "slow measured push toward a verified piece of evidence or explanatory detail",
        ),
        "moves": ("locked", "locked", "overhead", "push"),
        "lens": ("wide", "normal", "macro", "normal"),
        "guardrails": "distinguish allegations from established facts, protect private information, do not fabricate documents, quotes, sources, dates or evidence, avoid implying guilt through camera treatment",
    },
    "historical": {
        "terms": ("historical documentary", "history documentary", "biographical documentary", "biography documentary", "oral history"),
        "approach": "context-rich historical documentary: period-aware locations and objects, measured interviews, clearly identified archival imagery and explanatory visual transitions",
        "coverage": (
            "wide location establishing shot that communicates period and geography",
            "steady interview portrait with respectful eye-line",
            "careful close-up of a sourced artifact, photograph or document",
            "slow lateral move across a historically relevant environment or supplied archive",
        ),
        "moves": ("locked", "locked", "push", "track"),
        "lens": ("wide", "normal", "macro", "normal"),
        "guardrails": "period-accurate details where verified, label reenactments, identify illustrative imagery, do not fabricate archival footage, quotations, dates or historical claims",
    },
}


def detect_documentary(prompt: str) -> Optional[str]:
    """Select the most specific documentary grammar requested by the prompt."""
    text = prompt.casefold()
    matches = []
    for profile_name, profile in DOCUMENTARY_DIRECTORS.items():
        for term in profile["terms"]:
            if term in text:
                matches.append((len(term), profile_name))
    if matches:
        return max(matches)[1]
    if "documentary" in text or "docuseries" in text:
        return "public_broadcast"
    return None


def direct_documentary_action(prompt: str, shot_index: int = 0) -> str:
    """Append documentary coverage, lens and ethical/evidentiary guardrails."""
    profile_name = detect_documentary(prompt)
    if profile_name is None:
        return prompt
    profile = DOCUMENTARY_DIRECTORS[profile_name]
    beat = shot_index % len(profile["coverage"])
    move = CAMERA_MOVES[profile["moves"][beat]]
    lens = LENS_LOOKS[profile["lens"][beat]]
    return (
        f"{prompt}. Documentary direction ({profile_name}): {profile['approach']}. "
        f"{profile['coverage'][beat]}; {move.instruction}; {lens.instruction}. "
        f"{profile['guardrails']}. Observational realism, coherent geography, natural sound perspective, "
        "consistent people and locations, no artificial camera flourish that obscures the evidence."
    )
