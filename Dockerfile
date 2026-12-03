FROM python:3.11-slim
WORKDIR /srv/pipeline-rescue

ENV PYTHONUNBUFFERED=1 \
    PIPELINE_RESCUE_HOSTED=1 \
    PIPELINE_RESCUE_ADAPTER=replay \
    PIPELINE_RESCUE_DATASET=v2
COPY pyproject.toml ./
COPY app ./app
COPY adapters ./adapters
COPY scenarios ./scenarios
COPY sql ./sql
COPY web ./web
RUN pip install --no-cache-dir . && useradd --create-home --uid 10001 demo
USER demo
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
CMD ["sh", "-c", "python -m app.db && python -m app.demo_limits && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
