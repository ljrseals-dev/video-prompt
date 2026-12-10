# Operations

## Running it
| | |
|---|---|
| Docker | `cd deploy && cp ../.env.example .env` (set `STUDIO_API_KEY`, `MODELS_DIR`) then `docker compose up -d --build`. The studio is on an **internal** Docker network with no internet route; only nginx (`:8080`) is exposed. |
| systemd | install under `/opt/pxl2000`, copy `deploy/pxl2000-studio.service` and `deploy/studio.env.example` (to `/etc/pxl2000/studio.env`). The unit allows loopback traffic only; put TLS/proxy on the same host. |

`serve` refuses to start without `STUDIO_BACKEND`, and refuses a non-loopback bind without
`STUDIO_API_KEY`. Put TLS in front – the API key travels in a header.

## Probes and monitoring
* `GET /v1/livez` – process up (Docker HEALTHCHECK, liveness probe).
* `GET /v1/readyz` – 200 only if the worker is alive, `STUDIO_HOME` is writable, ffmpeg is on
  PATH, disk ≥ `STUDIO_MIN_FREE_GB`, and the model files exist (no model load). 503 body lists
  each check. Use for load-balancer readiness.
* `GET /v1/metrics` (API key; nginx config also limits it to private ranges):
  `pxl2000_jobs_finished_total{status}`, `pxl2000_jobs_queued`, `pxl2000_jobs_running`,
  `pxl2000_render_seconds_{sum,count}`, `pxl2000_disk_free_bytes`, `pxl2000_jobs_disk_bytes`.
  Counters reset on restart (normal for Prometheus). Suggested alerts: `readyz` failing,
  `pxl2000_jobs_queued` high for >10 min, `increase(...{status="failed"}[1h]) > 0`,
  disk free < 2× `STUDIO_MIN_FREE_GB`.
* `STUDIO_LOG_JSON=1` → one JSON object per line (`ts, level, logger, msg, job_id, seconds`).

## Limits and failure behaviour
| Situation | Behaviour |
|---|---|
| Queue longer than `STUDIO_MAX_QUEUED` (20) | `429` + `Retry-After: 60` |
| Free disk < `STUDIO_MIN_FREE_GB` (2) | `507`; `readyz` goes 503 |
| Finished jobs older than `STUDIO_KEEP_HOURS` (72; 0 = keep forever) | deleted at startup and hourly; active jobs never touched. Manual: `pxl2000 jobs prune --hours N` (stop the server first) |
| SIGTERM / `docker stop` | new jobs get 503; the running job is cancelled, temp files removed, status `interrupted`; waiting jobs become `interrupted` on next start. Nothing is silently re-run – clients resubmit. Allow ≥40 s (`stop_grace_period`, `TimeoutStopSec`). |
| Crash / power loss | same: on start, queued/running jobs are marked `interrupted` |
| Backend error (e.g. CUDA OOM) | job `failed` with the message; worker continues with the next job |

## Not covered (decide for your environment)
Multi-GPU / multiple workers (one process = one job at a time; run one container per GPU
behind a balancer – job ids are not shared across instances), per-user quotas and key
rotation (single shared key today), TLS termination, log shipping, backups of
`STUDIO_HOME` (outputs are reproducible from the sidecar json + seed + same model, not byte-identical across GPUs).
The Docker and systemd files could not be exercised in the build sandbox (no Docker/systemd/GPU):
review paths and device names for your host before first use.
