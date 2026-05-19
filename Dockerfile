FROM python:3.13-slim

# Copy uv package manager
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Set working directory
WORKDIR /app

# Copy dependency files
COPY uv.lock pyproject.toml ./

# Install dependencies using uv (creates .venv)
RUN uv sync --frozen --no-dev

# Copy the rest of the application
COPY . .

# Add .venv/bin to PATH so we can run uvicorn directly
ENV PATH="/app/.venv/bin:$PATH"

# Run the application
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
