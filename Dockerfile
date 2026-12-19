ARG PYTHON_VERSION=3.12
FROM oven/bun:1.5.0 AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/bun.lock ./
RUN bun install --frozen-lockfile
COPY frontend/ ./
RUN bun run build

FROM python:${PYTHON_VERSION}-slim
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /usr/local/bin/uv
COPY backend/pyproject.toml backend/uv.lock ./backend/
COPY backend/src ./backend/src
RUN uv sync --project backend --locked --no-dev
COPY --from=frontend-build /app/frontend/dist ./frontend/dist
ENV ENGRAM_DB_PATH=/data/engram.db
EXPOSE 8000
CMD ["/app/backend/.venv/bin/uvicorn", "engram.main:app", "--host", "0.0.0.0", "--port", "8000"]
