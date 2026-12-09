"""Endpoints de la base de conocimientos.

Todos exigen autenticacion. Los documentos son compartidos: el catalogo es
una fuente comun de informacion turistica, no un recurso privado. El
aislamiento por usuario se aplica a las conversaciones.
"""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status

from app.auth.dependencies import CurrentUser, DbSession
from app.core.config import settings
from app.core.exceptions import ValidationError
from app.core.logging import get_logger
from app.rag.ingest import IngestMetadata, ingest_document
from app.schemas.document import (
    ChunkRead,
    DocumentDetail,
    DocumentRead,
    DocumentStats,
    DocumentUploadResponse,
)
from app.services import document_service

logger = get_logger(__name__)

router = APIRouter()


@router.post("", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    current_user: CurrentUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="PDF, TXT o Markdown")],
    country_code: Annotated[str | None, Form(max_length=2)] = None,
    country: Annotated[str | None, Form(max_length=120)] = None,
    region: Annotated[str | None, Form(max_length=160)] = None,
    city: Annotated[str | None, Form(max_length=160)] = None,
    category: Annotated[str, Form(max_length=40)] = "general",
    language: Annotated[str, Form(max_length=16)] = "es",
    source: Annotated[str, Form(max_length=160)] = "carga manual",
    title: Annotated[str | None, Form(max_length=255)] = None,
) -> DocumentUploadResponse:
    """Sube e indexa un documento en la base de conocimientos."""
    if not file.filename:
        raise ValidationError("El archivo no tiene nombre.", "missing_filename")

    contenido = await file.read()
    await file.close()

    if len(contenido) > settings.max_upload_bytes:
        raise ValidationError(
            f"El archivo supera el limite de {settings.max_upload_mb} MB.",
            "file_too_large",
        )

    metadata = IngestMetadata(
        country_code=country_code,
        country=country,
        region=region,
        city=city,
        category=category,
        language=language,
        source=source,
        title=title,
    )

    documento, fragmentos = ingest_document(
        db,
        data=contenido,
        original_filename=file.filename,
        metadata=metadata,
        uploaded_by=current_user.id,
    )
    logger.info(
        "Documento subido por %s: %s (%s fragmentos)",
        current_user.username,
        documento.id,
        fragmentos,
    )
    return DocumentUploadResponse(
        document=DocumentRead.model_validate(documento),
        chunks_created=fragmentos,
    )


@router.get("", response_model=list[DocumentRead])
def list_documents(
    db: DbSession,
    country_code: str | None = Query(default=None, max_length=2),
    category: str | None = Query(default=None, max_length=40),
    status_filter: str | None = Query(default=None, alias="status", max_length=16),
) -> list[DocumentRead]:
    """Lista los documentos de la base de conocimientos."""
    documentos = document_service.list_documents(
        db,
        country_code=country_code,
        category=category,
        status=status_filter,
    )
    return [DocumentRead.model_validate(documento) for documento in documentos]


@router.get("/stats", response_model=DocumentStats)
def document_stats(db: DbSession) -> DocumentStats:
    """Resumen de documentos y fragmentos indexados."""
    return DocumentStats(**document_service.stats(db))


@router.get("/{document_id}", response_model=DocumentDetail)
def read_document(document_id: uuid.UUID, db: DbSession) -> DocumentDetail:
    """Devuelve un documento con sus fragmentos (sin los embeddings)."""
    documento = document_service.get_document(db, document_id)
    fragmentos = document_service.list_chunks(db, document_id)
    return DocumentDetail(
        document=DocumentRead.model_validate(documento),
        chunks=[ChunkRead.model_validate(fragmento) for fragmento in fragmentos],
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> Response:
    """Borra un documento y todos sus fragmentos vectorizados."""
    document_service.delete_document(db, document_id)
    logger.info("Documento borrado por %s: %s", current_user.username, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
