import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pxl2000.video.settings import PRESETS, CameraSettings  # noqa: E402


@pytest.fixture
def tiny(monkeypatch):
    """A 320x180 broadcast-style preset so tests stay fast."""
    monkeypatch.setitem(PRESETS, "tiny", CameraSettings(preset="tiny", width=320, height=180))
    monkeypatch.setitem(PRESETS, "tiny_dual", CameraSettings(preset="tiny_dual", width=320,
                                                              height=180, record_cassette=True))
    return "tiny"


def probe(path):
    import json
    import subprocess
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json",
                          str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)
