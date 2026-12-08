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


def init_db() -> None:
    """Punto de entrada: activa extensiones y crea tablas."""
    from app.database.session import SessionLocal

    db = SessionLocal()
    try:
        create_extensions(db)
        create_tables(db)
        logger.info("Base de datos inicializada correctamente.")
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
