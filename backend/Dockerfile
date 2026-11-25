FROM python:3.13-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"

# Run as uid 1000 so files created in the bind mount (e.g. new migrations)
# belong to the developer on Linux/WSL instead of root.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /opt/venv /app \
    && chown app:app /opt/venv /app
USER app
WORKDIR /app

# The virtualenv lives in /opt/venv, outside the /app bind mount, so mounting
# the source code never hides the installed packages.
COPY --chown=app:app pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/home/app/.cache/uv,uid=1000 uv sync --frozen

EXPOSE 8000


FROM base AS dev
# uv sync is a no-op when nothing changed; it picks up dependencies a teammate added.
CMD ["sh", "-c", "uv sync --frozen && alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"]


FROM base AS prod
COPY --chown=app:app . .
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2"]
