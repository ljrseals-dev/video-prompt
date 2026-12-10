"""Photojournalism field-guide prompt direction for factual, non-deceptive video."""
from __future__ import annotations
from typing import Optional

PHOTOJOURNALISM_DIRECTORS = {
    "insurance_documentation": {
        "terms": ("insurance claim", "insurance company", "insurance investigation", "property damage claim", "claims adjuster", "insurance photos"),
        "approach": "neutral insurance documentation photojournalism: accurately show property, object and incident context with clear scale",
        "coverage": ("wide context frame establishing property and surrounding conditions", "medium frame documenting affected area relative to intact surroundings", "close detail with scale reference and neutral color", "returning wide frame preserving orientation and location context"),
        "guardrails": "do not stage, exaggerate, conceal or digitally alter damage; generated scenes are never claim evidence; preserve capture date, source and consent; redact policy identifiers and private data",
    },
    "investigative_reporting": {
        "terms": ("investigative reporting", "investigative journalism", "public records investigation", "watchdog investigation", "accountability reporting"),
        "approach": "evidence-led investigative photojournalism with restrained observation and clear separation of fact, allegation and analysis",
        "coverage": ("wide establishing view of relevant public institution or location", "neutral interview medium shot with consistent eye-line", "top-down insert of verified producer-supplied records with private data redacted", "wide contextual scene reconnecting evidence to its public setting"),
        "guardrails": "never fabricate documents, quotations, sources, dates or evidence; label reenactments and generated illustrations; do not imply guilt through framing; protect confidential sources and private information",
    },
    "police_public_information": {
        "terms": ("police news", "police announcement", "police press conference", "police briefing", "law enforcement update", "public safety announcement", "police department"),
        "approach": "neutral public-information photojournalism showing official briefings and public-facing safety context",
        "coverage": ("wide press-briefing frame showing venue and podium", "balanced medium frame of spokesperson at briefing", "contextual exterior of public building or affected public area", "wide closing frame for public-information summary"),
        "guardrails": "attribute statements to named agency or speaker; distinguish preliminary reports from confirmed facts; do not identify private individuals, expose sensitive operational details or depict suspects as guilty; never fabricate badges, quotes, seals or statements",
    },
    "homicide_news": {
        "terms": ("homicide news", "murder investigation", "murder case", "fatal shooting news", "homicide investigation", "death investigation", "killing investigation"),
        "approach": "victim-centered, non-graphic crime-news photojournalism with restraint, dignity and careful attribution",
        "coverage": ("distant wide view of public street or neighborhood in ordinary context", "neutral reporter stand-up or official briefing frame", "verified non-graphic community context such as a public memorial", "wide community frame avoiding grief spectacle"),
        "guardrails": "no bodies, blood, wounds, weapons detail or graphic reenactment; do not identify victims or suspects unless verified and authorized; presume innocence; avoid motive speculation; protect families, minors and witnesses; label illustrative visuals",
    },
    "food_burger_photojournalism": {
        "terms": ("burger", "burgers", "hamburger", "cheeseburger", "burger restaurant", "burger kitchen"),
        "approach": "honest food photojournalism and service-feature photography with natural light, accurate scale and truthful presentation",
        "coverage": ("wide establishing view of restaurant counter or kitchen", "medium cook-at-work frame showing clean preparation", "close food detail of finished burger with realistic texture and proportions", "customer-service or table context frame"),
        "guardrails": "do not misrepresent ingredients, portion size, price, origin or food-safety practices; obtain permission for identifiable staff or customers; disclose composites or generated imagery",
    },
}

def detect_photojournalism(prompt: str) -> Optional[str]:
    """Return the most specific matching editorial profile."""
    text = prompt.casefold()
    matches = [(len(term), name) for name, profile in PHOTOJOURNALISM_DIRECTORS.items()
               for term in profile["terms"] if term in text]
    return max(matches)[1] if matches else None

def direct_photojournalism_action(prompt: str, shot_index: int = 0) -> str:
    """Append a textbook field-coverage beat and editorial safeguards."""
    name = detect_photojournalism(prompt)
    if name is None:
        return prompt
    profile = PHOTOJOURNALISM_DIRECTORS[name]
    beat = shot_index % len(profile["coverage"])
    return (f"{prompt}. Photojournalism field-guide direction ({name}): {profile['approach']}. "
            f"{profile['coverage'][beat]}. {profile['guardrails']}. Use available-light realism, "
            "accurate perspective, legible context, restrained color, consistent geography and "
            "caption-ready source metadata. No staged event presented as observed fact.")
