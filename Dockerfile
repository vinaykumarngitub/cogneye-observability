FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src

ENV PYTHONPATH=/app/src
ENV COGNEYE_HOST=0.0.0.0
ENV COGNEYE_PORT=8080
ENV COGNEYE_DB=/data/cogneye.db
ENV COGNEYE_API_KEYS=dev-key

VOLUME ["/data"]
EXPOSE 8080
CMD ["python", "-m", "cogneye.cli", "serve", "--host", "0.0.0.0", "--port", "8080", "--db", "/data/cogneye.db"]

