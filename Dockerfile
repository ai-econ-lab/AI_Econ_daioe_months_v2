# ------------------------------- Builder Stage ------------------------------ #
# The full image, not slim: multimark has no wheel and needs a C compiler.
FROM python:3.14-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

# Use the image's Python, and compile bytecode here because the app's user
# cannot write to the environment at runtime.
ENV UV_PROJECT_ENVIRONMENT=/app/.venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Install deps from lockfile (cache uv downloads for faster rebuilds).
# This is a flat Shiny app, so only install dependencies, not a package.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project


# ------------------------------ Production Stage ---------------------------- #
# Same Debian release as the builder, so the compiled package keeps working.
FROM python:3.14-slim-bookworm AS production

# Install Chromium for kaleido PNG export (sandbox disabled by default in choreographer)
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces runs containers as user 1000
RUN useradd --create-home --uid 1000 app

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

# Copy only what the app needs at runtime
COPY app.py _brand.yml ./
COPY logos ./logos
COPY md_files ./md_files
COPY data ./data
COPY src ./src

USER app

# Requirement for deployment at hf
EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:7860/', timeout=4)"]

CMD ["shiny", "run", "app.py", "--host", "0.0.0.0", "--port", "7860"]
