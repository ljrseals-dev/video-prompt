"""Explicit continuity state for characters, props, locations and shot geography."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional


@dataclass
class ContinuityEntity:
    entity_id: str
    kind: str
    description: str
    attributes: Dict[str, str] = field(default_factory=dict)
    reference_ids: List[str] = field(default_factory=list)

    def validate(self) -> None:
        if not self.entity_id.strip() or not self.kind.strip() or not self.description.strip():
            raise ValueError("continuity entity requires id, kind and description")


@dataclass
class ShotContinuity:
    shot_id: str
    scene_id: str
    entity_states: Dict[str, Dict[str, str]] = field(default_factory=dict)
    screen_direction: Optional[str] = None
    camera_side: Optional[str] = None
    lighting_direction: Optional[str] = None
    action_beat: Optional[str] = None


@dataclass
class ContinuityIssue:
    code: str
    shot_id: str
    entity_id: str
    detail: str


@dataclass
class ContinuityLedger:
    entities: Dict[str, ContinuityEntity] = field(default_factory=dict)
    shots: List[ShotContinuity] = field(default_factory=list)

    def add_entity(self, entity: ContinuityEntity) -> None:
        entity.validate()
        if entity.entity_id in self.entities:
            raise ValueError("entity_id already exists; update the existing entity explicitly")
        self.entities[entity.entity_id] = entity

    def record_shot(self, state: ShotContinuity) -> None:
        if not state.shot_id.strip() or not state.scene_id.strip():
            raise ValueError("shot_id and scene_id must be non-empty")
        if any(item.shot_id == state.shot_id for item in self.shots):
            raise ValueError("shot_id already recorded")
        unknown = set(state.entity_states) - set(self.entities)
        if unknown:
            raise ValueError("unknown continuity entities: " + ", ".join(sorted(unknown)))
        self.shots.append(state)

    def check_required_entities(self) -> List[ContinuityIssue]:
        """Report missing entity state; does not infer visual identity from generated frames."""
        issues: List[ContinuityIssue] = []
        for shot in self.shots:
            for entity_id in self.entities:
                if entity_id not in shot.entity_states:
                    issues.append(ContinuityIssue(
                        "missing_entity_state", shot.shot_id, entity_id,
                        "No explicit state recorded for this entity in the shot"))
        return issues

    def to_dict(self) -> dict:
        return {
            "entities": {key: asdict(value) for key, value in self.entities.items()},
            "shots": [asdict(value) for value in self.shots],
        }
