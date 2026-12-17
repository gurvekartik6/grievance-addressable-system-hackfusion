FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY locks locks
COPY backend backend
COPY scripts scripts
RUN python scripts/install_dependencies.py --profile production --require-lock && useradd --create-home appuser
COPY alembic.ini ./
COPY migrations migrations
COPY data data
USER appuser
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
