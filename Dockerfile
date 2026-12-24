FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src PATH=/app/.venv/bin:$PATH
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
# The data volume takes its owner from this folder.
RUN useradd --create-home --uid 1000 app && install -d -o app /data
ENV DATA_DIR=/data

FROM base AS test
RUN uv sync --frozen
COPY . .
CMD ["sh", "-c", "ruff check . && ruff format --check . && pytest -q -p no:cacheprovider"]

FROM base AS app
COPY src ./src
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
    CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:8000/api/accounts', timeout=2)"]
CMD ["uvicorn", "--factory", "liubovi.interface.http.app:create_app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "3"]
