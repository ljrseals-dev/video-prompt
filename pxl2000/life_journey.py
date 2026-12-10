"""Life-journey and first-person POV direction for a consistent young adult protagonist."""
from __future__ import annotations
from typing import Optional

LIFE_JOURNEY_DIRECTORS = {
    "church": {
        "terms": ("church pew", "church service", "sitting in church", "fifth row", "sixth row", "church congregation", "at church"),
        "approach": "respectful first-person congregational viewpoint from a seated young Black man's eye level, approximately the fifth or sixth pew row",
        "coverage": ("seated eye-level view over the pew ahead toward the pulpit and choir, hands resting naturally in frame",
                     "gentle head turn across the congregation with believable seated perspective and reverent attention",
                     "view toward the pulpit during the sermon, with natural room acoustics implied but no invented sermon quotation",
                     "quiet closing view of the sanctuary and stained-glass light from the same seated position"),
        "guardrails": "portray a specific individual rather than a racial stereotype; keep worship respectful and avoid inventing doctrine, scripture quotations or a real church identity",
    },
    "school": {
        "terms": ("school", "high school", "classroom", "graduation", "college", "university", "campus", "master's", "masters degree", "phd", "doctoral", "dissertation", "research lab"),
        "approach": "grounded educational coming-of-age sequence with the same protagonist, believable age progression and authentic academic environments",
        "coverage": ("first-person desk-level classroom view with notebook, hands and teacher area in natural focus",
                     "over-shoulder study view with books, laptop and handwritten notes, no readable fabricated credentials",
                     "campus walk or laboratory/research workspace with plausible equipment and collaborative activity",
                     "graduation or dissertation milestone shown with restrained documentary framing and accurate academic regalia only when specified"),
        "guardrails": "show education as earned progression without implying a real degree, institution or credential; keep dates, school names and research claims fictional unless supplied by the user",
    },
    "work": {
        "terms": ("at work", "work", "workplace", "professional work", "career", "office", "job site", "meeting", "colleague"),
        "approach": "observational first-person professional life with purposeful, competent work and natural interaction",
        "coverage": ("first-person arrival and workspace orientation with hands and tools visible",
                     "over-shoulder task view showing the work process without exposing private screens or records",
                     "medium collaborative exchange with colleagues, natural eye lines and respectful body language",
                     "end-of-day wide frame showing completed work and transition out of the workspace"),
        "guardrails": "avoid fabricated employer branding, confidential information, credentials or claims of professional authority",
    },
    "home_studio": {
        "terms": ("home studio", "music studio", "recording studio", "creative studio", "my studio", "at home creating", "producer studio"),
        "approach": "intimate first-person home-studio workflow that feels lived-in, organized and creatively focused",
        "coverage": ("first-person entry into the studio, revealing desk, monitors, instruments and acoustic treatment",
                     "hands-on close view of keyboard, controller, camera, notebook or workstation in use",
                     "over-shoulder creative session with meters and software kept generic and legible without fake brand claims",
                     "wide late-session view of the finished creative space, warm practical lighting and personal details"),
        "guardrails": "do not invent released works, endorsements, software ownership or technical results; keep screen content fictional and non-sensitive",
    },
    "basketball_pov": {
        "terms": ("first person dunk", "first-person dunk", "pov dunk", "basketball pov", "my dunk", "slam dunk pov", "dunking"),
        "approach": "athletic first-person basketball camera at a believable player's eye and chest height, preserving ball control, approach path and rim geometry",
        "coverage": ("first-person dribble advancing from the wing with the ball entering frame at a consistent cadence",
                     "first-person drive toward the lane, defender spacing and hoop remaining spatially coherent",
                     "takeoff and dunk from the player's POV, hands and ball tracking continuously to the rim with plausible reach and body mechanics",
                     "landing and turn back toward the court from a stable first-person view, with no impossible camera teleport"),
        "guardrails": "preserve plausible biomechanics, ball continuity, rim scale and court geometry; do not depict dangerous stunts as instruction or claim a real athlete is shown",
    },
    "military_training": {
        "terms": ("military specialized", "military specialty", "military training", "specialized military", "service member", "military career", "special operations", "tactical training"),
        "approach": "respectful, non-operational military service and specialist-training documentary coverage, emphasizing discipline, study, teamwork and duty",
        "coverage": ("first-person preparation and equipment inspection in a controlled training setting",
                     "medium view of classroom instruction, technical study or supervised physical training",
                     "team coordination exercise with safe, non-combat training props and clear instructor oversight",
                     "quiet closing portrait or return-to-barracks/home transition emphasizing reflection and service"),
        "guardrails": "keep tactics, weapons employment, breaching, targeting, evasion and operational procedures non-instructional and high-level; no real unit insignia or classified details unless authorized; do not imply the protagonist served in a real unit",
    },
    "christian_templar": {
        "terms": ("warrior for christ", "christ templar", "christian templar", "templar", "knight templar", "faith warrior", "armor of god"),
        "approach": "symbolic Christian-knightly visual allegory: a modern man of faith represented through service, courage, humility and protection rather than violence",
        "coverage": ("quiet first-person view of a cross, open Bible and morning light in a personal study",
                     "medium cinematic portrait in historically inspired, non-combat Templar-style mantle or simple cross insignia, clearly presented as costume and allegory",
                     "symbolic act of service such as helping a neighbor, mentoring a student or volunteering, with no weapon use",
                     "wide contemplative closing image at sunrise, armor set aside and focus on faith, family and peaceful responsibility"),
        "guardrails": "keep the imagery explicitly fictional or symbolic, not a claim of historical membership or authority; no religious supremacy or persecution; no extremist symbolism; no glorification of violence; respect other faiths",
    },
}

