# Documentary camera and editorial direction

PXL-2000 supports broad documentary camera grammars as prompt-level direction. These are not endorsements, official broadcaster presets, or claims to reproduce a particular production's proprietary style. They translate the requested documentary format into shot coverage, camera behavior, lens language, pacing and factual guardrails.

## Public-television / PBS-style documentary

- Patient establishing wides that explain where the story takes place.
- Stable, eye-level interviews with clean headroom and natural backgrounds.
- Observational medium shots and close inserts of meaningful work, artifacts and environments.
- Slow, motivated push-ins and pull-backs; restrained pans; mostly locked tripod.
- Natural motivated lighting, readable geography, measured pacing and clear explanatory context.
- Distinguish verified facts, testimony, archival material and illustrative reenactments. Never invent quotations or archival evidence.

## Natural-history / National Geographic-style documentary

- Habitat-first establishing views; show the animal in its ecosystem before detail coverage.
- Long-lens observation from respectful distance, patient locked shots and carefully motivated tracking.
- Macro inserts for biological detail; aerial/elevated views to restore habitat geography.
- Natural light, weather and environmental sound continuity.
- Preserve plausible anatomy and behavior. Do not stage or fabricate animal interactions and present them as wild observations.

## Human-interest / Reader's Digest-style documentary

- Character-led scene setting: home, workplace, community and daily routines.
- Warm but natural practical light; conversational eye-level interviews.
- Close observational details of hands, objects, gestures and meaningful work.
- Restrained handheld or gentle follow shots for intimacy; stable interview coverage.
- Empathetic, accessible storytelling without sensationalizing hardship or manufacturing testimony.

## Investigative documentary

- Locked establishing frames of relevant locations and institutions.
- Neutral interview coverage; deliberate inserts of producer-supplied documents and artifacts.
- Top-down evidence detail and measured push-ins, without implying guilt through camera treatment.
- Clearly distinguish allegations, verified facts and unresolved claims. Protect private information and never fabricate evidence or sources.

## Historical and biographical documentary

- Period-aware establishing locations and sourced artifacts.
- Stable interviews and careful close-ups of photographs, documents and objects.
- Slow lateral moves across relevant environments; restrained archival transitions.
- Identify archival footage and reenactments. Do not invent dates, quotations, archival images or historical claims.

## Coverage sequence

The director rotates through a four-beat coverage pattern per shot:
1. Establish geography and context.
2. Observe a person, animal or event at a useful working distance.
3. Show a meaningful detail or piece of evidence.
4. Reconnect the subject to the wider place or story.

The pattern is a planning aid. Editors may reorder, omit or extend shots according to the real story and available footage.

## API

```python
from pxl2000.cinematography import (
    detect_documentary,
    direct_documentary_action,
)

profile = detect_documentary("PBS documentary about a rural library")
prompt = direct_documentary_action(
    "PBS documentary about a rural library",
    shot_index=0,
)
```

Profiles currently include `public_broadcast`, `natural_history`, `human_interest`, `investigative` and `historical`. They are deterministic prompt enrichments. They do not provide interview transcription, fact checking, source verification, wildlife behavior simulation, or physical camera control. A real documentary must be grounded in authentic footage, sourced facts, permissions and editorial review.

## Factual and ethical constraints

- Never invent interview dialogue, quotes, statistics, sources, archival footage, dates or real-world events.
- Never present generated reenactments or illustrative imagery as authentic documentary footage.
- Label synthetic or illustrative shots in production metadata and, where appropriate, in the finished program.
- Obtain consent and rights for identifiable people, private locations, archival material, music and supplied footage.
- Protect vulnerable subjects and private information.
- Human editorial review is mandatory for factual claims and sensitive stories.
