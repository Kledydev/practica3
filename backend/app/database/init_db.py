"""Inicializacion de la base de datos.

Crea la extension pgvector y las tablas de la aplicacion. Es idempotente:
se puede ejecutar varias veces sin romper nada.
"""
from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.session import Base, engine

logger = logging.getLogger(__name__)


def create_extensions(db: Session) -> None:
    """Activa la extension pgvector (necesaria para el vector store)."""
    logger.info("Activando la extension pgvector...")
    db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    db.commit()


def create_tables(db: Session) -> None:
    """Crea las tablas definidas en los modelos ORM."""
    logger.info("Creando tablas de la aplicacion...")
    # Los modelos deben estar importados para que Base los conozca.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    db.commit()


def ensure_vector_indexes(db: Session) -> None:
    """Garantiza los indices de la tabla vectorial en bases ya existentes.

    `create_all` no anade indices a tablas que ya existen, asi que se crean
    con `IF NOT EXISTS`. El indice HNSW acelera la busqueda por distancia
    coseno; los otros dos aceleran los filtros geograficos y el borrado en
    cascada por documento.
    """
    db.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_tourism_chunks_embedding "
            "ON tourism_chunks USING hnsw (embedding vector_cosine_ops)"
        )
    )
    db.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_tourism_chunks_geo "
            "ON tourism_chunks (country_code, region, city)"
        )
    )
    db.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_tourism_chunks_document "
            "ON tourism_chunks (document_id)"
        )
    )
    db.commit()


def ensure_checkpoints() -> None:
    """Crea las tablas de memoria de LangGraph si faltan."""
    from app.memory.checkpointer import ensure_checkpoint_tables

    ensure_checkpoint_tables()


def init_db() -> None:
    """Punto de entrada: activa extensiones, crea tablas e indices."""
    from app.database.session import SessionLocal

    db = SessionLocal()
    try:
        create_extensions(db)
        create_tables(db)
        ensure_vector_indexes(db)
        ensure_checkpoints()
        logger.info("Base de datos inicializada correctamente.")
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
