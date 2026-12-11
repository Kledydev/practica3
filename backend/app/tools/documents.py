"""Herramienta RAG: busca en los documentos cargados por los usuarios.

El agente la usa antes de afirmar datos concretos del destino. La busqueda
se filtra por el contexto geografico activo (pais, region, ciudad) y cae
progresivamente a region, pais y global si no hay fragmentos para el nivel
mas especifico.
"""
from __future__ import annotations

import re
from typing import Any

from langchain_core.tools import tool

from app.agents.context import DestinationContext, get_active_destination
from app.core.exceptions import GlobeGuideError
from app.core.logging import get_logger
from app.database.session import SessionLocal
from app.rag.retriever import clear_last_retrieval, retrieve_documents

logger = get_logger(__name__)


def _format_results(result) -> str:
    """Convierte la recuperacion en texto legible para el modelo."""
    if not result.has_results:
        return (
            f"No hay documentos relevantes en la base de conocimientos para "
            f"'{result.query}' ({result.destination_label}).\n"
            f"{result.scope_message}\n"
            "Responde con lo que sepas como recomendacion general, sin "
            "presentarlo como dato verificado del destino."
        )

    lineas = [
        f"Documentos recuperados de la base de conocimientos "
        f"({len(result.matches)} fragmentos).",
        f"Alcance: {result.scope.label}.",
        "",
    ]

    for posicion, match in enumerate(result.matches, start=1):
        chunk = match.chunk
        ubicacion = ", ".join(
            parte for parte in (chunk.city, chunk.region, chunk.country) if parte
        ) or "sin ubicacion"
        lineas.extend(
            [
                f"--- Fragmento {posicion} ---",
                f"Documento: {chunk.doc_name} (id: {chunk.document_id})",
                f"Ubicacion: {ubicacion}",
                f"Categoria: {chunk.category} | Idioma: {chunk.language}",
                f"Similitud: {match.similarity:.2f}",
                "",
                chunk.content,
                "",
            ]
        )

    lineas.append(result.scope_message)
    lineas.append(
        "Cita el nombre del documento cuando uses un dato concreto de estos "
        "fragmentos. Si la informacion es de un alcance mas general que el "
        "destino consultado, dilo expresamente."
    )
    return "\n".join(lineas)


_DOC_HEADER = re.compile(
    r"^Documento:\s*(?P<title>.+?)\s*\(id:\s*(?P<id>[0-9a-fA-F-]{36})\)\s*$"
)

_SCOPE_LINE = re.compile(r"^Alcance:\s*(?P<label>.+?)\.\s*$", re.MULTILINE)


def parse_scope(output: str) -> tuple[str, str] | None:
    """Reconstruye el nivel y la etiqueta del alcance desde el texto.

    Igual que las fuentes, el alcance viaja en la respuesta de la herramienta
    para no depender de que el ContextVar sobreviva a LangGraph.
    """
    if "No hay documentos relevantes" in output:
        return ("none", "sin documentos")

    encontrado = _SCOPE_LINE.search(output)
    if not encontrado:
        return None

    label = encontrado.group("label").strip()
    if label.startswith("global"):
        level = "global"
    elif label.startswith("ciudad"):
        level = "city"
    elif label.startswith("region"):
        level = "region"
    elif label.startswith("pais"):
        level = "country"
    else:
        level = "none"
    return (level, label)


def parse_rag_sources(output: str) -> list[dict[str, Any]]:
    """Extrae las fuentes estructuradas del texto que devuelve la herramienta.

    LangGraph puede ejecutar las herramientas en un contexto distinto al de
    `run_agent`, asi que el ContextVar de recuperacion no siempre sobrevive.
    El texto de la herramienta incluye todos los metadatos necesarios para
    reconstruir las fuentes sin depender de ese detalle de implementacion.
    """
    bloques = re.split(r"^--- Fragmento \d+ ---\s*$", output, flags=re.MULTILINE)
    fuentes: list[dict[str, Any]] = []

    for bloque in bloques[1:]:
        lineas = bloque.strip("\n").splitlines()
        titulo = ""
        document_id = None
        ubicacion = "sin ubicacion"
        categoria = "general"
        idioma = "es"
        similitud: float | None = None
        contenido: list[str] = []
        leyendo_contenido = False

        for linea in lineas:
            if not leyendo_contenido:
                if not linea.strip():
                    if similitud is not None:
                        leyendo_contenido = True
                    continue
                encabezado = _DOC_HEADER.match(linea)
                if encabezado:
                    titulo = encabezado.group("title").strip()
                    document_id = encabezado.group("id")
                elif linea.startswith("Ubicacion:"):
                    ubicacion = linea.split(":", 1)[1].strip()
                elif linea.startswith("Categoria:"):
                    resto = linea.split(":", 1)[1]
                    partes = [parte.strip() for parte in resto.split("|", 1)]
                    categoria = partes[0] if partes else "general"
                    if len(partes) > 1 and ":" in partes[1]:
                        idioma = partes[1].split(":", 1)[1].strip()
                elif linea.startswith("Similitud:"):
                    try:
                        similitud = float(linea.split(":", 1)[1].strip())
                    except ValueError:
                        similitud = None
                continue

            if linea.startswith("La informacion recuperada corresponde al alcance"):
                break
            contenido.append(linea)

        if not titulo:
            continue

        fuentes.append(
            {
                "kind": "rag",
                "title": titulo,
                "document_id": document_id,
                "detail": "\n".join(contenido).strip()[:500],
                "url": None,
                "location": ubicacion,
                "category": categoria,
                "language": idioma,
                "similarity": similitud,
            }
        )

    return fuentes


@tool
def buscar_documentos(
    consulta: str,
    ciudad: str | None = None,
    region: str | None = None,
    pais: str | None = None,
    codigo_pais: str | None = None,
) -> str:
    """Busca informacion turistica en los documentos cargados en la base de conocimientos.

    Usala siempre que necesites datos concretos del destino: monumentos,
    museos, historia, gastronomia, playas, rutas, barrios, actividades o
    recomendaciones documentadas. La busqueda filtra por el destino activo y,
    si no hay documentos para la ciudad, amplia el alcance a la region, al
    pais o a toda la base; el resultado indica el alcance usado.

    Args:
        consulta: Pregunta o tema a buscar, por ejemplo
            "que platos tipicos probar en Portoviejo".
        ciudad: Ciudad del destino. Si se omite, se usa la ciudad activa.
        region: Region o provincia. Si se omite, se usa la region activa.
        pais: Nombre del pais. Si se omite, se usa el pais activo.
        codigo_pais: Codigo ISO de 2 letras (por ejemplo "EC").
    """
    activo = get_active_destination() or DestinationContext()
    destino = DestinationContext(
        country_code=codigo_pais or activo.country_code,
        country=pais or activo.country,
        region=region or activo.region,
        city=ciudad or activo.city,
    )

    try:
        with SessionLocal() as db:
            resultado = retrieve_documents(consulta, destino, db=db)
    except GlobeGuideError as exc:
        logger.warning("Fallo la busqueda documental: %s", exc.message)
        clear_last_retrieval()
        return (
            "No se pudo consultar la base de conocimientos en este momento "
            f"({exc.message}). Informa al usuario del problema y no inventes "
            "los datos que faltan."
        )
    except Exception as exc:  # pragma: no cover - defensa ante fallos inesperados
        logger.exception("Error inesperado en la busqueda documental: %s", exc)
        clear_last_retrieval()
        return (
            "No se pudo consultar la base de conocimientos por un error "
            "interno. No inventes los datos que faltan."
        )

    return _format_results(resultado)
