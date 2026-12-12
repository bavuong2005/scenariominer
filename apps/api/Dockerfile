FROM python:3.12-slim AS esmini
# esmini bản Linux, cùng phiên bản với bản Windows đã dùng cho mốc baseline (v3.11.0).
ARG ESMINI_VERSION=v3.11.0
ARG ESMINI_SHA256=3c5b546f109356a1c5e7ab4351baf5be4daa6170a5518b3da29a6c3653d591a2
ADD --checksum=sha256:${ESMINI_SHA256} \
    https://github.com/esmini/esmini/releases/download/${ESMINI_VERSION}/esmini-bin_Linux.zip /tmp/esmini.zip
RUN python -c "import zipfile; zipfile.ZipFile('/tmp/esmini.zip').extractall('/opt')" \
    && mkdir -p /opt/esmini-min/bin \
    && cp /opt/esmini/bin/esmini /opt/esmini/bin/dat2csv /opt/esmini-min/bin/ \
    && chmod 755 /opt/esmini-min/bin/*

FROM python:3.12-slim AS base
WORKDIR /app
# Thư viện esmini/dat2csv liên kết động; chạy --headless không cần X server.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 libx11-6 libxrandr2 libxinerama1 libfontconfig1 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=esmini /opt/esmini-min/bin /opt/esmini/bin
ENV ESMINI_BIN=/opt/esmini/bin/esmini \
    MPLBACKEND=Agg
COPY apps/api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
ENV PYTHONPATH=/app
RUN useradd --create-home appuser && mkdir -p /var/lib/scenariominer/artifacts && chown -R appuser:appuser /app /var/lib/scenariominer

FROM base AS app
COPY apps/api/scenariominer ./scenariominer
USER appuser
EXPOSE 8000
CMD ["uvicorn", "scenariominer.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM alpine:3.22 AS carla-agents
RUN apk add --no-cache git \
    && git clone --depth 1 --branch 0.9.16 --filter=blob:none --sparse https://github.com/carla-simulator/carla.git /source \
    && git -C /source sparse-checkout set PythonAPI/carla/agents

FROM base AS carla-review
ADD https://codeload.github.com/carla-simulator/scenario_runner/zip/refs/tags/v0.9.16 /tmp/scenario-runner.zip
COPY --from=carla-agents /source/PythonAPI/carla/agents /opt/carla-python/agents
RUN python -m zipfile -e /tmp/scenario-runner.zip /opt \
    && sed -e '/^numpy==/d' -e '/^xmlschema==/d' \
           -e 's/^opencv-python==.*/opencv-python-headless>=4.12,<5/' \
           /opt/scenario_runner-0.9.16/requirements.txt > /tmp/carla-requirements.txt \
    && pip install --no-cache-dir -r /tmp/carla-requirements.txt carla==0.9.16 imageio-ffmpeg==0.8.1 \
    && pip check \
    && rm /tmp/scenario-runner.zip /tmp/carla-requirements.txt
ENV PYTHONPATH=/app:/opt/carla-python \
    SCENARIO_RUNNER_ROOT=/opt/scenario_runner-0.9.16
COPY apps/api/scenariominer ./scenariominer
USER appuser

FROM app AS default
