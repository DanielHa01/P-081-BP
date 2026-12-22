# ---- Stage 1: Build ----
FROM python:3.11-slim AS builder

WORKDIR /app

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m venv /opt/venv && /opt/venv/bin/python -m pip install -r requirements.txt
ARG GSM_INCLUDE_VOICE=0
ARG GSM_INCLUDE_HUMAN_RELAY=0
ARG GSM_INCLUDE_LIVEKIT_WORKER=0
ARG GSM_INCLUDE_CHUNKFORMER=0
COPY eval/voice/requirements.txt ./voice-requirements.txt
COPY src/services/livekit_worker/requirements.txt ./livekit-requirements.txt
COPY src/services/livekit_worker/requirements-chunkformer.txt ./chunkformer-requirements.txt
COPY src/services/livekit_worker/patch_production_sdk.py ./patch_production_sdk.py
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$GSM_INCLUDE_LIVEKIT_WORKER" = "1" ]; then \
        /opt/venv/bin/python -m pip install -r voice-requirements.txt -r livekit-requirements.txt \
        && /opt/venv/bin/python ./patch_production_sdk.py; \
    elif [ "$GSM_INCLUDE_VOICE" = "1" ]; then /opt/venv/bin/python -m pip install -r voice-requirements.txt; \
    elif [ "$GSM_INCLUDE_HUMAN_RELAY" = "1" ]; then /opt/venv/bin/python -m pip install 'numpy>=2.2,<2.5'; fi
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$GSM_INCLUDE_CHUNKFORMER" = "1" ]; then \
        test "$GSM_INCLUDE_LIVEKIT_WORKER" = "1" \
        && /opt/venv/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu --no-deps 'torch==2.7.1' 'torchaudio==2.7.1' \
        && /opt/venv/bin/python -m pip install -r chunkformer-requirements.txt \
        && /opt/venv/bin/python -m pip install --no-deps 'chunkformer==1.2.2' \
        && /opt/venv/bin/python -c "import torch, torchaudio; from chunkformer import ChunkFormerModel; assert torch.version.cuda is None"; fi

# ---- Stage 2: Production ----
FROM python:3.11-slim

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Security: run as non-root user
ARG GSM_RUNTIME_UID=1000
RUN useradd --uid "${GSM_RUNTIME_UID}" --create-home appuser

# Copy application code
COPY src/ ./src/
COPY prompts/ ./prompts/
COPY scripts/gsm_integration/prepare_fleet.py ./scripts/gsm_integration/prepare_fleet.py
COPY scripts/docker/import_usage.py ./scripts/docker/import_usage.py
COPY scripts/gsm_auth/preflight.py ./scripts/gsm_auth/preflight.py
COPY docs/contracts/reference/openapi.json ./docs/contracts/reference/openapi.json
COPY docs/contracts/reference/voice-events.schema.json ./docs/contracts/reference/voice-events.schema.json

# The optional acceptance worker writes usage and trace files under its mounted QA directory.
ARG GSM_INCLUDE_LIVEKIT_WORKER=0
RUN install -d -o appuser -g appuser /app/data /run/gsm08-release \
    && if [ "$GSM_INCLUDE_LIVEKIT_WORKER" = "1" ]; then install -d -o appuser -g appuser /qa; fi

USER appuser

# Release identity shown by /ready. Declared last so a new commit does not invalidate cached layers.
ARG GSM_RELEASE_SHA=unknown
ARG GSM_RELEASE_BUILT_AT=
ENV GSM_RELEASE_SHA=${GSM_RELEASE_SHA} GSM_RELEASE_BUILT_AT=${GSM_RELEASE_BUILT_AT}
LABEL org.opencontainers.image.revision=${GSM_RELEASE_SHA}

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--ws-max-size", "4096", "--ws-max-queue", "16"]
