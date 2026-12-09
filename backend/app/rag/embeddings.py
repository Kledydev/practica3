"""Generacion de embeddings con validacion de dimensionalidad.

`gemini-embedding-2` a 768 dimensiones devuelve vectores ya normalizados
(norma 1.0), comprobado con la clave real del proyecto. Aun asi se normaliza
por si se cambia a Ollama o a otro modelo, para que la distancia coseno sea
consistente.
"""
from __future__ import annotations

import math
from functools import lru_cache

from app.agents.models import get_embeddings
from app.core.config import settings
from app.core.exceptions import ModelError
from app.core.logging import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def _embedding_model():
    """Instancia unica del modelo de embeddings (evita reautenticar)."""
    return get_embeddings()


def normalize_vector(vector: list[float]) -> list[float]:
    """Devuelve el vector con norma 1 (o el original si es nulo)."""
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0 or math.isclose(norm, 1.0, rel_tol=1e-6):
        return list(vector)
    return [value / norm for value in vector]


def _validate_dimensions(vectors: list[list[float]], expected: int) -> None:
    for posicion, vector in enumerate(vectors):
        if len(vector) != expected:
            raise ModelError(
                "El modelo de embeddings devolvio un vector de "
                f"{len(vector)} dimensiones; se esperaban {expected}.",
                "embedding_dimension_mismatch",
            )
        if not any(vector):
            raise ModelError(
                f"El embedding {posicion} esta vacio.", "empty_embedding"
            )


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Genera embeddings para varios fragmentos, en lotes."""
    if not texts:
        return []

    esperadas = settings.embedding_dimensions
    tamano_lote = max(1, settings.rag_embed_batch_size)
    vectors: list[list[float]] = []

    try:
        modelo = _embedding_model()
        for inicio in range(0, len(texts), tamano_lote):
            lote = texts[inicio : inicio + tamano_lote]
            vectors.extend(modelo.embed_documents(lote))
            logger.debug(
                "Embeddings generados: %s/%s", len(vectors), len(texts)
            )
    except ModelError:
        raise
    except Exception as exc:
        logger.error("Fallo la generacion de embeddings: %s: %s", type(exc).__name__, exc)
        raise ModelError(
            "No se pudieron generar los embeddings del documento: "
            f"{type(exc).__name__}.",
            "embedding_failed",
        ) from exc

    if len(vectors) != len(texts):
        raise ModelError(
            "El modelo de embeddings devolvio menos vectores que fragmentos.",
            "embedding_count_mismatch",
        )

    _validate_dimensions(vectors, esperadas)
    return [normalize_vector(vector) for vector in vectors]


def embed_query(text: str) -> list[float]:
    """Genera el embedding de una consulta de busqueda."""
    limpio = text.strip()
    if not limpio:
        raise ValueError("La consulta de busqueda no puede estar vacia.")

    esperadas = settings.embedding_dimensions
    try:
        vector = _embedding_model().embed_query(limpio)
    except ModelError:
        raise
    except Exception as exc:
        logger.error("Fallo el embedding de la consulta: %s: %s", type(exc).__name__, exc)
        raise ModelError(
            "No se pudo generar el embedding de la consulta: "
            f"{type(exc).__name__}.",
            "embedding_failed",
        ) from exc

    _validate_dimensions([vector], esperadas)
    return normalize_vector(vector)
