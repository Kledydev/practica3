"""Fragmentacion del texto con `RecursiveCharacterTextSplitter`.

Los valores por defecto (1.000 caracteres, 200 de solapamiento) estan
justificados en `docs/01-arquitectura.md`: caben en el limite de tokens de
`gemini-embedding-2` y respetan los limites naturales del documento.
"""
from __future__ import annotations

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings

# Orden de separadores: primero parrafos, luego lineas, luego frases. El
# splitter recursivo baja al siguiente separador solo si el fragmento sigue
# siendo demasiado grande.
SEPARATORS = ["\n\n", "\n", ". ", "; ", ", ", " ", ""]


def split_text(
    text: str,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[str]:
    """Parte el texto en fragmentos limpios y no vacios."""
    if not text or not text.strip():
        return []

    size = chunk_size or settings.rag_chunk_size
    overlap = settings.rag_chunk_overlap if chunk_overlap is None else chunk_overlap

    if size <= 0:
        raise ValueError("El tamano del fragmento debe ser mayor que cero.")
    if overlap < 0:
        raise ValueError("El solapamiento no puede ser negativo.")
    if overlap >= size:
        raise ValueError("El solapamiento debe ser menor que el tamano del fragmento.")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=SEPARATORS,
        keep_separator=True,
        strip_whitespace=True,
    )
    return [fragmento.strip() for fragmento in splitter.split_text(text) if fragmento.strip()]
