# ---------- 阶段一：构建前端（React + Vite + PWA） ----------
FROM node:24-alpine AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- 阶段二：运行后端（FastAPI + SQLite，静态托管前端） ----------
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATA_DIR=/app/data \
    HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# 前端构建产物交给 FastAPI 静态托管（默认读取 /app/frontend/dist）
COPY --from=frontend /web/dist ./frontend/dist

VOLUME ["/app/data"]
EXPOSE 8000

CMD ["python", "-m", "research_agent.server", "--host", "0.0.0.0", "--port", "8000"]
