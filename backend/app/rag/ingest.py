"""Pipeline de ingesta: archivo -> texto -> fragmentos -> embeddings -> Postgres.

El pipeline es idempotente por contenido: el SHA-256 del archivo original
evita indexar dos veces el mismo documento. Si la indexacion falla, el
documento queda registrado con estado `failed` para poder diagnosticarlo y
reintentarlo subiendolo de nuevo.
"""
from __future__ import annotations

import re
import unicodedata
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, ModelError, ValidationError
from app.core.logging import get_logger
from app.models.document import Document
from app.rag.embeddings import embed_documents, normalize_vector
from app.rag.loaders import extract_text, file_extension, sha256_hex
from app.rag.splitters import split_text
from app.rag.vectorstore import insert_chunks

logger = get_logger(__name__)

# Categorias aceptadas. Se normalizan sin tildes antes de comparar.
DOCUMENT_CATEGORIES: tuple[str, ...] = (
    "general",
    "cultura",
    "historia",
    "gastronomia",
    "naturaleza",
    "aventura",
    "playa",
    "transporte",
    "alojamiento",
    "servicios",
    "eventos",
)


@dataclass(frozen=True)
class IngestMetadata:
    """Metadatos con los que se indexa un documento."""

    country_code: str | None = None
    country: str | None = None
    region: str | None = None
    city: str | None = None
    category: str = "general"
    language: str = "es"
    source: str = "carga manual"
    title: str | None = None


def _slug(value: str) -> str:
    """Minusculas y sin tildes, para comparar categorias."""
    normalizado = unicodedata.normalize("NFKD", value.strip().lower())
    return "".join(c for c in normalizado if not unicodedata.combining(c))


def normalize_category(value: str | None) -> str:
    """Valida y normaliza la categoria del documento."""
    categoria = _slug(value or "general") or "general"
    if categoria not in DOCUMENT_CATEGORIES:
        permitidas = ", ".join(DOCUMENT_CATEGORIES)
        raise ValidationError(
            f"Categoria no valida: '{value}'. Usa una de: {permitidas}.",
            "invalid_category",
        )
    return categoria


def _normalize_country_code(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    codigo = value.strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", codigo):
        raise ValidationError(
            "El codigo de pais debe tener dos letras (por ejemplo EC).",
            "invalid_country_code",
        )
    return codigo


def _truncate(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    limpio = value.strip()
    if not limpio:
        return None
    return limpio[:limit]


def _safe_filename(original_filename: str) -> str:
    """Nombre interno seguro; conserva la extension soportada."""
    extension = file_extension(original_filename)
    return f"{uuid.uuid4().hex}{extension}"


def _prepare_vectors(
    texts: list[str],
    embed_fn: Callable[[list[str]], list[list[float]]] | None,
) -> list[list[float]]:
    """Genera y valida los vectores de todos los fragmentos."""
    vectors = (embed_fn or embed_documents)(texts)

    if len(vectors) != len(texts):
        raise ModelError(
            "El modelo de embeddings devolvio un numero distinto de vectores "
            "que de fragmentos.",
            "embedding_count_mismatch",
        )

    preparados: list[list[float]] = []
    for vector in vectors:
        valores = [float(valor) for valor in vector]
        if len(valores) != settings.embedding_dimensions:
            raise ModelError(
                "El modelo de embeddings devolvio "
                f"{len(valores)} dimensiones; se esperaban "
                f"{settings.embedding_dimensions}.",
                "embedding_dimension_mismatch",
            )
        if not any(valores):
            raise ModelError("Uno de los embeddings esta vacio.", "empty_embedding")
        preparados.append(normalize_vector(valores))
    return preparados


def ingest_document(
    db: Session,
    *,
    data: bytes,
    original_filename: str,
    metadata: IngestMetadata | None = None,
    uploaded_by: uuid.UUID | None = None,
    embed_fn: Callable[[list[str]], list[list[float]]] | None = None,
) -> tuple[Document, int]:
    """Indexa un documento y devuelve (documento, numero de fragmentos)."""
    metadata = metadata or IngestMetadata()
    original = Path(original_filename or "documento").name

    extraido = extract_text(original, data)
    fragmentos = split_text(extraido.text)
    if not fragmentos:
        raise ValidationError(
            "El documento no genero ningun fragmento indexable.", "empty_document"
        )

    sha = sha256_hex(data)
    existente = db.execute(
        select(Document).where(Document.sha256 == sha)
    ).scalar_one_or_none()

    if existente is not None:
        if existente.status == "indexed":
            raise ConflictError(
                "Ese documento ya esta cargado en la base de conocimientos "
                f"(id {existente.id}).",
                "document_already_indexed",
            )
        # Un intento fallido anterior se descarta y se reintenta.
        logger.info("Reintentando documento fallido %s", existente.id)
        db.delete(existente)
        db.commit()

    titulo = _truncate(metadata.title, 255) or Path(original).stem[:255] or "Documento"
    documento = Document(
        filename=_safe_filename(original),
        original_filename=original[:255],
        title=titulo,
        country_code=_normalize_country_code(metadata.country_code),
        country=_truncate(metadata.country, 120),
        region=_truncate(metadata.region, 160),
        city=_truncate(metadata.city, 160),
        category=normalize_category(metadata.category),
        language=(metadata.language or "es").strip().lower()[:16] or "es",
        source=_truncate(metadata.source, 160) or "carga manual",
        sha256=sha,
        chunk_count=0,
        uploaded_by=uploaded_by,
        status="pending",
    )
    db.add(documento)
    try:
        db.commit()
    except IntegrityError as exc:
        # Carrera entre dos subidas del mismo archivo: el indice unico de
        # sha256 decide y la segunda peticion recibe el mismo 409.
        db.rollback()
        raise ConflictError(
            "Ese documento ya esta cargado en la base de conocimientos.",
            "document_already_indexed",
        ) from exc
    db.refresh(documento)
    document_id = documento.id

    logger.info(
        "Indexando documento %s: %s (%s fragmentos, %s caracteres)",
        document_id,
        titulo,
        len(fragmentos),
        extraido.char_count,
    )

    try:
        vectores = _prepare_vectors(fragmentos, embed_fn)
        insert_chunks(db, documento, fragmentos, vectores)
        documento.chunk_count = len(fragmentos)
        documento.status = "indexed"
        db.commit()
        db.refresh(documento)
    except Exception:
        db.rollback()
        logger.exception("Fallo la indexacion del documento %s", document_id)
        fallido = db.get(Document, document_id)
        if fallido is not None:
            fallido.status = "failed"
            fallido.chunk_count = 0
            db.commit()
        raise

    logger.info("Documento %s indexado con %s fragmentos", document_id, documento.chunk_count)
    return documento, documento.chunk_count
