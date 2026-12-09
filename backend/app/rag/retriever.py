"""Recuperacion de documentos con alcance geografico progresivo.

El retriever intenta, en este orden y solo si hay datos para el nivel:

1. ciudad (pais + region + ciudad),
2. region (pais + region),
3. pais,
4. busqueda global.

Si un nivel no devuelve fragmentos por debajo del umbral de distancia, se
pasa al siguiente. La respuesta declara siempre el alcance usado, de modo
que el agente no presente informacion regional como si fuera de la ciudad.
"""
from __future__ import annotations

import uuid
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.agents.context import DestinationContext
from app.core.config import settings
from app.core.logging import get_logger
from app.rag.embeddings import embed_query
from app.rag.vectorstore import (
    ChunkMatch,
    chunk_to_source,
    count_chunks,
    search_chunks,
)

logger = get_logger(__name__)

ScopeLevel = Literal["city", "region", "country", "global", "none"]


@dataclass(frozen=True)
class RetrievalScope:
    """Nivel geografico en el que se encontro la informacion."""

    level: ScopeLevel
    label: str


@dataclass(frozen=True)
class RetrievalResult:
    """Resultado completo de una recuperacion."""

    query: str
    matches: list[ChunkMatch] = field(default_factory=list)
    scope: RetrievalScope = field(
        default_factory=lambda: RetrievalScope("none", "sin documentos")
    )
    destination_label: str = "sin destino"

    @property
    def has_results(self) -> bool:
        return bool(self.matches)

    @property
    def sources(self) -> list[dict[str, Any]]:
        """Fuentes de tipo `rag` listas para el frontend."""
        return [chunk_to_source(match) for match in self.matches]

    @property
    def scope_message(self) -> str:
        """Frase que el agente puede incluir para declarar el alcance."""
        if not self.has_results:
            return (
                "No hay documentos relevantes cargados para "
                f"{self.destination_label}. No inventes datos: indica al usuario "
                "que esa informacion no esta en la base de conocimientos."
            )
        return (
            "La informacion recuperada corresponde al alcance "
            f"{self.scope.label}. Si es mas general que el destino consultado, "
            "indicalo al usuario."
        )


@dataclass(frozen=True)
class _ScopeFilter:
    level: ScopeLevel
    label: str
    filters: dict[str, str]


# Ultimo resultado de recuperacion. LangGraph ejecuta las herramientas en el
# mismo contexto sincrono que `run_agent`, asi que este ContextVar permite
# adjuntar las fuentes RAG reales al resultado sin que el agente tenga que
# serializarlas en su respuesta.
_LAST_RETRIEVAL: ContextVar[RetrievalResult | None] = ContextVar(
    "last_retrieval", default=None
)


def set_last_retrieval(result: RetrievalResult) -> None:
    _LAST_RETRIEVAL.set(result)


def get_last_retrieval() -> RetrievalResult | None:
    return _LAST_RETRIEVAL.get()


def clear_last_retrieval() -> None:
    _LAST_RETRIEVAL.set(None)


def _clean(value: str | None) -> str | None:
    """Normaliza un valor de filtro; devuelve None si queda vacio."""
    if value is None:
        return None
    limpio = value.strip()
    return limpio or None


def _location_label(*partes: str | None) -> str:
    return ", ".join(parte for parte in partes if parte) or "sin ubicacion"


def build_scopes(destination: DestinationContext | None) -> list[_ScopeFilter]:
    """Construye los intentos de recuperacion, del mas especifico al global."""
    scopes: list[_ScopeFilter] = []
    vistos: set[tuple[tuple[str, str], ...]] = set()

    def agregar(level: ScopeLevel, label: str, **filtros: str | None) -> None:
        limpios = {
            clave: valor
            for clave, valor in ((k, _clean(v)) for k, v in filtros.items())
            if valor is not None
        }
        if not limpios:
            return
        clave = tuple(sorted(limpios.items()))
        if clave in vistos:
            return
        vistos.add(clave)
        scopes.append(_ScopeFilter(level=level, label=label, filters=limpios))

    if destination is not None:
        codigo = destination.country_code
        pais = destination.country
        region = destination.region
        ciudad = destination.city

        if ciudad:
            agregar(
                "city",
                f"ciudad: {_location_label(ciudad, region, pais)}",
                country_code=codigo,
                country=pais,
                region=region,
                city=ciudad,
            )
        if region:
            agregar(
                "region",
                f"region: {_location_label(region, pais)}",
                country_code=codigo,
                country=pais,
                region=region,
            )
        if pais or codigo:
            agregar(
                "country",
                f"pais: {pais or codigo}",
                country_code=codigo,
                country=pais,
            )

    # Ultimo recurso: busqueda global. El umbral de distancia evita devolver
    # documentos de un pais sin relacion solo por rellenar el top-k.
    scopes.append(
        _ScopeFilter(level="global", label="global (toda la base)", filters={})
    )
    return scopes


def retrieve_documents(
    query: str,
    destination: DestinationContext | None = None,
    *,
    db: Session | None = None,
    top_k: int | None = None,
    max_distance: float | None = None,
    embed_fn: Callable[[str], list[float]] | None = None,
) -> RetrievalResult:
    """Recupera los fragmentos mas relevantes para una consulta.

    `db` se inyecta en pruebas y scripts; si no se pasa, se abre una sesion
    propia. `embed_fn` permite probar la recuperacion sin llamar a Gemini.
    """
    if db is None:
        from app.database.session import SessionLocal

        with SessionLocal() as sesion:
            return retrieve_documents(
                query,
                destination,
                db=sesion,
                top_k=top_k,
                max_distance=max_distance,
                embed_fn=embed_fn,
            )

    consulta = (query or "").strip()
    destino_etiqueta = (
        destination.location_label
        if destination is not None and not destination.is_empty
        else "sin destino"
    )

    vacio = RetrievalResult(
        query=consulta,
        matches=[],
        scope=RetrievalScope("none", "sin documentos"),
        destination_label=destino_etiqueta,
    )

    if not consulta:
        set_last_retrieval(vacio)
        return vacio

    if count_chunks(db) == 0:
        set_last_retrieval(vacio)
        return vacio

    vector = (embed_fn or embed_query)(consulta)
    limite = settings.rag_max_distance if max_distance is None else max_distance
    cantidad = max(1, top_k or settings.rag_top_k)

    for scope in build_scopes(destination):
        matches = search_chunks(
            db,
            vector,
            top_k=cantidad,
            max_distance=limite,
            **scope.filters,
        )
        if matches:
            resultado = RetrievalResult(
                query=consulta,
                matches=matches,
                scope=RetrievalScope(scope.level, scope.label),
                destination_label=destino_etiqueta,
            )
            logger.info(
                "RAG: %s fragmento(s) en alcance %s para %r",
                len(matches),
                scope.level,
                consulta[:60],
            )
            set_last_retrieval(resultado)
            return resultado

    logger.info("RAG: sin resultados para %r (destino %s)", consulta[:60], destino_etiqueta)
    set_last_retrieval(vacio)
    return vacio


def list_scopes(destination: DestinationContext | None = None) -> list[dict[str, Any]]:
    """Describe los intentos de recuperacion (util para diagnostico)."""
    return [
        {"level": scope.level, "label": scope.label, "filters": scope.filters}
        for scope in build_scopes(destination)
    ]


def document_ids(result: RetrievalResult) -> list[uuid.UUID]:
    """Ids de documento devueltos por una recuperacion, sin duplicados."""
    vistos: dict[uuid.UUID, None] = {}
    for match in result.matches:
        vistos[match.chunk.document_id] = None
    return list(vistos)
