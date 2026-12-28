# Stage 1: Build mobile-first React frontend
FROM node:22-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python 3.11 FastAPI runtime for Google Cloud Run (non-root user)
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    COOKIE_SECURE=true \
    PORT=8080

RUN groupadd --system appuser && useradd --system --gid appuser --create-home appuser

WORKDIR /app
COPY backend/requirements.lock ./backend/requirements.lock
RUN pip install --no-cache-dir -r backend/requirements.lock

COPY --chown=appuser:appuser backend/ ./backend/
COPY --from=frontend-builder --chown=appuser:appuser /app/frontend/dist ./frontend/dist
RUN mkdir -p /app/backend/data && chown -R appuser:appuser /app/backend/data

USER appuser
WORKDIR /app/backend
EXPOSE 8080
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
