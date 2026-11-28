# biisi – CPU / NVIDIA CUDA image.  Build arg TORCH_INDEX selects the PyTorch wheel index.
#   CPU (default):  https://download.pytorch.org/whl/cpu
#   CUDA 12.8:      https://download.pytorch.org/whl/cu128
FROM python:3.12-slim-bookworm
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
ARG ACESTEP_REF=ca1e85f
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    ACESTEP_ROOT=/models/ACE-Step-1.5 HF_HOME=/models/hf BIISI_DATA=/data BIISI_SITE=/site
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg git libvoikko1 voikko-fi ca-certificates tini \
    && rm -rf /var/lib/apt/lists/*
RUN pip install torch torchaudio torchvision --index-url ${TORCH_INDEX}
# ACE-Step 1.5 (MIT) – code only; weights are downloaded into the /models volume on first run
RUN git clone https://github.com/ace-step/ACE-Step-1.5.git /opt/ace-step && cd /opt/ace-step && git checkout ${ACESTEP_REF} \
    && grep -v -E "^(--|torch|torchvision|torchaudio|flash-attn|triton|mlx|gradio)" requirements.txt > /tmp/req.txt \
    && pip install -r /tmp/req.txt && pip install --no-deps -e /opt/ace-step
WORKDIR /app
COPY requirements.txt /app/
RUN pip install -r requirements.txt
COPY biisi /app/biisi
COPY scripts /app/scripts
COPY .env.example docker-compose.yml README.md LUEMINUT.md LICENSE /app/
ENTRYPOINT ["/usr/bin/tini", "--", "/app/scripts/entrypoint.sh"]
CMD ["scheduler"]
