FROM python:3.11-slim-bookworm
LABEL org.opencontainers.image.source="https://github.com/juvenileSunny/video-speaker-studio"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 HOME=/model-cache \
    XDG_CACHE_HOME=/model-cache/.cache HF_HOME=/model-cache/.cache/huggingface \
    TORCH_HOME=/model-cache/.cache/torch CUDA_VISIBLE_DEVICES=""
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg libsndfile1 libgomp1 ca-certificates fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
COPY docker/constraints-cpu.txt /tmp/constraints-cpu.txt
# Install the CPU builds first; do not change the native Windows requirements.
RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
    'torch==2.8.0+cpu' 'torchaudio==2.8.0+cpu' \
    && python -m pip install --no-cache-dir -c /tmp/constraints-cpu.txt -r requirements.txt \
    && python -m pip check \
    && python -c 'import torch, torchaudio, flask, faster_whisper, diarize, onnxruntime; assert torch.version.cuda is None'
COPY app.py transcript_utils.py speaker_model_recovery.py VERSION ./
COPY static/ ./static/
ENV VSS_DOCKER_MODEL_RECOVERY=1
RUN groupadd --gid 10001 vss && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /model-cache vss \
    && mkdir -p /app/workspace /model-cache && chown -R vss:vss /app/workspace /model-cache
USER 10001:10001
EXPOSE 5050
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=12 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5050/', timeout=2).read(1)"]
# Reuse the existing Flask app. Native app.py continues binding to localhost.
CMD ["python", "-m", "flask", "--app", "app", "run", "--host=0.0.0.0", "--port=5050", "--no-reload", "--no-debugger"]
