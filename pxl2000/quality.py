"""Technical media checks; perceptual/semantic QA is intentionally not fabricated."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
import subprocess
from typing import Dict, List, Optional


@dataclass
class QualityCheck:
    name: str
    status: str
    detail: str


@dataclass
class QualityReport:
    target_path: str
    checks: List[QualityCheck] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(item.status == "pass" for item in self.checks)

    def to_dict(self) -> dict:
        return asdict(self)


def inspect_media(path: str, ffprobe: str = "ffprobe") -> QualityReport:
    """Run local ffprobe when installed; report NOT_RUN rather than guessing."""
    report = QualityReport(target_path=path)
    target = Path(path)
    if not target.is_file():
        report.checks.append(QualityCheck("file_exists", "fail", "Output file does not exist"))
        return report
    report.checks.append(QualityCheck("file_exists", "pass", "Output file exists"))
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
             "-of", "json", str(target)],
            check=False, capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        report.checks.append(QualityCheck("ffprobe", "not_run", str(exc)))
        return report
    if result.returncode != 0:
        report.checks.append(QualityCheck("ffprobe", "fail", result.stderr.strip() or "ffprobe failed"))
        return report
    report.checks.append(QualityCheck("ffprobe", "pass", result.stdout))
    return report
