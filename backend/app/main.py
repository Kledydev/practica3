"""Punto de entrada de la aplicacion FastAPI.

Configura CORS, logging, manejadores de excepciones y los routers.
El lifespan inicializa la base de datos al arrancar, de modo que un
despliegue en frio (Render) tenga las tablas listas sin pasos manuales.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Arranque y apagado de la aplicacion."""
    logger.info("Iniciando %s...", settings.app_name)

    # Crea la extension pgvector y las tablas si no existen. Es idempotente.
    try:
        from app.database.init_db import init_db

        init_db()
    except Exception as exc:
        # El servidor debe arrancar aunque la base falle: /api/health lo
        # reportara como "degraded" en lugar de dejar la app caída.
        logger.error("No se pudo inicializar la base de datos: %s", exc)

    logger.info(
        "Listo. Documentacion interactiva en /docs | Health en %s/health",
        settings.api_prefix,
    )
    yield
    logger.info("Apagando %s...", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    description=(
        "API del asistente turistico GlobeGuide AI. "
        "Expone autenticacion, conversaciones, chat con agente LangChain, "
        "base de conocimientos RAG y catalogo de destinos."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# --- CORS -----------------------------------------------------------------
# Lista explicita de origenes: nunca comodin, porque el backend envia
# credenciales y permitir cualquier origen permitiria el robo de token.
origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
    max_age=600,
)
logger.info("CORS habilitado para: %s", ", ".join(origins) if origins else "(ninguno)")

# --- Excepciones -----------------------------------------------------------
register_exception_handlers(app)


@app.middleware("http")
async def add_request_context(request: Request, call_next):
    """Registra method, path y codigo de estado de cada peticion."""
    response = await call_next(request)
    logger.info(
        "%s %s -> %s", request.method, request.url.path, response.status_code
    )
    return response


# --- Routers ---------------------------------------------------------------
app.include_router(api_router, prefix=settings.api_prefix)


# --- Raiz ------------------------------------------------------------------
@app.get("/", tags=["salud"])
async def root() -> dict[str, object]:
    """Informacion basica del servicio."""
    return {
        "app": settings.app_name,
        "version": "0.1.0",
        "docs": "/docs",
        "api": settings.api_prefix,
    }


@app.get("/livez", tags=["salud"])
async def liveness() -> dict[str, str]:
    """Sonda ligera para plataformas (sin consultar base ni modelo).

    Render comprueba este endpoint cada pocos segundos y aborta a los 5 s.
    `/api/health` hace comprobaciones reales (Neon + Gemini) y puede tardar
    mas que ese limite en un arranque en frio, por lo que no sirve como
    liveness probe.
    """
    return {"status": "alive"}


@app.get("/health", tags=["salud"])
async def health_root() -> JSONResponse:
    """Alias de `/api/health` en la raiz, para sondas de plataforma.

    Render y otras plataformas comprueban `/health` o `/` para saber si el
    servicio esta vivo.
    """
    from app.api.routes.health import health_check

    result = await health_check()
    code = (
        status.HTTP_200_OK
        if result.get("status") == "ok"
        else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return JSONResponse(status_code=code, content=result)
