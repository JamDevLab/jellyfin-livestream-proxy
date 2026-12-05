# Pinned by digest (multi-arch index); Dependabot updates it.
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604

# Non-root user; the mounted /data directory must be writable by it
# (use `user:` in compose or chown the host directory).
RUN useradd --create-home --uid 1000 proxy \
    && mkdir /data \
    && chown proxy:proxy /data

WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/

ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    XDG_CACHE_HOME=/tmp/cache \
    JLP_DATA=/data \
    JLP_BIND=0.0.0.0 \
    JLP_PORT=5000

VOLUME /data
EXPOSE 5000
USER proxy

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD ["python", "-m", "jellyfin_livestream_proxy", "health"]

ENTRYPOINT ["python", "-m", "jellyfin_livestream_proxy"]
CMD ["run"]
