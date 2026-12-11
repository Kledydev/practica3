"""Endpoint de salud: comprueba que cada pieza del sistema responde.

`GET /api/health` informa del estado de:
- la base de datos (conexion real a Postgres),
- la extension pgvector,
- el proveedor de IA (comprobacion real contra la API, con cache),
- el vector store.

El campo `status` es "ok" solo si la base de datos y el vector store estan
operativos. El proveedor de IA se informa aparte porque su caida no impide
que la app sirva el resto de funciones.
"""
from __future__ import annotations

import time

from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import settings
from app.core.logging import get_logger
from app.database.session import engine

logger = get_logger(__name__)

router = APIRouter()

# Cache del estado del proveedor de IA: no queremos gastar cuota en cada
# peticion de salud. El TTL evita repetir la comprobacion en rafagas.
_LLM_CACHE: dict[str, object] = {"checked_at": 0.0, "ok": False, "detail": "sin comprobar"}
_LLM_CACHE_TTL_SECONDS = 300.0


def _check_database() -> bool:
    """Comprueba la conexion a Postgres."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.warning("Fallo la comprobacion de base de datos: %s", exc)
        return False


def _check_pgvector() -> bool:
    """Comprueba que la extension pgvector este instalada."""
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).first()
        return row is not None
    except Exception as exc:
        logger.warning("Fallo la comprobacion de pgvector: %s", exc)
        return False


def _check_vector_store() -> bool:
    """Comprueba que la tabla vectorial y su indice existen."""
    try:
        with engine.connect() as conn:
            tabla = conn.execute(
                text("SELECT to_regclass('public.tourism_chunks')")
            ).scalar()
            indice = conn.execute(
                text("SELECT to_regclass('public.idx_tourism_chunks_embedding')")
            ).scalar()
        return tabla is not None and indice is not None
    except Exception as exc:
        logger.warning("Fallo la comprobacion del vector store: %s", exc)
        return False


def _check_memory() -> bool:
    """Comprueba que existan las tablas de memoria de LangGraph."""
    try:
        with engine.connect() as conn:
            tablas = [
                conn.execute(
                    text("SELECT to_regclass('public.checkpoints')")
                ).scalar(),
                conn.execute(
                    text("SELECT to_regclass('public.checkpoint_writes')")
                ).scalar(),
            ]
        return all(tabla is not None for tabla in tablas)
    except Exception as exc:
        logger.warning("Fallo la comprobacion de la memoria: %s", exc)
        return False


def _check_llm() -> dict[str, object]:
    """Comprueba el proveedor de IA con una llamada minima (cacheada)."""
    now = time.monotonic()
    if now - float(_LLM_CACHE["checked_at"]) < _LLM_CACHE_TTL_SECONDS:
        return _LLM_CACHE

    detail = "ok"
    ok = False

    if settings.llm_provider != "gemini":
        detail = f"proveedor '{settings.llm_provider}' sin verificacion automatica"
        ok = True
    elif not settings.google_api_key:
        detail = "falta GOOGLE_API_KEY"
        ok = False
    else:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            llm = ChatGoogleGenerativeAI(
                model=settings.llm_model,
                google_api_key=settings.google_api_key,
                max_retries=1,
            )
            response = llm.invoke("ping")
            text_out = (
                response.content
                if isinstance(response.content, str)
                else str(response.content)
            )
            ok = bool(text_out.strip())
            detail = "ok" if ok else "respuesta vacia"
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
            ok = False
            logger.warning("Fallo la comprobacion del modelo: %s", exc)

    _LLM_CACHE.update({"checked_at": now, "ok": ok, "detail": detail})
    return _LLM_CACHE


@router.get("")
async def health_check() -> dict[str, object]:
    """Estado de salud del backend y de sus dependencias."""
    database_ok = _check_database()
    pgvector_ok = _check_pgvector() if database_ok else False
    vector_store_ok = _check_vector_store() if (database_ok and pgvector_ok) else False
    memory_ok = _check_memory() if database_ok else False
    llm_info = _check_llm()

    status_value = (
        "ok" if (database_ok and vector_store_ok and memory_ok) else "degraded"
    )

    return {
        "status": status_value,
        "database": database_ok,
        "vector_store": vector_store_ok,
        "memory": memory_ok,
        "llm": bool(llm_info["ok"]),
        "llm_detail": llm_info["detail"],
        "llm_model": settings.llm_model,
        "embedding_model": settings.embedding_model,
        "pgvector": pgvector_ok,
        "version": "0.1.0",
        "app": settings.app_name,
    }
