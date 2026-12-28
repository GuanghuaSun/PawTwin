FROM python:3.14.4-slim-trixie@sha256:2409290aa375de35f6492db84c700067d5c4c2aacfaf770c155d7528fb68bcf1
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp HF_HUB_OFFLINE=1 \
    OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PAWTWIN_DINO_BACKEND=torch \
    PAWTWIN_STATE=/state PAWTWIN_BIND=127.0.0.1 PAWTWIN_PORT=8739 PAWTWIN_PUBLIC_PORT=8739
ENV MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=4194304
ENV PAWTWIN_KEY_FILE=/run/pawtwin-secret/key
WORKDIR /app
STOPSIGNAL SIGTERM
RUN --mount=type=bind,source=wheels,target=/wheels \
    --mount=type=bind,source=app/deploy/requirements-linux-amd64.lock,target=/requirements.lock \
    python -I -B -m pip --isolated install --no-index --no-compile --no-cache-dir \
      --find-links=/wheels --require-hashes --only-binary=:all: -r /requirements.lock \
    && python -I -B -m pip --isolated check
COPY fonts/usr/ /usr/
COPY app/ /app/
COPY check50.py manifest.json /opt/pawtwin/
USER 10001:10001
RUN python -I -B /opt/pawtwin/check50.py image
HEALTHCHECK --interval=10s --timeout=4s --start-period=90s --start-interval=2s --retries=3 \
    CMD ["python", "-I", "-B", "/opt/pawtwin/check50.py", "health"]
ENTRYPOINT ["python", "-I", "-B", "/opt/pawtwin/check50.py", "serve"]
