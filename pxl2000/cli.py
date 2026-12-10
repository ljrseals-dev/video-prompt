"""
pxl2000 command line.

    pxl2000 doctor                         check ffmpeg, deps, models, offline posture
    pxl2000 presets                        list camera presets
    pxl2000 shoot IN.mp4 -o out/           run any existing video through the camera
    pxl2000 render "a prompt" -o out/      plan -> generate -> shoot (full pipeline)
    pxl2000 serve                          HTTP API (needs STUDIO_BACKEND)
    pxl2000 models fetch|manifest|verify   air-gap model management
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from . import __version__
from .config import StudioConfig
from .offline import enforce_offline, install_network_guard
from .video.settings import PRESETS, get_preset


def _apply_offline(cfg: StudioConfig) -> None:
    if cfg.offline:
        enforce_offline()
        install_network_guard()


def cmd_presets(_a) -> int:
    for name, s in PRESETS.items():
        extra = ", cassette copy" if s.record_cassette else ""
        print(f"{name:16} {s.width}x{s.height} @ {s.fps:g} fps, look={s.look}{extra}")
    return 0


def cmd_shoot(a) -> int:
    from .studio import shoot_video_file
    cfg = StudioConfig.from_env()
    _apply_offline(cfg)
    s = get_preset(a.preset, record_cassette=True if a.cassette else None,
                   fps=a.fps, seed=a.seed)
    res = shoot_video_file(Path(a.input), Path(a.out), s, light_level=a.light,
                           aperture_f=a.aperture, seed=a.seed)
    print(f"master   : {res.master}")
    if res.cassette:
        print(f"cassette : {res.cassette}")
    print(f"{res.frames} frames, {res.duration_s:.2f}s, audio={res.has_audio}")
    return 0


def cmd_render(a) -> int:
    from .studio import Studio, make_planner
    from .generation.procedural import ProceduralBackend
    cfg = StudioConfig.from_env()
    if a.backend:
        cfg = replace(cfg, backend=a.backend)
    _apply_offline(cfg)
    if cfg.backend is None or cfg.backend == "procedural":
        print("note: using the TEST-PATTERN backend (not a video model). Set "
              "STUDIO_BACKEND=diffusers and STUDIO_VIDEO_MODEL to generate real video.",
              file=sys.stderr)
        studio = Studio(ProceduralBackend(), make_planner(cfg), cfg)
    else:
        studio = Studio.from_config(cfg)
    plan = studio.plan(a.prompt, duration_s=a.duration, preset=a.preset, aspect=a.aspect,
                       seed=a.seed)
    print(f"plan: {len(plan.shots)} shot(s), {plan.total_duration_s:g}s, preset={plan.preset}, "
          f"aspect={plan.aspect}")
    if a.plan_only:
        print(plan.model_dump_json(indent=2))
        return 0
    res = studio.render(plan, Path(a.out), a.name,
                        progress=lambda e: print("  ", e, file=sys.stderr) if a.verbose else None)
    r = res.recording
    print(f"master   : {r.master}")
    if r.cassette:
        print(f"cassette : {r.cassette}")
    print(f"sidecar  : {res.sidecar}")
    print(f"{r.frames} frames, {r.duration_s:.2f}s, took {res.timings['total_s']}s")
    studio.close()
    return 0


def cmd_serve(a) -> int:
    import uvicorn
    from .service.api import create_app
    from .studio import Studio
    cfg = StudioConfig.from_env()
    if a.backend:
        cfg = replace(cfg, backend=a.backend)
    if cfg.backend is None:
        print("error: set STUDIO_BACKEND (diffusers for real video; procedural for a demo) "
              "or pass --backend", file=sys.stderr)
        return 2
    if a.host not in ("127.0.0.1", "localhost", "::1") and not cfg.api_key:
        print("error: refusing to listen on a non-loopback address without STUDIO_API_KEY set",
              file=sys.stderr)
        return 2
    _apply_offline(cfg)
    from .logging_setup import configure
    configure(cfg.log_json)
    cfg.home.mkdir(parents=True, exist_ok=True)
    app = create_app(Studio.from_config(cfg))
    uvicorn.run(app, host=a.host, port=a.port, log_level="info")
    return 0


def _check(label: str, ok: bool, detail: str = "", required: bool = True) -> bool:
    mark = "ok  " if ok else ("FAIL" if required else "warn")
    print(f"[{mark}] {label}" + (f" - {detail}" if detail else ""))
    return ok or not required


def cmd_doctor(a) -> int:
    cfg = StudioConfig.from_env()
    good = True
    print(f"pxl2000 {__version__}  python {sys.version.split()[0]}")
    for mod in ("numpy", "scipy", "cv2", "PIL", "pydantic", "httpx"):
        try:
            importlib.import_module(mod)
            good &= _check(f"import {mod}", True)
        except ImportError as e:
            good &= _check(f"import {mod}", False, str(e))
    ff = shutil.which("ffmpeg")
    good &= _check("ffmpeg on PATH", bool(ff), ff or "install ffmpeg")
    if ff:
        enc = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
        good &= _check("ffmpeg has libx264", "libx264" in enc)
    for mod in ("fastapi", "uvicorn"):
        _check(f"import {mod} (API server)", importlib.util.find_spec(mod) is not None,
               "pip install fastapi uvicorn", required=False)
    print(f"offline mode: {'ON (fail closed)' if cfg.offline else 'OFF'}")
    print(f"backend: {cfg.backend or '(unset)'}   planner: {cfg.planner}")

    if cfg.backend == "diffusers":
        for mod in ("torch", "diffusers", "transformers"):
            good &= _check(f"import {mod}", importlib.util.find_spec(mod) is not None,
                           "pip install torch diffusers transformers accelerate")
        if importlib.util.find_spec("torch"):
            import torch
            _check("CUDA available", torch.cuda.is_available(),
                   torch.cuda.get_device_name(0) if torch.cuda.is_available() else
                   "CPU generation is impractically slow", required=False)
        mp = cfg.resolve_model_path(cfg.video_model) if cfg.video_model else None
        good &= _check("video model dir", bool(mp and (mp / "model_index.json").is_file()),
                       str(mp) + " (needs model_index.json)")
        try:
            from .generation.profiles import load_profile
            p = load_profile(cfg.video_profile)
            _check(f"profile {cfg.video_profile}", True, f"{p.family}, {p.fps:g} fps, "
                   f"max {p.max_shot_s:.1f}s/shot")
        except Exception as e:  # noqa: BLE001
            good &= _check("profile", False, str(e))
    if cfg.planner == "llama_cpp":
        good &= _check("import llama_cpp", importlib.util.find_spec("llama_cpp") is not None,
                       "pip install llama-cpp-python")
        mp = cfg.resolve_model_path(cfg.llm_model) if cfg.llm_model else None
        good &= _check("LLM .gguf file", bool(mp and mp.is_file()), str(mp))
    if cfg.planner == "ollama":
        import httpx
        try:
            r = httpx.get(cfg.ollama_host + "/api/tags", timeout=3)
            names = [m["name"] for m in r.json().get("models", [])]
            good &= _check("Ollama reachable", r.status_code == 200, cfg.ollama_host)
            good &= _check(f"Ollama model {cfg.llm_model}",
                           any(n == cfg.llm_model or n.startswith(f"{cfg.llm_model}:")
                               for n in names), f"installed: {names}")
        except Exception as e:  # noqa: BLE001
            good &= _check("Ollama reachable", False, str(e))
    if cfg.models_dir.is_dir() and (cfg.models_dir / "MANIFEST.sha256.json").is_file():
        from .models import verify_manifest
        missing, corrupt, _ = verify_manifest(cfg.models_dir)
        good &= _check("model files match manifest", not missing and not corrupt,
                       f"missing={len(missing)} corrupt={len(corrupt)}")
    print("\nall required checks passed" if good else "\nSOME CHECKS FAILED")
    return 0 if good else 1


def cmd_models(a) -> int:
    from . import models
    cfg = StudioConfig.from_env()
    if a.action == "fetch":
        if not a.repo or not a.name:
            print("fetch needs --repo and --name", file=sys.stderr)
            return 2
        print(f"downloading {a.repo} -> {cfg.models_dir / a.name} (needs network)")
        models.fetch(a.repo, cfg.models_dir, a.name, a.revision)
        return 0
    if a.action == "manifest":
        e = models.write_manifest(cfg.models_dir)
        print(f"wrote manifest with {len(e)} files")
        return 0
    missing, corrupt, unlisted = models.verify_manifest(cfg.models_dir)
    for label, items in (("MISSING", missing), ("CORRUPT", corrupt), ("not in manifest", unlisted)):
        for i in items:
            print(f"{label}: {i}")
    print("manifest OK" if not (missing or corrupt) else "manifest verification FAILED")
    return 0 if not (missing or corrupt) else 1


def cmd_jobs(a) -> int:
    from .service.jobs import JobStore
    cfg = StudioConfig.from_env()
    store = JobStore(cfg.home / "jobs")
    hours = cfg.keep_hours if a.hours is None else a.hours
    removed = store.purge(hours * 3600)
    print(f"removed {len(removed)} finished job(s) older than {hours:g} h; "
          f"{store.disk_bytes() / 1e6:.1f} MB remain")
    return 0


def _optics_args(a):
    args = [a.action]
    if a.action == "period": args.append(str(a.year if a.year is not None else a.value))
    elif a.action == "camera": args.append(a.value or "")
    elif a.action == "cameras":
        if a.medium: args += ["--medium", a.medium]
        if a.use: args += ["--use", a.use]
        if a.year is not None: args += ["--year", str(a.year)]
    elif a.action == "fov":
        if a.focal is None: raise SystemExit("optics fov requires --focal")
        args += ["--focal", str(a.focal)]
        if a.camera: args += ["--camera", a.camera]
        else: args += ["--sensor-width", str(a.sensor_width), "--sensor-height", str(a.sensor_height)]
    elif a.action == "rig":
        if not a.camera or not a.mount: raise SystemExit("optics rig requires --camera and --mount")
        args += ["--camera", a.camera, "--mount", a.mount]
        for value in a.accessory: args += ["--accessory", value]
        for value in a.filter: args += ["--filter", value]
    return args



def cmd_arcgis(a) -> int:
    from .arcgis.auth import access_token, portal_url
    if a.action == "status":
        print(f"portal: {portal_url() or 'https://www.arcgis.com (default)'}")
        print(f"access token: {'available' if access_token() else 'not configured'}")
        print("OAuth: Authorization Code with PKCE available via arcgis login")
        return 0
    if a.action == "sources":
        from .arcgis.catalog import list_sources
        for source in list_sources():
            print(f"{source['id']:22} {source['kind']:14} {source['provider']}")
            print(f"  URL: {source.get('url_template') or '(configure your own layer URL)'}")
        return 0
    if a.action == "inspect":
        from .arcgis.client import ArcGISRestClient
        try:
            info = ArcGISRestClient().service_info(a.url)
        except Exception as exc:
            print(f"ArcGIS inspection failed: {exc}", file=sys.stderr)
            return 2
        safe = {k: info[k] for k in ("serviceDescription", "name", "type", "capabilities",
                                     "spatialReference", "initialExtent", "fullExtent") if k in info}
        print(json.dumps(safe, indent=2, default=str))
        return 0
    from .arcgis.commands import run_extended
    return run_extended(a)


def cmd_industry(a) -> int:
    from pathlib import Path
    catalog_path = Path(__file__).resolve().parents[1] / "profiles" / "industry_modules.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    if a.action == "modules":
        for module in catalog["modules"]:
            print(f"{module['id']:38} {module['label']} [{module['provider_state']}]")
            for capability in module["capabilities"]:
                print(f"  - {capability}")
        return 0
    if a.action == "policy":
        for rule in catalog["integration_rules"]:
            print(f"- {rule}")
        return 0
    return 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="pxl2000", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    sub.add_parser("presets").set_defaults(fn=cmd_presets)

    p = sub.add_parser("shoot", help="run an existing video through the camera")
    p.add_argument("input")
    p.add_argument("-o", "--out", default="out")
    p.add_argument("--preset", default="broadcast", choices=sorted(PRESETS))
    p.add_argument("--light", type=float, help="scene light level 0.005-1.0 (1 = bright)")
    p.add_argument("--aperture", type=float, help="f-number 2.8-16")
    p.add_argument("--fps", type=float)
    p.add_argument("--seed", type=int)
    p.add_argument("--cassette", action="store_true", help="also write the 120x90 tape copy")
    p.set_defaults(fn=cmd_shoot)

    p = sub.add_parser("render", help="prompt -> plan -> generate -> shoot")
    p.add_argument("prompt")
    p.add_argument("-o", "--out", default="out")
    p.add_argument("--name", default="clip")
    p.add_argument("--duration", type=float)
    p.add_argument("--preset", choices=sorted(PRESETS))
    p.add_argument("--aspect", choices=["16:9", "4:3", "9:16", "1:1"])
    p.add_argument("--seed", type=int)
    p.add_argument("--backend", choices=["procedural", "diffusers"])
    p.add_argument("--plan-only", action="store_true")
    p.set_defaults(fn=cmd_render)

    p = sub.add_parser("serve")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--backend", choices=["procedural", "diffusers"])
    p.set_defaults(fn=cmd_serve)

    p = sub.add_parser("jobs", help="prune finished jobs (run with the server stopped)")
    p.add_argument("action", choices=["prune"])
    p.add_argument("--hours", type=float, help="default: STUDIO_KEEP_HOURS")
    p.set_defaults(fn=cmd_jobs)

    p = sub.add_parser("scout", help="rank camera options from a scene JSON file")
    p.add_argument("scene", help="JSON scene with explicit subject coordinates")
    p.add_argument("-o", "--out", help="write ranked camera report to a JSON file")
    p.set_defaults(fn=lambda a: __import__("pxl2000.camera_math", fromlist=["main_scout"]).main_scout(a.scene, a.out))

    p = sub.add_parser("director", help="ask the local cinematography and game-camera assistant")
    p.add_argument("question", nargs="+")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=lambda a: __import__("pxl2000.director_assistant", fromlist=["main"]).main(
        a.question + (["--json"] if a.json else [])))

    p = sub.add_parser("optics", help="browse camera heritage, lenses, filters and rigs")
    p.add_argument("action", choices=["cameras", "period", "camera", "lenses", "filters", "accessories", "fov", "rig"])
    p.add_argument("value", nargs="?")
    p.add_argument("--medium")
    p.add_argument("--use")
    p.add_argument("--year", type=int)
    p.add_argument("--camera")
    p.add_argument("--focal", type=float)
    p.add_argument("--sensor-width", type=float, default=36.0)
    p.add_argument("--sensor-height", type=float, default=24.0)
    p.add_argument("--mount")
    p.add_argument("--accessory", action="append", default=[])
    p.add_argument("--filter", action="append", default=[])
    p.set_defaults(fn=lambda a: __import__("pxl2000.optics", fromlist=["main"]).main(_optics_args(a)))


    p = sub.add_parser("arcgis", help="inspect ArcGIS sources and geospatial configuration")
    p.add_argument("action", choices=["status", "sources", "inspect", "login", "ingest", "elevation", "viewshed-submit", "viewshed-status", "viewshed-result", "terrain-check"])
    p.add_argument("url", nargs="?", help="HTTPS ArcGIS REST service URL for inspect")
    p.add_argument("--buildings-url")
    p.add_argument("--roads-url")
    p.add_argument("--origin-lon", type=float)
    p.add_argument("--origin-lat", type=float)
    p.add_argument("--origin-alt", type=float, default=0.0)
    p.add_argument("--vertical-datum")
    p.add_argument("--name", default="ArcGIS production scene")
    p.add_argument("--out", default="arcgis-scene.json")
    p.add_argument("--scout-out")
    p.add_argument("--height-field")
    p.add_argument("--height-unit", choices=["m","ft","cm"], default="m")
    p.add_argument("--engine-target", choices=["game_engine_docs","modern_cinema"], default="game_engine_docs")
    p.add_argument("--engine-out")
    p.add_argument("--max-features", type=int, default=5000)
    p.add_argument("--points-file")
    p.add_argument("--observers-file")
    p.add_argument("--maximum-distance", type=float, default=5000)
    p.add_argument("--dem-resolution", choices=["FINEST","10m","24m","30m","90m"], default="FINEST")
    p.add_argument("--observer-height", type=float, default=1.75)
    p.add_argument("--surface-offset", type=float, default=0.0)
    p.set_defaults(fn=cmd_arcgis)

    p = sub.add_parser("industry", help="list property, design, engineering and directory modules")
    p.add_argument("action", choices=["modules", "policy"])
    p.set_defaults(fn=cmd_industry)

    p = sub.add_parser("models")
    p.add_argument("action", choices=["fetch", "manifest", "verify"])
    p.add_argument("--repo")
    p.add_argument("--name")
    p.add_argument("--revision")
    p.set_defaults(fn=cmd_models)

    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
