"""Memoria persistente del agente en Postgres.

LangGraph guarda el estado de cada hilo en las tablas `checkpoints`,
`checkpoint_blobs` y `checkpoint_writes`, creadas por `PostgresSaver.setup()`.
La clave es el `thread_id` de la conversacion: dos usuarios con hilos
distintos no pueden leer el estado del otro.

Se abre una conexion por peticion (psycopg 3) en lugar de mantener una
conexion global: Neon suspende el compute al cabo de unos minutos y una
conexion de larga vida acabaria rota. El coste de reconectar es bajo frente
al de un checkpointer que falla de forma intermitente.
"""
from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_setup_lock = threading.Lock()
_tables_ready = False


def checkpointer_dsn() -> str:
    """Convierte la URL de SQLAlchemy en un DSN valido para psycopg."""
    url = settings.database_url
    for prefijo in ("postgresql+psycopg://", "postgresql+psycopg2://"):
        if url.startswith(prefijo):
            return "postgresql://" + url[len(prefijo) :]
    return url


def _connect() -> psycopg.Connection:
    return psycopg.connect(
        checkpointer_dsn(),
        autocommit=True,
        prepare_threshold=0,
        row_factory=dict_row,
        connect_timeout=15,
    )


def ensure_checkpoint_tables() -> None:
    """Crea las tablas del checkpointer una sola vez por proceso.

    `setup()` es idempotente: crea las tablas e indices que falten. Se llama
    desde `init_db()` al arrancar y de nuevo, de forma perezosa, antes de la
    primera lectura de memoria.
    """
    global _tables_ready
    if _tables_ready:
        return

    with _setup_lock:
        if _tables_ready:
            return
        with _connect() as conn:
            PostgresSaver(conn).setup()
        _tables_ready = True
        logger.info("Tablas de checkpoints de LangGraph listas.")


@contextmanager
def checkpointer_session() -> Iterator[PostgresSaver]:
    """Entrega un `PostgresSaver` conectado y lo cierra al terminar."""
    ensure_checkpoint_tables()
    with _connect() as conn:
        yield PostgresSaver(conn)


def delete_thread(thread_id: str) -> None:
    """Borra la memoria de un hilo (al eliminar su conversacion)."""
    try:
        with checkpointer_session() as saver:
            saver.delete_thread(thread_id)
    except Exception as exc:  # no debe impedir borrar el historial visible
        logger.warning("No se pudo borrar el checkpoint %s: %s", thread_id, exc)
