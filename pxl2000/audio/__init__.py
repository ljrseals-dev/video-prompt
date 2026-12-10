"""Audio production planning primitives; no audio synthesis or mixing is performed."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from typing import List, Optional


@dataclass
class AudioTrack:
    track_id: str
    kind: str
    source_path: Optional[str] = None
    start_s: float = 0.0
    gain_db: float = 0.0
    muted: bool = False
    ducking_group: Optional[str] = None
    language: Optional[str] = None

    def validate(self) -> None:
        if not self.track_id.strip() or self.kind not in {
            "dialogue", "narration", "ambience", "foley", "music", "effects"
        }:
            raise ValueError("audio track requires an id and supported kind")
        if self.start_s < 0:
            raise ValueError("audio start_s must be non-negative")


@dataclass
class AudioPlan:
    tracks: List[AudioTrack] = field(default_factory=list)
    sample_rate: int = 48000
    target_loudness_lufs: Optional[float] = None
    true_peak_limit_dbtp: Optional[float] = None

    def add_track(self, track: AudioTrack) -> None:
        track.validate()
        if any(existing.track_id == track.track_id for existing in self.tracks):
            raise ValueError("audio track id must be unique")
        self.tracks.append(track)

    def validate(self) -> None:
        if self.sample_rate not in {44100, 48000, 96000}:
            raise ValueError("unsupported audio sample rate")
        for track in self.tracks:
            track.validate()

    def to_json(self) -> str:
        self.validate()
        return json.dumps(asdict(self), indent=2, sort_keys=True)


__all__ = ["AudioPlan", "AudioTrack"]
