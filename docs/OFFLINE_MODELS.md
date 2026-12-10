# What you need for the offline video model + LLM

## 1. Offline means three things here
1. Weights are local directories/files; the code never passes a hub id (`local_files_only=True`).
2. `STUDIO_OFFLINE=1` (default) sets `HF_HUB_OFFLINE` etc. and installs a Python-level guard that
   raises on any non-loopback connection. Native code and subprocesses can bypass it – for a real
   air gap also use the OS (container `--network none`, firewall, no route).
3. `pxl2000 models fetch` is the only networked command; run it on a connected machine.

## 2. Components
| Need | Options | Notes |
|---|---|---|
| Video model | Wan 2.2 TI2V-5B, LTX, HunyuanVideo 1.5, CogVideoX, Mochi, … | see table |
| Runtime | `torch` (CUDA build) + `diffusers`, `transformers`, `accelerate` | `pip download` wheels on the connected machine and copy them |
| Planner LLM (optional) | 3–8 B instruct model as GGUF via `llama-cpp-python`, or Ollama on localhost | grammar/schema-constrained JSON makes small models reliable; rules planner is the fallback |
| Encoder | `ffmpeg` with libx264 | required |
| Storage | models 10–100+ GB; outputs ≈ 20–60 MB per 5 s 1080p master | |

## 3. Video model options (figures are publisher/community numbers, unverified by us)
Source: [InsiderLLM local video guide](https://insiderllm.com/guides/local-ai-video-generation/) (fetched Dec 2026); model cards win over this table.

| Model | Licence | VRAM (publisher / practical) | Output |
|---|---|---|---|
| Wan 2.2 TI2V-5B | Apache-2.0 | ~24 GB publisher, ~8 GB with offload | 720p, ~5 s, 24 fps |
| Wan 2.2 A14B | Apache-2.0 | 80 GB; Q4 GGUF on 12–16 GB | 480/720p |
| HunyuanVideo 1.5 (8.3B) | Tencent community licence – **excludes EU, UK, South Korea** | 14 GB offload / 24 GB | 480/720p, ~5 s |
| LTX-2.x (22B) | Community licence: free under $10M revenue | 32 GB+ (12–16 GB int8/GGUF) | up to 1080p, **native audio** |
| CogVideoX 2B/5B | check card | 4–5 GB with offload | 720×480, 8 fps, 6 s |
| Mochi 1 | Apache-2.0 | ~60 GB / <20 GB ComfyUI | 480p, 30 fps |
| MiniMax H3 | licence **excludes US, EU, UK, South Korea** | 42–124 GB | 24 fps |

Licences matter for a hosted service – check each against where you operate and your revenue.
Starting recommendation: **Wan 2.2 TI2V-5B** (permissive, modest VRAM) on a 24 GB GPU; step up
to LTX if you want native audio and have 32 GB+. The camera is model-agnostic: set a profile.
Built-in profiles (`wan2.2-ti2v-5b`, `wan2.1-480p`, `ltx-video`, `cogvideox-5b`, `generic`) are
starting points from model cards – verify sizes / frame rules / kwargs against your checkpoint
or override with `STUDIO_VIDEO_PROFILE=/path/profile.json`. The checkpoint must be in
**diffusers format** (has `model_index.json`).

## 4. Hardware sizing
* GPU 24 GB (RTX 4090 class) runs 5B-class models at 720p. 12–16 GB works with
  `STUDIO_VIDEO_OFFLOAD=model|sequential` (slower) or quantised builds.
* System RAM ≥ 32 GB (offload spills into it). NVMe for the model dir.
* The LLM runs on CPU (`STUDIO_LLM_GPU_LAYERS=0`) by default and is unloaded before the video model
  loads; a 7B Q4 GGUF needs ~5 GB RAM. Ollama is told `keep_alive: 0`.
* The camera stage is CPU/numpy (~0.3 s per 1080p frame on 2 slow cores) and overlaps nothing
  with generation today; budget for it or render at 720p.

## 5. Procedure
Connected machine:
```bash
export STUDIO_MODELS_DIR=./models
pxl2000 models fetch --repo <hf-repo-id-of-diffusers-checkpoint> --name wan2.2-ti2v-5b
# LLM: download a .gguf into ./models/ (or `ollama pull` on the target host)
pip download -r requirements-gen.txt -r requirements-llm.txt -r requirements-server.txt -d wheels/
pxl2000 models manifest         # SHA-256 of every file
```
Copy `models/`, `wheels/`, the project to the offline host, then:
```bash
pip install --no-index --find-links wheels -r requirements-gen.txt -r requirements-server.txt
cp .env.example .env && edit; set -a; . ./.env; set +a
pxl2000 models verify           # integrity
pxl2000 doctor                  # deps, CUDA, model dir, LLM, ffmpeg
pxl2000 render "test shot" -o out --duration 2     # one short shot before going live
pxl2000 serve --host 127.0.0.1 --port 8000         # put your gateway/TLS in front
```
Repo ids are not hard-coded because they change; confirm them on the model page.
Only download weights you trust: use safetensors checkpoints, pin `--revision`.
