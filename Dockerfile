FROM node:22-bookworm-slim AS ui
WORKDIR /client
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src/ src/
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /service
COPY requirements.txt deployment.lock ./
RUN python -m pip install --no-cache-dir -r requirements.txt -c deployment.lock && python -m pip check && useradd --create-home twiggy
COPY app/ app/
COPY --from=ui /client/dist/ web/
USER twiggy
EXPOSE 8000
CMD ["sh","-c","exec python -m uvicorn app.genie:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
