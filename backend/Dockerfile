FROM python:3.12-slim AS packages
WORKDIR /app
RUN python -m venv /venv
COPY requirements.txt .
# The cache keeps downloads between builds, and out of the image.
RUN --mount=type=cache,target=/root/.cache/pip /venv/bin/pip install -r requirements.txt

FROM python:3.12-slim
ENV PATH=/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    CHROMA_PERSIST_DIR=/data/chroma \
    LOG_DIR=/data/logs
WORKDIR /app
COPY --from=packages /venv /venv
COPY . .
RUN python -m compileall -q . \
    && useradd --uid 10001 --no-create-home app \
    && mkdir -p /data/chroma /data/logs \
    && chown -R app /data
USER app
EXPOSE 8000
# Only whether the server is up. /health also asks the model provider, and restarting this
# container wouldn't help when that one is down.
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --start-interval=1s \
    CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:8000/health/live', timeout=4)"]
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "10"]
