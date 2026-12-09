"""Servicio de la base de conocimientos.

Los documentos son **compartidos** entre usuarios: cualquier usuario
autenticado puede consultarlos, subirlos y borrarlos. El aislamiento por
usuario se aplica a las conversaciones y a su memoria, no al catalogo
documental, que es una fuente comun de informacion.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.document import Document
from app.models.tourism_chunk import TourismChunk


def list_documents(
    db: Session,
    *,
    country_code: str | None = None,
    category: str | None = None,
    status: str | None = None,
) -> list[Document]:
    """Lista los documentos, del mas reciente al mas antiguo."""
    statement = select(Document)
    if country_code:
        statement = statement.where(
            func.upper(Document.country_code) == country_code.strip().upper()
        )
    if category:
        statement = statement.where(
            func.lower(Document.category) == category.strip().lower()
        )
    if status:
        statement = statement.where(Document.status == status.strip().lower())
    statement = statement.order_by(Document.created_at.desc())
    return list(db.execute(statement).scalars().all())


def get_document(db: Session, document_id: uuid.UUID) -> Document:
    """Devuelve un documento o lanza 404."""
    documento = db.get(Document, document_id)
    if documento is None:
        raise NotFoundError("El documento no existe.", "document_not_found")
    return documento


def list_chunks(db: Session, document_id: uuid.UUID) -> list[TourismChunk]:
    """Fragmentos de un documento, en orden de aparicion."""
    statement = (
        select(TourismChunk)
        .where(TourismChunk.document_id == document_id)
        .order_by(TourismChunk.chunk_index)
    )
    return list(db.execute(statement).scalars().all())


def delete_document(db: Session, document_id: uuid.UUID) -> None:
    """Borra un documento y sus fragmentos (cascada)."""
    documento = get_document(db, document_id)
    db.delete(documento)
    db.commit()


def stats(db: Session) -> dict[str, Any]:
    """Resumen de la base de conocimientos para el panel de administracion."""
    total_documentos = int(
        db.execute(select(func.count(Document.id))).scalar_one()
    )
    total_fragmentos = int(
        db.execute(select(func.count(TourismChunk.id))).scalar_one()
    )

    por_categoria = {
        categoria: int(total)
        for categoria, total in db.execute(
            select(Document.category, func.count(Document.id))
            .group_by(Document.category)
            .order_by(Document.category)
        ).all()
    }
    por_pais = {
        (pais or "sin pais"): int(total)
        for pais, total in db.execute(
            select(Document.country, func.count(Document.id))
            .group_by(Document.country)
            .order_by(Document.country)
        ).all()
    }
    ultimos = [
        {
            "id": str(documento.id),
            "title": documento.title,
            "country": documento.country,
            "city": documento.city,
            "category": documento.category,
            "chunk_count": documento.chunk_count,
            "created_at": documento.created_at.isoformat(),
        }
        for documento in db.execute(
            select(Document).order_by(Document.created_at.desc()).limit(5)
        )
        .scalars()
        .all()
    ]

    return {
        "documents": total_documentos,
        "chunks": total_fragmentos,
        "by_category": por_categoria,
        "by_country": por_pais,
        "latest": ultimos,
    }
