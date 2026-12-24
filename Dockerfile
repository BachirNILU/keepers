# docker run -p 8765:8765 -v ~/Pictures:/photos:ro -v keepers:/data ghcr.io/bachirnilu/keepers
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npx tsc --noEmit && npx vite build --outDir /static

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 KEEPERS_HOME=/data KEEPERS_HOST=0.0.0.0 KEEPERS_SKIP_WEB=1
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE hatch_build.py ./
COPY src/ src/
COPY --from=web /static src/keepers/static
RUN pip install --no-cache-dir ".[all]" && useradd --create-home keepers && mkdir /data && chown keepers /data
USER keepers
VOLUME /data
EXPOSE 8765
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health')"
ENTRYPOINT ["keepers", "open", "--no-browser"]
