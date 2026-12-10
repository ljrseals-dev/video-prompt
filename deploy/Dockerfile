# GPU image: base must match your driver/CUDA. Build on a connected machine, ship the image.
FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04
ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-pip python3-venv ffmpeg curl && rm -rf /var/lib/apt/lists/*
RUN useradd -r -u 10001 -m studio && mkdir -p /app /models /data && chown studio /data
WORKDIR /app
COPY requirements*.txt pyproject.toml ./
# torch: pick the CUDA wheel index that matches the base image
RUN pip3 install -r requirements-server.txt -r requirements-gen.txt \
      --extra-index-url https://download.pytorch.org/whl/cu124
# optional planner LLM in-process:  RUN pip3 install -r requirements-llm.txt
COPY pxl2000 ./pxl2000
RUN pip3 install --no-deps .
USER studio
ENV STUDIO_OFFLINE=1 STUDIO_HOME=/data STUDIO_MODELS_DIR=/models STUDIO_LOG_JSON=1 \
    STUDIO_BACKEND=diffusers HF_HOME=/tmp/hf
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD curl -fs http://127.0.0.1:8000/v1/livez || exit 1
# 0.0.0.0 is inside the container; STUDIO_API_KEY is mandatory for that (checked at startup)
CMD ["pxl2000", "serve", "--host", "0.0.0.0", "--port", "8000"]
