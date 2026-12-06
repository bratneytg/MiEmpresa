# --- 1) Compilar la web ---
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# --- 2) Servidor (API + worker) ---
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    MIEMPRESA_DATA_DIR=/data MIEMPRESA_STATIC_DIR=/app/web MIEMPRESA_PROJECTS_DIR=/proyectos
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=web /web/dist ./web
RUN useradd --uid 10001 --create-home miempresa && mkdir -p /data && chown miempresa /data
USER miempresa
EXPOSE 8750
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8750", "--proxy-headers", "--forwarded-allow-ips", "*"]
