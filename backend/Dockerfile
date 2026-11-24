FROM python:3.12-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts

# El audio llega de un cliente cualquiera y lo decodifica FFmpeg (vía
# PyAV) — un parser grande y expuesto a archivos no confiables. Correr
# como root no es necesario para nada de lo que hace esta app, así que
# un bug ahí no debería tener más privilegio del que necesita.
# -u 1000 para que coincida con el dueño real de ./storage en el host
# (bind mount), y así no haya problemas de permisos al escribir.
RUN mkdir -p /app/storage/audios \
    /app/storage/transcriptions \
    /app/storage/summaries \
    /app/storage/hf-cache \
    && useradd --uid 1000 --create-home --shell /usr/sbin/nologin appuser \
    && chown -R appuser:appuser /app

# Guarda la caché de descarga del modelo de Whisper en el volumen
# montado (./storage en el host) en vez de la capa del contenedor — sin
# esto, cada reconstrucción del contenedor descarga el modelo entero
# (hasta ~483MB) de nuevo en la primera transcripción real.
ENV HF_HOME=/app/storage/hf-cache

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
