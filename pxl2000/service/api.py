"""
HTTP API for the studio (FastAPI).

    POST   /v1/videos                 queue a job            -> 202 {id, status}
    GET    /v1/videos/{id}            status / progress / plan / outputs
    GET    /v1/videos/{id}/files/{k}  download master | cassette | sidecar
    DELETE /v1/videos/{id}            cancel (queued or running)
    GET    /v1/presets                camera presets
    GET    /v1/health                 backend / queue summary (open)
    GET    /v1/livez                  process is up (open)
    GET    /v1/readyz                 can serve jobs: worker, disk, ffmpeg, model files (open)
    GET    /v1/metrics                Prometheus text format (needs the API key if one is set)

One worker thread runs jobs strictly one at a time (a GPU holds one video model). Job state is
persisted under ``$STUDIO_HOME/jobs/<id>/job.json``. Operational limits:
  * ``STUDIO_MAX_QUEUED``  – more waiting jobs than this -> 429 + Retry-After
  * ``STUDIO_MIN_FREE_GB`` – less free disk than this    -> 507
  * ``STUDIO_KEEP_HOURS``  – finished jobs older than this are deleted (hourly sweep)
  * shutdown               – the running job is cancelled and recorded as ``interrupted``;
                             jobs still queued are marked ``interrupted`` on next start.
"""

from __future__ import annotations

import logging
import queue
import secrets
import shutil
import threading
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from ..planning.schema import Aspect, ShotPlan
from ..planning.lexicon import DualLexicon
from ..planning.planner import infer_duration_s
from ..studio import Studio
from ..video.recorder import Cancelled
from ..video.settings import PRESETS
from ..camera_math import scout_scene
from ..director_assistant import answer as director_answer
from .jobs import ACTIVE, TERMINAL, JobStore

log = logging.getLogger(__name__)

FILE_KINDS = {"master": "video/mp4", "cassette": "video/mp4", "sidecar": "application/json"}
PURGE_INTERVAL_S = 3600.0


class CameraScoutRequest(BaseModel):
    scene: dict = Field(..., description="Explicit scene coordinates and optional camera candidates")


class DirectorQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class VideoRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    duration_s: Optional[float] = Field(None, gt=0, le=3600)
    preset: Optional[str] = None
    aspect: Optional[Aspect] = None
    seed: Optional[int] = Field(None, ge=0, lt=2**31)
    plan: Optional[ShotPlan] = Field(None, description="Supply a ready shot list to skip the planner")


