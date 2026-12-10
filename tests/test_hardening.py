import json
import shutil
import time
from collections import namedtuple

import pytest
from fastapi.testclient import TestClient

from pxl2000.config import StudioConfig
from pxl2000.generation.diffusers_backend import DiffusersBackend
from pxl2000.generation.procedural import ProceduralBackend
from pxl2000.generation.profiles import PROFILES
from pxl2000.service.api import create_app
from pxl2000.service.jobs import JobStore
from pxl2000.studio import Studio

from test_api import SlowBackend, make_client, wait

Usage = namedtuple("Usage", "total used free")


def _finished_job(store, status="done", age_s=0.0):
    job = store.new({"prompt": "x"})
    jid = job["id"]
    (store.job_dir(jid) / "clip_master.mp4").write_bytes(b"x" * 1000)
    store.update(jid, status=status)
    store._jobs[jid]["finished"] = time.time() - age_s
    store._persist(store._jobs[jid])
    return jid


def test_purge_removes_only_old_finished_jobs_and_their_files(tmp_path):
    s = JobStore(tmp_path)
    old = _finished_job(s, "done", age_s=100 * 3600)
    old_failed = _finished_job(s, "failed", age_s=100 * 3600)
    fresh = _finished_job(s, "done", age_s=1 * 3600)
    running = s.new({"prompt": "r"})["id"]
    s.update(running, status="generating")
    queued = s.new({"prompt": "q"})["id"]
    s._jobs[running]["created"] = s._jobs[queued]["created"] = time.time() - 999 * 3600

    removed = set(s.purge(72 * 3600))
    assert removed == {old, old_failed}
    assert not (tmp_path / old).exists() and (tmp_path / fresh).exists()
    assert s.get(running) and s.get(queued)                 # active jobs are never purged
    assert s.get(old) is None
    s.update(old, status="done")                            # straggler update must not crash


def test_startup_sweep_and_reload_marks_finish_time(tiny, tmp_path):
    c, cfg = make_client(tmp_path, keep_hours=1.0)
    jid = c.post("/v1/videos", json={"prompt": "x", "duration_s": 0.5, "preset": "tiny"}).json()["id"]
    wait(c, jid)
    jf = cfg.home / "jobs" / jid / "job.json"
    d = json.loads(jf.read_text())
    assert d["finished"] is not None
    d["finished"] -= 3 * 3600
    jf.write_text(json.dumps(d))
    c2, _ = make_client(tmp_path, keep_hours=1.0)           # new process: sweeps at startup
    assert c2.get(f"/v1/videos/{jid}").status_code == 404
    assert not (cfg.home / "jobs" / jid).exists()


def test_queue_limit_returns_429_with_retry_after(tiny, tmp_path):
    be = SlowBackend()
    c, _ = make_client(tmp_path, backend=be, max_queued=1)
    body = {"prompt": "x", "duration_s": 5, "preset": "tiny"}
    first = c.post("/v1/videos", json=body).json()["id"]
    assert be.started.wait(10)                               # first is now running
    second = c.post("/v1/videos", json=body)
    assert second.status_code == 202                         # 1 waiting = at the limit
    third = c.post("/v1/videos", json=body)
    assert third.status_code == 429 and third.headers["retry-after"] == "60"
    for jid in (first, second.json()["id"]):
        c.delete(f"/v1/videos/{jid}")
    wait(c, first)


def test_low_disk_returns_507(tmp_path, monkeypatch):
    c, _ = make_client(tmp_path, min_free_gb=5)
    monkeypatch.setattr(shutil, "disk_usage", lambda p: Usage(100e9, 99e9, 1e9))
    r = c.post("/v1/videos", json={"prompt": "x"})
    assert r.status_code == 507 and "free disk" in r.text


def test_probes(tmp_path, monkeypatch):
    c, _ = make_client(tmp_path)
    assert c.get("/v1/livez").json() == {"ok": True}
    r = c.get("/v1/readyz")
    assert r.status_code == 200 and all(v["ok"] for v in r.json()["checks"].values())
    monkeypatch.setattr(shutil, "which", lambda n: None)
    r = c.get("/v1/readyz")
    assert r.status_code == 503 and r.json()["detail"]["checks"]["ffmpeg"]["ok"] is False


def test_readyz_reports_missing_model_files(tmp_path):
    be = DiffusersBackend(tmp_path / "no-model", PROFILES["generic"])
    c, _ = make_client(tmp_path, backend=be)
    r = c.get("/v1/readyz")
    assert r.status_code == 503
    assert "model_index.json" in r.json()["detail"]["checks"]["backend"]["detail"]
    assert c.get("/v1/livez").status_code == 200             # alive, just not ready


def test_metrics_counts_jobs_and_requires_key(tiny, tmp_path):
    c, _ = make_client(tmp_path, api_key="k")
    assert c.get("/v1/metrics").status_code == 401
    h = {"X-API-Key": "k"}
    jid = c.post("/v1/videos", json={"prompt": "x", "duration_s": 0.5, "preset": "tiny"},
                 headers=h).json()["id"]
    wait(c, jid, headers=h)
    m = c.get("/v1/metrics", headers=h).text
    assert 'pxl2000_jobs_finished_total{status="done"} 1' in m
    assert "pxl2000_render_seconds_count 1" in m
    assert "pxl2000_jobs_queued 0" in m and "pxl2000_disk_free_bytes" in m
    assert "pxl2000_jobs_disk_bytes" in m


def test_graceful_shutdown_interrupts_running_job(tiny, tmp_path):
    be = SlowBackend()
    cfg = StudioConfig(home=tmp_path / "home", max_seconds=10)
    app = create_app(Studio(be, cfg=cfg))
    with TestClient(app) as c:
        jid = c.post("/v1/videos", json={"prompt": "x", "duration_s": 5, "preset": "tiny"}).json()["id"]
        assert be.started.wait(10)
    # lifespan exit: job cancelled, recorded as interrupted (not 'cancelled' by a user)
    job = app.state.store.get(jid)
    assert job["status"] == "interrupted" and "shut down" in job["error"]
    assert not list((cfg.home / "jobs" / jid).glob("*.mp4"))
    assert not list((cfg.home / "jobs" / jid).glob(".*"))


def test_cli_prune(tmp_path, monkeypatch, capsys):
    from pxl2000.cli import main
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    s = JobStore(tmp_path / "jobs")
    old = _finished_job(s, "done", age_s=10 * 3600)
    assert main(["jobs", "prune", "--hours", "5"]) == 0
    assert "removed 1" in capsys.readouterr().out and not (tmp_path / "jobs" / old).exists()


def test_json_log_formatter():
    import logging
    from pxl2000.logging_setup import JsonFormatter
    rec = logging.LogRecord("x", logging.INFO, __file__, 1, "job done", None, None)
    rec.job_id, rec.seconds = "abc", 1.5
    d = json.loads(JsonFormatter().format(rec))
    assert d["msg"] == "job done" and d["job_id"] == "abc" and d["seconds"] == 1.5 and d["level"] == "INFO"
