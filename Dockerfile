FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CLOUDPULSE_HOST=0.0.0.0 \
    CLOUDPULSE_PORT=8080 \
    CLOUDPULSE_DB_PATH=/data/cloudpulse.db

RUN addgroup --system cloudpulse && adduser --system --ingroup cloudpulse cloudpulse \
    && mkdir -p /app /data \
    && chown -R cloudpulse:cloudpulse /app /data

WORKDIR /app
COPY --chown=cloudpulse:cloudpulse cloudpulse /app/cloudpulse
COPY --chown=cloudpulse:cloudpulse web /app/web

USER cloudpulse
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=3)" || exit 1

CMD ["python3", "-m", "cloudpulse", "serve"]
