"""Persistent job store with retention and in-process counters (no fastapi dependency)."""

from __future__ import annotations

import json
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional

TERMINAL = ("done", "failed", "cancelled", "interrupted")
ACTIVE = ("queued", "planning", "generating", "shooting", "encoding")


class JobStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._jobs: Dict[str, dict] = {}
        self._cancel: Dict[str, threading.Event] = {}
        # counters since process start (Prometheus-style)
        self.finished_total: Dict[str, int] = {s: 0 for s in TERMINAL}
        self.render_seconds_sum = 0.0
        self.render_count = 0
        self._load_existing()

    def _load_existing(self) -> None:
        for f in self.root.glob("*/job.json"):
            try:
                job = json.loads(f.read_text())
            except Exception:  # noqa: BLE001
                continue
            if job.get("status") in ACTIVE:
                job["status"] = "interrupted"
                job["error"] = "server restarted while the job was running"
                job["finished"] = time.time()
                f.write_text(json.dumps(job, indent=2))
            self._jobs[job["id"]] = job

    def new(self, request: dict) -> dict:
        jid = uuid.uuid4().hex
        job = {"id": jid, "status": "queued", "created": time.time(), "finished": None,
               "request": request, "progress": {}, "plan": None, "files": {},
               "error": None, "timings": None}
        with self._lock:
            self._jobs[jid] = job
            self._cancel[jid] = threading.Event()
            self._persist(job)
        return dict(job)

    def get(self, jid: str) -> Optional[dict]:
        with self._lock:
            j = self._jobs.get(jid)
            return json.loads(json.dumps(j)) if j else None

    def update(self, jid: str, **fields) -> None:
        with self._lock:
            job = self._jobs.get(jid)
            if job is None:               # purged while a straggler update arrived
                return
            was_terminal = job["status"] in TERMINAL
            job.update(fields)
            if job["status"] in TERMINAL and not was_terminal:
                job["finished"] = time.time()
                self.finished_total[job["status"]] += 1
                if job["status"] == "done" and job.get("timings"):
                    self.render_seconds_sum += job["timings"]["total_s"]
                    self.render_count += 1
            self._persist(job)

    def cancel_event(self, jid: str) -> Optional[threading.Event]:
        with self._lock:
            return self._cancel.get(jid)

    def cancel_all_active(self) -> None:
        with self._lock:
            for jid, j in self._jobs.items():
                if j["status"] in ACTIVE and jid in self._cancel:
                    self._cancel[jid].set()

    def job_dir(self, jid: str) -> Path:
        d = self.root / jid
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _persist(self, job: dict) -> None:
        d = self.root / job["id"]
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / "job.json.tmp"
        tmp.write_text(json.dumps(job, indent=2))
        tmp.replace(d / "job.json")

    # ---- stats / retention -------------------------------------------------
    def counts(self) -> Dict[str, int]:
        with self._lock:
            out: Dict[str, int] = {}
            for j in self._jobs.values():
                out[j["status"]] = out.get(j["status"], 0) + 1
            return out

    def queued_count(self) -> int:
        return self.counts().get("queued", 0)

    def active_count(self) -> int:
        c = self.counts()
        return sum(c.get(s, 0) for s in ACTIVE if s != "queued")

    def purge(self, max_age_s: float, now: Optional[float] = None) -> List[str]:
        """Delete finished jobs (files + record) older than ``max_age_s``. Never touches
        queued or running jobs."""
        now = time.time() if now is None else now
        removed: List[str] = []
        with self._lock:
            for jid, j in list(self._jobs.items()):
                if j["status"] not in TERMINAL:
                    continue
                age = now - (j.get("finished") or j["created"])
                if age >= max_age_s:
                    shutil.rmtree(self.root / jid, ignore_errors=True)
                    del self._jobs[jid]
                    self._cancel.pop(jid, None)
                    removed.append(jid)
        return removed

    def disk_bytes(self) -> int:
        return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
