FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.16 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY gridworld/ ./gridworld/
COPY levels/ ./levels/
ENV PATH="/app/.venv/bin:"
ENV GRIDWORLD_BIND=0.0.0.0
ENTRYPOINT ["python", "-m", "gridworld.api_render"]
CMD ["--level", "levels/n0.json"]