def create_app(studio: Studio, purge_interval_s: float = PURGE_INTERVAL_S) -> FastAPI:
    cfg = studio.cfg
    store = JobStore(cfg.home / "jobs")
    q: "queue.Queue[Optional[str]]" = queue.Queue()
    stop = threading.Event()

    # ------------------------------------------------------------- worker
    def run_job(jid: str) -> None:
        job = store.get(jid)
        cancel = store.cancel_event(jid)
        if job is None or job["status"] == "cancelled" or (cancel and cancel.is_set()):
            if job is not None:
                store.update(jid, status="cancelled")
            return
        req = VideoRequest(**job["request"])
        t0 = time.monotonic()
        log.info("job started", extra={"job_id": jid})
        try:
            store.update(jid, status="planning", progress={"stage": "planning"})
            plan = req.plan or studio.plan(
                req.prompt, duration_s=req.duration_s,
                preset=req.preset or cfg.default_preset, aspect=req.aspect, seed=req.seed)
            store.update(jid, plan=plan.model_dump())

            last = {"key": None, "t": 0.0}

            def progress(e: dict) -> None:
                # per-frame events would rewrite job.json hundreds of times: throttle to
                # stage/shot changes plus at most ~2 updates per second
                key = (e["stage"], e.get("shot"))
                now = time.monotonic()
                if key != last["key"] or now - last["t"] >= 0.5:
                    last["key"], last["t"] = key, now
                    store.update(jid, status=e["stage"], progress=e)

            result = studio.render(plan, store.job_dir(jid), "clip", progress=progress,
                                   cancel=cancel)
            rec = result.recording
            files = {"master": rec.master.name, "sidecar": result.sidecar.name}
            if rec.cassette:
                files["cassette"] = rec.cassette.name
            store.update(jid, status="done", files=files, timings=result.timings,
                         plan=result.plan.model_dump(),
                         progress={"stage": "done", "frames": rec.frames,
                                   "duration_s": round(rec.duration_s, 3)})
            log.info("job done", extra={"job_id": jid, "status": "done", "frames": rec.frames,
                                        "seconds": round(time.monotonic() - t0, 2)})
        except Cancelled:
            if stop.is_set():
                store.update(jid, status="interrupted", error="server shut down during the job")
            else:
                store.update(jid, status="cancelled", progress={"stage": "cancelled"})
            log.info("job cancelled", extra={"job_id": jid})
        except Exception as e:  # noqa: BLE001
            log.exception("job failed", extra={"job_id": jid})
            store.update(jid, status="failed", error=f"{type(e).__name__}: {e}")

    def worker() -> None:
        while True:
            jid = q.get()
            try:
                if jid is None:
                    return
                if stop.is_set():
                    continue                  # left 'queued' on disk -> 'interrupted' next start
                run_job(jid)
            finally:
                q.task_done()

    wt = threading.Thread(target=worker, name="studio-worker", daemon=True)
    wt.start()

    def sweeper() -> None:
        while not stop.wait(purge_interval_s):
            n = len(store.purge(cfg.keep_hours * 3600))
            if n:
                log.info("retention sweep removed %d finished job(s)", n)

    if cfg.keep_hours > 0:
        removed = store.purge(cfg.keep_hours * 3600)       # also once at startup
        if removed:
            log.info("startup retention sweep removed %d job(s)", len(removed))
        threading.Thread(target=sweeper, name="studio-sweeper", daemon=True).start()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        stop.set()
        store.cancel_all_active()
        q.put(None)
        wt.join(timeout=30)

    app = FastAPI(title="PXL-2000 Video Studio", version="1", lifespan=lifespan)

    # ------------------------------------------------------------- auth
    def auth(x_api_key: Optional[str] = Header(default=None)) -> None:
        if cfg.api_key and not (x_api_key and secrets.compare_digest(x_api_key, cfg.api_key)):
            raise HTTPException(status_code=401, detail="missing or invalid X-API-Key")

    # ------------------------------------------------------------- probes
    @app.get("/v1/livez")
    def livez():
        return {"ok": True}

    def readiness() -> dict:
        checks = {}
        checks["worker"] = (wt.is_alive() and not stop.is_set(), "running")
        checks["ffmpeg"] = (shutil.which("ffmpeg") is not None, "on PATH")
        try:
            probe = cfg.home / ".readyz"
            probe.write_text("ok")
            probe.unlink()
            checks["home_writable"] = (True, str(cfg.home))
        except OSError as e:
            checks["home_writable"] = (False, str(e))
        free = shutil.disk_usage(cfg.home).free / 1e9
        checks["disk"] = (free >= cfg.min_free_gb, f"{free:.1f} GB free")
        checks["backend"] = studio.backend.ready()
        return {"ready": all(ok for ok, _ in checks.values()),
                "checks": {k: {"ok": ok, "detail": d} for k, (ok, d) in checks.items()}}

    @app.get("/v1/readyz")
    def readyz():
        r = readiness()
        if not r["ready"]:
            raise HTTPException(503, detail=r)
        return r

    @app.get("/v1/health")
    def health():
        return {
            "ok": True, "offline": cfg.offline, "backend": studio.backend.info(),
            "planner": cfg.planner, "queued": store.queued_count(),
            "warning": ("test-pattern backend: no video model configured"
                        if studio.backend.name == "procedural" else None),
        }

    @app.get("/v1/metrics", dependencies=[Depends(auth)], response_class=PlainTextResponse)
    def metrics():
        c = store.counts()
        free = shutil.disk_usage(cfg.home).free
        lines = [
            "# TYPE pxl2000_jobs_finished_total counter",
            *[f'pxl2000_jobs_finished_total{{status="{s}"}} {n}'
              for s, n in store.finished_total.items()],
            "# TYPE pxl2000_jobs_queued gauge", f"pxl2000_jobs_queued {c.get('queued', 0)}",
            "# TYPE pxl2000_jobs_running gauge", f"pxl2000_jobs_running {store.active_count()}",
            "# TYPE pxl2000_render_seconds summary",
            f"pxl2000_render_seconds_sum {store.render_seconds_sum:.3f}",
            f"pxl2000_render_seconds_count {store.render_count}",
            "# TYPE pxl2000_disk_free_bytes gauge", f"pxl2000_disk_free_bytes {free}",
            "# TYPE pxl2000_jobs_disk_bytes gauge", f"pxl2000_jobs_disk_bytes {store.disk_bytes()}",
        ]
        return "\n".join(lines) + "\n"

    # ------------------------------------------------------------- jobs
    @app.get("/v1/presets", dependencies=[Depends(auth)])
    def presets():
        return {k: v.model_dump(include={"look", "width", "height", "fps", "light_level",
                                         "record_cassette"}) for k, v in PRESETS.items()}

    @app.post("/v1/camera/scout", dependencies=[Depends(auth)])
    def camera_scout(req: CameraScoutRequest):
        try:
            return scout_scene(req.scene)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(422, f"invalid scene input: {exc}") from exc

    @app.post("/v1/director/ask", dependencies=[Depends(auth)])
    def director_ask(req: DirectorQuestion):
        try:
            return director_answer(req.question)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    lexicon = DualLexicon.from_env()

    @app.get("/v1/lexicon/{word}", dependencies=[Depends(auth)])
    def lookup_lexicon(word: str):
        try:
            return lexicon.lookup(word)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/v1/videos", status_code=202, dependencies=[Depends(auth)])
    def create_video(req: VideoRequest):
        if stop.is_set():
            raise HTTPException(503, "server is shutting down")
        if req.preset is not None and req.preset not in PRESETS:
            raise HTTPException(422, f"unknown preset {req.preset!r}; choose from {sorted(PRESETS)}")
        total = (req.plan.total_duration_s if req.plan else
                 req.duration_s if req.duration_s is not None else infer_duration_s(req.prompt))
        if total is not None and total > cfg.max_seconds:
            raise HTTPException(422, f"duration {total:g}s exceeds the limit of {cfg.max_seconds:g}s")
        if req.plan:
            if req.plan.preset not in PRESETS:
                raise HTTPException(422, f"unknown preset {req.plan.preset!r} in plan")
            if len(req.plan.shots) > cfg.max_shots:
                raise HTTPException(422, f"plan has more than {cfg.max_shots} shots")
            if any(s.duration_s > studio.backend.max_shot_s for s in req.plan.shots):
                raise HTTPException(422, f"a shot is longer than the backend's "
                                         f"{studio.backend.max_shot_s:g}s limit")
        if store.queued_count() >= cfg.max_queued:
            raise HTTPException(429, f"queue full ({cfg.max_queued} waiting); retry later",
                                headers={"Retry-After": "60"})
        free_gb = shutil.disk_usage(cfg.home).free / 1e9
        if free_gb < cfg.min_free_gb:
            raise HTTPException(507, f"only {free_gb:.1f} GB free disk (minimum {cfg.min_free_gb:g})")
        job = store.new(req.model_dump(mode="json"))
        q.put(job["id"])
        return {"id": job["id"], "status": job["status"]}

    def _get_or_404(jid: str) -> dict:
        job = store.get(jid)
        if job is None:
            raise HTTPException(404, "no such job")
        return job

    @app.get("/v1/videos/{jid}", dependencies=[Depends(auth)])
    def get_video(jid: str):
        job = _get_or_404(jid)
        job["files"] = {k: f"/v1/videos/{jid}/files/{k}" for k in job["files"]}
        return job

    @app.get("/v1/videos/{jid}/files/{kind}", dependencies=[Depends(auth)])
    def get_file(jid: str, kind: str):
        job = _get_or_404(jid)
        if kind not in FILE_KINDS or kind not in job["files"]:
            raise HTTPException(404, "no such file for this job")
        path = store.job_dir(jid) / job["files"][kind]
        if not path.is_file():
            raise HTTPException(404, "file missing on disk")
        return FileResponse(path, media_type=FILE_KINDS[kind], filename=path.name)

    @app.delete("/v1/videos/{jid}", dependencies=[Depends(auth)])
    def cancel_video(jid: str):
        job = _get_or_404(jid)
        if job["status"] in TERMINAL:
            raise HTTPException(409, f"job already {job['status']}")
        ev = store.cancel_event(jid)
        if ev:
            ev.set()
        if job["status"] == "queued":
            store.update(jid, status="cancelled")
        return {"id": jid, "status": "cancelling"}

    app.state.store = store
    app.state.queue = q
    return app
