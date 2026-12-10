"""Serializable storyboard primitives; this module does not generate images or video."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from typing import Any, Dict, List, Optional


@dataclass
class ShotCard:
    """One stable, editable shot in a sequence."""
    shot_id: str
    prompt: str
    duration_s: float
    order: int
    scene_id: str = "scene-001"
    shot_size: str = "wide"
    angle: str = "eye_level"
    camera_move: str = "locked"
    lens_mm: Optional[float] = None
    focus_target: Optional[str] = None
    lighting: Optional[str] = None
    reference_ids: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    approved: bool = False

    def validate(self) -> None:
        if not self.shot_id.strip() or not self.prompt.strip():
            raise ValueError("shot_id and prompt must be non-empty")
        if self.duration_s <= 0:
            raise ValueError("duration_s must be positive")
        if self.order < 0:
            raise ValueError("order must be non-negative")
        if self.lens_mm is not None and self.lens_mm <= 0:
            raise ValueError("lens_mm must be positive")


@dataclass
class Storyboard:
    """A project storyboard with stable shot IDs and explicit approval state."""
    title: str
    shots: List[ShotCard] = field(default_factory=list)
    version: int = 1
    metadata: Dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.title.strip() or self.version < 1:
            raise ValueError("storyboard requires a title and positive version")
        ids = [shot.shot_id for shot in self.shots]
        if len(ids) != len(set(ids)):
            raise ValueError("shot_id values must be unique")
        for shot in self.shots:
            shot.validate()
        orders = [shot.order for shot in self.shots]
        if len(orders) != len(set(orders)):
            raise ValueError("shot order values must be unique")

    def ordered_shots(self) -> List[ShotCard]:
        self.validate()
        return sorted(self.shots, key=lambda shot: shot.order)

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)

    @classmethod
    def from_shot_plan(cls, plan: Any) -> "Storyboard":
        """Convert the existing validated ShotPlan into editable stable shot cards."""
        cards = []
        for index, shot in enumerate(plan.shots):
            cards.append(ShotCard(
                shot_id=f"shot-{index + 1:03d}",
                prompt=shot.prompt,
                duration_s=float(shot.duration_s),
                order=index,
                notes=[shot.note] if getattr(shot, "note", "") else [],
            ))
        board = cls(title=str(getattr(plan, "title", "untitled")), shots=cards,
                    metadata={
                        "preset": getattr(plan, "preset", None),
                        "aspect": getattr(plan, "aspect", None),
                        "seed": getattr(plan, "seed", None),
                    })
        board.validate()
        return board

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Storyboard":
        shots = [ShotCard(**item) for item in data.get("shots", [])]
        board = cls(title=data["title"], shots=shots,
                    version=data.get("version", 1), metadata=data.get("metadata", {}))
        board.validate()
        return board

    @classmethod
    def from_json(cls, content: str) -> "Storyboard":
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("storyboard JSON root must be an object")
        return cls.from_dict(data)
