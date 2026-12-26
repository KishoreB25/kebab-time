FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY backend/pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

COPY backend/app ./app
COPY backend/alembic.ini* ./
COPY backend/alembic* ./alembic/
COPY backend/scripts* ./scripts/
COPY twiggy_genie_v1 ./twiggy_genie_v1

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
