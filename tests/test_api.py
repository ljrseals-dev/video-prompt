import threading
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from pxl2000.config import StudioConfig
from pxl2000.generation.base import GenClip, VideoBackend
from pxl2000.generation.procedural import ProceduralBackend
from pxl2000.service.api import create_app
from pxl2000.studio import Studio


def make_client(tmp_path, backend=None, **cfg_kw):
    cfg = StudioConfig(home=tmp_path / "home", max_seconds=10, **cfg_kw)
    studio = Studio(backend or ProceduralBackend(), cfg=cfg)
    return TestClient(create_app(studio)), cfg


def wait(client, jid, want=("done", "failed", "cancelled"), timeout=60, headers=None):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/v1/videos/{jid}", headers=headers).json()
        if j["status"] in want:
            return j
        time.sleep(0.05)
    raise AssertionError(f"timeout, last status {j['status']}")


def test_full_job_lifecycle_and_downloads(tiny, tmp_path):
    c, _ = make_client(tmp_path)
    r = c.post("/v1/videos", json={"prompt": "a kettle on a stove", "duration_s": 1,
                                   "preset": "tiny_dual", "seed": 3})
    assert r.status_code == 202
    jid = r.json()["id"]
    j = wait(c, jid)
    assert j["status"] == "done", j
    assert set(j["files"]) == {"master", "cassette", "sidecar"}
    assert j["plan"]["seed"] == 3 and j["timings"]["total_s"] > 0
    mp4 = c.get(j["files"]["master"])
    assert mp4.status_code == 200 and mp4.headers["content-type"] == "video/mp4"
    assert mp4.content[4:8] == b"ftyp"
    assert c.get(j["files"]["sidecar"]).json()["plan"]["shots"]


def test_supplied_plan_skips_planner(tiny, tmp_path):
    c, _ = make_client(tmp_path)
    plan = {"preset": "tiny", "aspect": "16:9", "shots": [
        {"prompt": "one", "duration_s": 0.5}, {"prompt": "two", "duration_s": 0.5, "light_level": 0.1}]}
    jid = c.post("/v1/videos", json={"prompt": "ignored", "plan": plan}).json()["id"]
    j = wait(c, jid)
    assert j["status"] == "done" and [s["prompt"] for s in j["plan"]["shots"]] == ["one", "two"]


@pytest.mark.parametrize("body,needle", [
    ({"prompt": ""}, None),
    ({"prompt": "x" * 2001}, None),
    ({"prompt": "x", "preset": "nope"}, "unknown preset"),
    ({"prompt": "x", "duration_s": 99}, "exceeds"),
    ({"prompt": "x", "duration_s": -1}, None),
    ({"prompt": "x", "aspect": "21:9"}, None),
    ({"prompt": "x", "plan": {"shots": [{"prompt": "a", "duration_s": 99}]}}, None),
    ({"prompt": "x", "plan": {"preset": "bogus", "shots": [{"prompt": "a", "duration_s": 1}]}}, "unknown preset"),
])
def test_bad_requests_are_422(tmp_path, body, needle):
    c, _ = make_client(tmp_path)
    r = c.post("/v1/videos", json=body)
    assert r.status_code == 422
    if needle:
        assert needle in r.text


def test_unknown_job_and_file_are_404_and_no_path_traversal(tiny, tmp_path):
    c, _ = make_client(tmp_path)
    assert c.get("/v1/videos/" + "0" * 32).status_code == 404
    jid = c.post("/v1/videos", json={"prompt": "x", "duration_s": 0.5, "preset": "tiny"}).json()["id"]
    wait(c, jid)
    assert c.get(f"/v1/videos/{jid}/files/job").status_code == 404          # job.json not exposed
    assert c.get(f"/v1/videos/{jid}/files/..%2F..%2Fetc%2Fpasswd").status_code == 404
    assert c.get(f"/v1/videos/{jid}/files/cassette").status_code == 404     # not produced


