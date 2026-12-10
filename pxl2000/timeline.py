"""Edit decision list primitives; media rendering remains a separate backend task."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from typing import List, Optional


@dataclass
class TimelineClip:
    shot_id: str
    source_path: str
    timeline_start_s: float
    source_in_s: float
    duration_s: float
    track: str = "video"
    transition_in: Optional[str] = None
    transition_out: Optional[str] = None

    def validate(self) -> None:
        if not self.shot_id.strip() or not self.source_path.strip() or not self.track.strip():
            raise ValueError("clip requires shot, source and track")
        if min(self.timeline_start_s, self.source_in_s) < 0 or self.duration_s <= 0:
            raise ValueError("clip times must be non-negative and duration positive")


@dataclass
class EditTimeline:
    clips: List[TimelineClip] = field(default_factory=list)
    version: int = 1

    def add_clip(self, clip: TimelineClip) -> None:
        clip.validate()
        if any(item.shot_id == clip.shot_id and item.track == clip.track for item in self.clips):
            raise ValueError("shot already exists on this track")
        self.clips.append(clip)
        self.clips.sort(key=lambda item: (item.timeline_start_s, item.track, item.shot_id))

    def duration_s(self) -> float:
        return max((c.timeline_start_s + c.duration_s for c in self.clips), default=0.0)

    def to_json(self) -> str:
        for clip in self.clips:
            clip.validate()
        return json.dumps(asdict(self), indent=2, sort_keys=True)
