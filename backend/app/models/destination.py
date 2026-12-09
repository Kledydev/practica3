"""Modelo ORM del catalogo geografico."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class Destination(Base):
    """Destino del catalogo: pais, region y ciudad.

    La jerarquia se guarda en columnas separadas (no en un JSON) para poder
    filtrar por indice: la recuperacion RAG necesita filtrar por pais, region
    y ciudad.
    """

    __tablename__ = "destinations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    city: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="catalogo", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        partes = [self.country]
        if self.region:
            partes.append(self.region)
        if self.city:
            partes.append(self.city)
        return f"<Destination {' > '.join(partes)}>"
