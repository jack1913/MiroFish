# ---- 前端 ----
FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
COPY locales /app/locales
RUN npm run build

# ---- Python 依赖与模型 ----
FROM python:3.12-bookworm AS backend
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /bin/
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 HF_HOME=/opt/huggingface
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
# 图谱检索和 Twitter 推荐使用的模型。打进镜像，启动后不再下载。
RUN .venv/bin/python -c "\
from huggingface_hub import snapshot_download; \
snapshot_download('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', ignore_patterns=['*.bin', '*.h5', '*.ot', '*.msgpack', 'onnx/*', 'openvino/*']); \
snapshot_download('Twitter/twhin-bert-base', ignore_patterns=['*.bin', '*.h5', '*.ot', '*.msgpack'])"

# ---- 运行镜像 ----
FROM python:3.12-slim-bookworm
RUN apt-get update \
  && apt-get install -y --no-install-recommends libcairo2 libgomp1 \
  && apt-get clean
# PyTorch 默认按宿主机核数开线程，而且每个调用线程各开一组。在核数很多的主机
# （如 Railway）上会超过容器的线程上限，进程直接崩溃（libgomp: Thread creation failed）。
ENV PATH=/app/backend/.venv/bin:$PATH \
    FLASK_HOST=0.0.0.0 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/opt/huggingface \
    OMP_NUM_THREADS=4 \
    PORT=3000
WORKDIR /app/backend
COPY --from=backend /opt/huggingface /opt/huggingface
COPY --from=backend /app/backend/.venv ./.venv
COPY backend ./
COPY locales /app/locales
COPY skills /app/skills
COPY --from=frontend /app/frontend/dist /app/frontend/dist

EXPOSE 3000
CMD ["python", "run.py"]
