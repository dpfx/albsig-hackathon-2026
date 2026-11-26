FROM python:3.13-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"

# Run as the developer's user/group id (HOST_UID/HOST_GID from .env, default 1000) so the
# container can write to the bind mount and files it creates there (e.g. new migrations)
# belong to the developer on Linux/WSL instead of root.
# --non-unique: the id may already exist in the image (e.g. group 20 on macOS).
ARG HOST_UID=1000
ARG HOST_GID=1000
RUN groupadd --non-unique --gid "$HOST_GID" app \
    && useradd --non-unique --create-home --uid "$HOST_UID" --gid "$HOST_GID" app \
    && mkdir -p /opt/venv /app \
    && chown app:app /opt/venv /app
USER app
WORKDIR /app

# The virtualenv lives in /opt/venv, outside the /app bind mount, so mounting
# the source code never hides the installed packages.
COPY --chown=app:app pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/home/app/.cache/uv,uid=${HOST_UID},gid=${HOST_GID} uv sync --frozen

EXPOSE 8000


FROM base AS dev
# uv sync is a no-op when nothing changed; it picks up dependencies a teammate added.
CMD ["sh", "-c", "uv sync --frozen && alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"]


FROM base AS prod
COPY --chown=app:app . .
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2"]
