"""Registro de herramientas del agente turistico.

Centraliza la lista de herramientas que recibe el agente. Anadir una
herramienta nueva es una linea aqui, y el agente la usa automaticamente
cuando su descripcion indica que es pertinente.
"""
from __future__ import annotations

from langchain_core.tools import BaseTool

from app.core.logging import get_logger
from app.tools.documents import buscar_documentos
from app.tools.weather import consultar_clima

logger = get_logger(__name__)

# Herramientas disponibles. La FASE 7 anadira los puntos de interes y el
# geocodificador de Nominatim.
_ALL_TOOLS: list[BaseTool] = [
    buscar_documentos,
    consultar_clima,
]


def get_tools() -> list[BaseTool]:
    """Devuelve la lista de herramientas disponibles para el agente."""
    logger.debug("Herramientas registradas: %s", [t.name for t in _ALL_TOOLS])
    return list(_ALL_TOOLS)


def get_tool_names() -> list[str]:
    """Nombres de las herramientas registradas (para diagnostico)."""
    return [t.name for t in _ALL_TOOLS]
