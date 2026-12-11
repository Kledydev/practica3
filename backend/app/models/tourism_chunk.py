"""Modelo ORM de fragmento vectorizado (`tourism_chunks`).

Cada fila guarda el texto del fragmento, su embedding de Gemini y los
metadatos geograficos que permiten el filtrado progresivo del retriever.
El tipo `vector(768)` corresponde a `gemini-embedding-2`.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.database.session import Base


class TourismChunk(Base):
    """Fragmento de documento indexado en pgvector."""

    __tablename__ = "tourism_chunks"

    __table_args__ = (
        Index(
            "idx_tourism_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("idx_tourism_chunks_geo", "country_code", "region", "city"),
        Index("idx_tourism_chunks_document", "document_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(settings.embedding_dimensions), nullable=False
    )
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    country: Mapped[str | None] = mapped_column(String(120), nullable=True)
    region: Mapped[str | None] = mapped_column(String(160), nullable=True)
    city: Mapped[str | None] = mapped_column(String(160), nullable=True)
    category: Mapped[str] = mapped_column(
        String(40), default="general", nullable=False
    )
    language: Mapped[str] = mapped_column(String(16), default="es", nullable=False)
    doc_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[str] = mapped_column(String(160), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    document: Mapped["Document"] = relationship(back_populates="chunks")  # noqa: F821

    @property
    def embedding_dimensions(self) -> int:
        """Numero de dimensiones del embedding almacenado.

        El vector no se expone por la API (son 768 floats que no aportan
        nada a la interfaz), pero su tamano si: confirma que el fragmento
        se indexo con el modelo de embeddings configurado.
        """
        return len(self.embedding) if self.embedding is not None else 0

    def __repr__(self) -> str:
        return f"<TourismChunk {self.doc_name!r} #{self.chunk_index}>"
