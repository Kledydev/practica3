"""Acceso vectorial a la tabla `tourism_chunks` con pgvector.

La tabla canónica del proyecto es `tourism_chunks` (definida en
`database/schema.sql`), no las tablas internas de `langchain-postgres`: asi
los fragmentos mantienen la clave foranea al documento y se borran en
cascada. La consulta usa el operador de distancia coseno de pgvector y el
indice HNSW `idx_tourism_chunks_embedding`.
"""
from __future__ import annotations

import unicodedata
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.tourism_chunk import TourismChunk

_ACCENTUADAS = "áéíóúüñ"
_SIN_ACENTO = "aeiouun"


def _normalize_text(value: str) -> str:
    """Minusculas y sin tildes, en Python."""
    descompuesto = unicodedata.normalize("NFKD", value.strip().lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _normalized_column(column):
    """Expresion SQL que compara textos sin mayusculas ni tildes.

    `translate` resuelve el caso espanol sin depender de la extension
    `unaccent`, que no esta garantizada en todos los planes de Neon.
    """
    return func.translate(func.lower(column), _ACCENTUADAS, _SIN_ACENTO)


@dataclass(frozen=True)
class ChunkMatch:
    """Fragmento recuperado con su distancia coseno."""

    chunk: TourismChunk
    distance: float

    @property
    def similarity(self) -> float:
        """Similitud en [0, 1] aproximadamente (1 - distancia coseno)."""
        return max(0.0, min(1.0, 1.0 - self.distance))


def insert_chunks(
    db: Session,
    document: Document,
    contents: list[str],
    vectors: list[list[float]],
) -> list[TourismChunk]:
    """Inserta los fragmentos de un documento ya vectorizados."""
    if len(contents) != len(vectors):
        raise ValueError("Cada fragmento debe tener exactamente un vector.")

    fragmentos: list[TourismChunk] = []
    for indice, (contenido, vector) in enumerate(zip(contents, vectors, strict=True)):
        fragmento = TourismChunk(
            document_id=document.id,
            content=contenido,
            embedding=vector,
            country_code=document.country_code,
            country=document.country,
            region=document.region,
            city=document.city,
            category=document.category,
            language=document.language,
            doc_name=document.title,
            source=document.source,
            chunk_index=indice,
        )
        db.add(fragmento)
        fragmentos.append(fragmento)
    return fragmentos


def search_chunks(
    db: Session,
    query_vector: list[float],
    *,
    country_code: str | None = None,
    country: str | None = None,
    region: str | None = None,
    city: str | None = None,
    category: str | None = None,
    top_k: int = 6,
    max_distance: float | None = None,
) -> list[ChunkMatch]:
    """Busca los fragmentos mas similares, con filtros geograficos opcionales.

    Los filtros se comparan sin distinguir mayusculas/minusculas: el catalogo
    usa "Manabi" y el usuario puede escribir "manabí" o "MANABI". El indice
    HNSW no se usa para los filtros de texto, pero la tabla geografica si
    tiene un indice compuesto; con el tamano de este proyecto es suficiente.
    """
    if not query_vector:
        return []

    distance = TourismChunk.embedding.cosine_distance(query_vector)
    statement = select(TourismChunk, distance.label("distance"))

    if country_code:
        statement = statement.where(
            func.upper(TourismChunk.country_code) == country_code.strip().upper()
        )
    if country:
        statement = statement.where(
            _normalized_column(TourismChunk.country) == _normalize_text(country)
        )
    if region:
        statement = statement.where(
            _normalized_column(TourismChunk.region) == _normalize_text(region)
        )
    if city:
        statement = statement.where(
            _normalized_column(TourismChunk.city) == _normalize_text(city)
        )
    if category:
        statement = statement.where(
            _normalized_column(TourismChunk.category) == _normalize_text(category)
        )

    limite = max_distance if max_distance is not None else None
    if limite is not None:
        statement = statement.where(distance <= limite)

    statement = statement.order_by(distance).limit(max(1, top_k))

    filas = db.execute(statement).all()
    return [
        ChunkMatch(chunk=fragmento, distance=float(valor))
        for fragmento, valor in filas
    ]


def count_chunks(db: Session, document_id: uuid.UUID | None = None) -> int:
    """Cuenta fragmentos indexados (de un documento o de toda la base)."""
    statement = select(func.count(TourismChunk.id))
    if document_id is not None:
        statement = statement.where(TourismChunk.document_id == document_id)
    return int(db.execute(statement).scalar_one())


def delete_chunks_for_document(db: Session, document_id: uuid.UUID) -> int:
    """Borra los fragmentos de un documento y devuelve cuantos elimino."""
    from sqlalchemy import delete

    resultado = db.execute(
        delete(TourismChunk).where(TourismChunk.document_id == document_id)
    )
    return int(resultado.rowcount or 0)


def chunk_to_source(match: ChunkMatch) -> dict[str, Any]:
    """Convierte un fragmento recuperado en una fuente para el frontend."""
    chunk = match.chunk
    return {
        "kind": "rag",
        "title": chunk.doc_name,
        "document_id": str(chunk.document_id),
        "detail": chunk.content[:500],
        "url": None,
        "location": ", ".join(
            parte for parte in (chunk.city, chunk.region, chunk.country) if parte
        )
        or "sin ubicacion",
        "category": chunk.category,
        "language": chunk.language,
        "chunk_index": chunk.chunk_index,
        "similarity": round(match.similarity, 4),
    }
