"""Contrato Pydantic de la base de conocimientos (documentos y fragmentos)."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class DocumentRead(BaseModel):
    """Documento tal y como lo ve el frontend."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    original_filename: str
    title: str
    country_code: str | None
    country: str | None
    region: str | None
    city: str | None
    category: str
    language: str
    source: str
    sha256: str
    chunk_count: int
    uploaded_by: uuid.UUID | None
    status: str
    created_at: datetime


class ChunkRead(BaseModel):
    """Fragmento indexado de un documento.

    El embedding no se expone: son 768 floats que no aportan nada a la UI y
    aumentarian mucho la respuesta. Si se expone el numero de dimensiones,
    que es un unico entero y confirma que el fragmento se indexo con el
    modelo de embeddings configurado.
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    content: str
    country_code: str | None
    country: str | None
    region: str | None
    city: str | None
    category: str
    language: str
    doc_name: str
    source: str
    chunk_index: int
    embedding_dimensions: int
    created_at: datetime


class DocumentDetail(BaseModel):
    """Documento con todos sus fragmentos."""

    document: DocumentRead
    chunks: list[ChunkRead]


class DocumentUploadResponse(BaseModel):
    """Resultado de indexar un documento."""

    document: DocumentRead
    chunks_created: int
    message: str = "Documento indexado correctamente."


class DocumentStats(BaseModel):
    """Resumen de la base de conocimientos."""

    documents: int
    chunks: int
    by_category: dict[str, int]
    by_country: dict[str, int]
    latest: list[dict[str, Any]] = []
