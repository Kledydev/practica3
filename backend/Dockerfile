# GlobeGuide AI — imagen del backend FastAPI
#
# Se usa la imagen slim oficial y `psycopg[binary]`, que incluye la libreria
# de Postgres: no hace falta compilar ni instalar libpq en la imagen.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Las dependencias cambian menos que el codigo: esta capa se reutiliza.
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY app ./app
COPY scripts ./scripts
COPY sample_docs ./sample_docs

# Usuario sin privilegios: si el proceso se ve comprometido, no es root.
RUN useradd --create-home --uid 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Render inyecta $PORT; en local se usa 8000.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
