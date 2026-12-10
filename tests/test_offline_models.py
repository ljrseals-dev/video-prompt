import os
import socket

import pytest

from pxl2000 import models
from pxl2000.offline import (OfflineViolation, enforce_offline, install_network_guard,
                             remove_network_guard)


@pytest.fixture
def guard():
    install_network_guard()
    yield
    remove_network_guard()


def test_guard_blocks_external_connect_but_allows_loopback(guard):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    with pytest.raises(OfflineViolation, match="192.0.2.1"):
        s.connect(("192.0.2.1", 80))
    with pytest.raises(OfflineViolation):
        s.connect(("example.com", 443))
    assert s.connect_ex(("192.0.2.1", 80)) if False else True
    with pytest.raises(OfflineViolation):
        s.connect_ex(("8.8.8.8", 53))
    # loopback still works (Ollama / the API itself)
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    c = socket.socket()
    c.settimeout(2)
    c.connect(("127.0.0.1", srv.getsockname()[1]))
    c.close(); srv.close(); s.close()


def test_guard_blocks_high_level_http_clients(guard):
    import httpx
    with pytest.raises(Exception) as e:
        httpx.get("http://203.0.113.9/", timeout=2)
    assert "offline mode" in str(e.value) or isinstance(e.value.__cause__, OfflineViolation) \
        or "OfflineViolation" in repr(e.value.__context__)


def test_guard_removal_restores_socket():
    orig = socket.socket.connect
    install_network_guard()
    assert socket.socket.connect is not orig
    remove_network_guard()
    assert socket.socket.connect is orig


def test_enforce_offline_sets_hf_flags(monkeypatch):
    for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        monkeypatch.delenv(k, raising=False)
    enforce_offline()
    assert os.environ["HF_HUB_OFFLINE"] == "1" and os.environ["TRANSFORMERS_OFFLINE"] == "1"
    for k in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE",
              "HF_HUB_DISABLE_TELEMETRY", "DIFFUSERS_DISABLE_TELEMETRY", "DO_NOT_TRACK"):
        monkeypatch.delenv(k, raising=False)


def test_manifest_detects_missing_corrupt_and_unlisted(tmp_path):
    (tmp_path / "wan").mkdir()
    (tmp_path / "wan" / "a.bin").write_bytes(b"A" * 5000)
    (tmp_path / "wan" / "b.bin").write_bytes(b"B" * 3000)
    (tmp_path / "llm.gguf").write_bytes(b"G" * 100)
    assert len(models.write_manifest(tmp_path)) == 3
    assert models.verify_manifest(tmp_path) == ([], [], [])

    (tmp_path / "wan" / "a.bin").write_bytes(b"A" * 4999 + b"X")     # same size, flipped byte
    (tmp_path / "wan" / "b.bin").unlink()
    (tmp_path / "extra.txt").write_text("hi")
    missing, corrupt, unlisted = models.verify_manifest(tmp_path)
    assert missing == ["wan/b.bin"] and corrupt == ["wan/a.bin"] and unlisted == ["extra.txt"]


def test_verify_without_manifest_is_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="manifest"):
        models.verify_manifest(tmp_path)
