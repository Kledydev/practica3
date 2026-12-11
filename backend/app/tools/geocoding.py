"""Herramienta de geocodificacion para el agente.

Resuelve el nombre de un lugar a sus coordenadas y a su jerarquia
administrativa (pais, region). El agente la usa cuando el usuario pregunta
por un destino que no esta en el catalogo o cuando conviene desambiguar dos
ciudades con el mismo nombre.
"""
from __future__ import annotations

from langchain_core.tools import tool

from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.tools.geo import search_destinations

logger = get_logger(__name__)


@tool
def buscar_destino(consulta: str, codigo_pais: str | None = None) -> str:
    """Resuelve el nombre de un lugar y devuelve sus coordenadas y su region.

    Usala cuando necesites confirmar donde esta un lugar, desambiguar ciudades
    con el mismo nombre o comprobar que un destino existe antes de responder.
    Devuelve hasta cinco candidatos con pais, region, coordenadas y fuente.

    Args:
        consulta: Nombre del lugar, por ejemplo "Portoviejo" o
            "Museo de la Cultura, Quito".
        codigo_pais: Codigo ISO de 2 letras para acotar la busqueda
            (opcional, por ejemplo "EC").
    """
    try:
        lugares = search_destinations(consulta, codigo_pais, limit=5)
    except ExternalServiceError as exc:
        logger.warning("La herramienta de geocodificacion fallo: %s", exc.message)
        return (
            f"No se pudo geocodificar '{consulta}' en este momento "
            f"({exc.message}). No inventes coordenadas: informa al usuario de "
            "que la fuente externa no esta disponible."
        )

    if not lugares:
        return (
            f"No se encontro ningun lugar llamado '{consulta}'. No inventes "
            "coordenadas: pide al usuario que revise el nombre o indique el pais."
        )

    lineas = [f"Candidatos para '{consulta}':"]
    for indice, lugar in enumerate(lugares, start=1):
        lineas.append(
            f"{indice}. {lugar.describe()} ({lugar.country_code}) — "
            f"lat {lugar.latitude:.5f}, lon {lugar.longitude:.5f}"
        )

    fuentes = sorted({lugar.source for lugar in lugares})
    etiquetas = {
        "open-meteo": "Open-Meteo Geocoding",
        "nominatim": "OpenStreetMap Nominatim (ODbL)",
    }
    lineas.append(
        "\nFuente: "
        + ", ".join(etiquetas.get(fuente, fuente) for fuente in fuentes)
        + ". Usa estas coordenadas solo para orientarte; no las presentes como "
        "si fueran datos del documento."
    )
    return "\n".join(lineas)
