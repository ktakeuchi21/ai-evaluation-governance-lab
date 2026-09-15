FROM ghcr.io/astral-sh/uv:0.12.14 AS uv
FROM python:3.13-slim-bookworm
COPY --from=uv /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
ENV PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY services ./services
COPY scripts ./scripts
COPY fixtures ./fixtures
ARG SERVICE_PACKAGE=lab-orchestrator
RUN uv sync --locked --no-dev --no-editable --package "$SERVICE_PACKAGE" \
    && useradd --create-home --uid 10001 lab
USER lab
EXPOSE 8000
CMD ["uvicorn", "orchestrator.main:app", "--host", "0.0.0.0", "--port", "8000"]
