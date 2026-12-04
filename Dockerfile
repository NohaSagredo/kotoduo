# Imagen de la API + frontend de Kotoduo.
FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH="/srv/.venv/bin:$PATH" TZ=America/Santiago

WORKDIR /srv
# requirements.txt se genera desde uv.lock (versiones exactas):
#   uv export --frozen --no-dev --no-hashes --no-emit-project -o requirements.txt
# Se instala con pip para no depender de que la versión de uv de la imagen lea el formato
# del lockfile (hallazgo de auditoría AUD-05).
COPY requirements.txt ./
RUN python -m venv /srv/.venv && pip install -r requirements.txt

COPY app ./app

# La aplicación no corre como root.
RUN useradd --system --uid 10001 kotoduo
USER kotoduo

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/salud')" || exit 1
CMD ["uvicorn", "app.main:crear_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--ws", "none"]