def detect_life_journey(prompt: str) -> Optional[str]:
    """Return the strongest matching life-journey profile."""
    text = prompt.casefold()
    matches = [(len(term), name) for name, profile in LIFE_JOURNEY_DIRECTORS.items()
               for term in profile["terms"] if term in text]
    return max(matches)[1] if matches else None

def detect_life_journey_profiles(prompt: str) -> list[str]:
    """Return all matched stages in the intended chronological story order."""
    text = prompt.casefold()
    order = ("church", "school", "work", "home_studio", "basketball_pov",
             "military_training", "christian_templar")
    matched = []
    for name in order:
        if any(term in text for term in LIFE_JOURNEY_DIRECTORS[name]["terms"]):
            matched.append(name)
    return matched

def direct_life_journey_action(prompt: str, shot_index: int = 0) -> str:
    """Append one continuous textbook POV beat and identity/safety guardrails.

    If a prompt names several life stages, successive shots advance through those
    stages chronologically. A single-stage prompt instead cycles that stage's coverage.
    """
    matched = detect_life_journey_profiles(prompt)
    if not matched:
        return prompt
    name = matched[shot_index % len(matched)]
    profile = LIFE_JOURNEY_DIRECTORS[name]
    beat = (shot_index // len(matched)) % len(profile["coverage"])
    identity = ("Maintain one consistent young Black male protagonist across the life arc: "
                "stable facial identity, natural skin tone, hair and build continuity; age progression "
                "only where the timeline calls for it; authentic individual style, never racial caricature. ")
    pov = ("Use first-person POV where requested, with natural hands/forearms, believable eye height, "
           "body motion, lens perspective and spatial continuity; use restrained observational coverage "
           "for moments that cannot be shown credibly in first person. ")
    return (f"{prompt}. Life-journey field-guide direction ({name}): {profile['approach']}. "
            f"{profile['coverage'][beat]}. {identity}{pov}{profile['guardrails']}. "
            "Preserve wardrobe, age, props, geography, lighting and chronology between connected scenes.")
