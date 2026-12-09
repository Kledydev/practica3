"""Modelo ORM de documento de la base de conocimientos.

Un documento es el registro que ve el usuario que lo sube: nombre original,
metadatos geograficos, hash del contenido y estado de indexacion. Los
fragmentos vectorizados viven en `tourism_chunks` y se borran en cascada.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Document(Base):
    """Documento cargado en la base de conocimientos."""

    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True, index=True)
    country: Mapped[str | None] = mapped_column(String(120), nullable=True)
    region: Mapped[str | None] = mapped_column(String(160), nullable=True)
    city: Mapped[str | None] = mapped_column(String(160), nullable=True)
    category: Mapped[str] = mapped_column(
        String(40), default="general", nullable=False
    )
    language: Mapped[str] = mapped_column(String(16), default="es", nullable=False)
    source: Mapped[str] = mapped_column(
        String(160), default="carga manual", nullable=False
    )
    # SHA-256 del contenido original: evita indexar dos veces el mismo archivo.
    sha256: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(16), default="pending", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    chunks: Mapped[list["TourismChunk"]] = relationship(  # noqa: F821
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="TourismChunk.chunk_index",
    )

    @property
    def location_label(self) -> str:
        """Jerarquia legible del documento."""
        partes = [p for p in (self.city, self.region, self.country) if p]
        return ", ".join(partes) if partes else "sin ubicacion"

    def __repr__(self) -> str:
        return f"<Document {self.title!r} ({self.status})>"
