# The API and the commands that prepare its data. Build from the root of the repository.
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /bin/
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0 UV_COMPILE_BYTECODE=1
WORKDIR /app
# First only the libraries, so that a change in our code does not install them again.
COPY uv.lock pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-workspace
COPY packages packages
COPY services services
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable
# The search models are part of the image, so a new server needs no other website to start.
COPY infrastructure/download_models.py /tmp/
RUN --mount=type=cache,target=/hf \
    HF_HOME=/hf .venv/bin/python /tmp/download_models.py && cp -r /hf /models

FROM python:3.13-slim
RUN useradd --system --uid 10001 rxassist
WORKDIR /app
COPY --from=build /models /models
COPY --from=build /app/.venv .venv
COPY packages/core/alembic.ini packages/core/*.txt packages/core/
COPY packages/core/migrations packages/core/migrations
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 HF_HOME=/models HF_HUB_OFFLINE=1
USER rxassist
EXPOSE 8000
CMD ["uvicorn", "rxassist_api.main:create_app", "--factory", "--host", "0.0.0.0", "--no-access-log"]