def test_api_key_enforced_but_health_is_open(tmp_path):
    c, _ = make_client(tmp_path, api_key="s3cret")
    assert c.get("/v1/health").status_code == 200
    assert c.post("/v1/videos", json={"prompt": "x"}).status_code == 401
    assert c.post("/v1/videos", json={"prompt": "x"}, headers={"X-API-Key": "wrong"}).status_code == 401
    assert c.get("/v1/presets").status_code == 401
    ok = c.post("/v1/videos", json={"prompt": "x", "duration_s": 0.5, "preset": "pxl2000"},
                headers={"X-API-Key": "s3cret"})
    assert ok.status_code == 202
    wait(c, ok.json()["id"], headers={"X-API-Key": "s3cret"})


def test_health_flags_test_pattern_backend(tmp_path):
    c, _ = make_client(tmp_path)
    h = c.get("/v1/health").json()
    assert h["backend"]["name"] == "procedural" and "test-pattern" in h["warning"]


class SlowBackend(VideoBackend):
    name, max_shot_s = "slow", 10.0

    def __init__(self):
        self.started = threading.Event()

    def native_size(self, aspect):
        return (160, 90)

    def generate(self, req):
        def frames():
            for i in range(10_000):
                self.started.set()
                time.sleep(0.01)
                yield np.full((90, 160, 3), 100, np.uint8)
        return GenClip(frames=frames(), fps=24.0)


def test_cancel_running_job_and_queue_continues(tiny, tmp_path):
    be = SlowBackend()
    c, cfg = make_client(tmp_path, backend=be)
    jid = c.post("/v1/videos", json={"prompt": "slow", "duration_s": 5, "preset": "tiny"}).json()["id"]
    assert be.started.wait(10)
    assert c.delete(f"/v1/videos/{jid}").status_code == 200
    j = wait(c, jid)
    assert j["status"] == "cancelled"
    assert not [p for p in (cfg.home / "jobs" / jid).iterdir() if p.suffix == ".mp4"]
    assert c.delete(f"/v1/videos/{jid}").status_code == 409
    # the worker is free again
    be2 = c.post("/v1/videos", json={"prompt": "again", "duration_s": 0.5, "preset": "tiny"}).json()["id"]
    be.started.clear()
    c.delete(f"/v1/videos/{be2}")
    wait(c, be2)


def test_failed_job_reports_error_not_500(tiny, tmp_path):
    class Boom(SlowBackend):
        def generate(self, req):
            raise RuntimeError("CUDA out of memory")

    c, _ = make_client(tmp_path, backend=Boom())
    jid = c.post("/v1/videos", json={"prompt": "x", "duration_s": 1, "preset": "tiny"}).json()["id"]
    j = wait(c, jid)
    assert j["status"] == "failed" and "CUDA out of memory" in j["error"]


def test_jobs_survive_restart_and_running_ones_are_marked_interrupted(tiny, tmp_path):
    c, cfg = make_client(tmp_path)
    jid = c.post("/v1/videos", json={"prompt": "x", "duration_s": 0.5, "preset": "tiny"}).json()["id"]
    wait(c, jid)
    # simulate a crash mid-run
    store = c.app.state.store
    store.update(jid, status="generating")
    c2, _ = make_client(tmp_path)            # same home dir = new process
    j = c2.get(f"/v1/videos/{jid}").json()
    assert j["status"] == "interrupted" and "restarted" in j["error"]


def test_presets_endpoint(tmp_path):
    c, _ = make_client(tmp_path)
    p = c.get("/v1/presets").json()
    assert p["pxl2000"]["look"] == "heritage" and p["broadcast"]["width"] == 1920


def test_prompt_inferred_long_duration_obeys_server_budget(tmp_path):
    c, _ = make_client(tmp_path)
    response = c.post("/v1/videos", json={"prompt": "make a long video of a red fox"})
    assert response.status_code == 422
    assert "90s exceeds" in response.text
