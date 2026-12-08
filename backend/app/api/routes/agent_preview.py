"""Vista previa del agente, sin persistencia.

Este endpoint existe para poder probar el agente durante el desarrollo.
**Esta desactivado por defecto**: se habilita con `ENABLE_AGENT_PREVIEW=true`
en el `.env`. Sin esa puerta, seria un endpoint publico que consume cuota
de la API de IA sin autenticacion, algo que solo debe existir mientras se
desarrolla.

El endpoint real de chat (`/api/conversations/{id}/messages`) llega en la
FASE 8, con autenticacion, memoria persistente y `thread_id`.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.agents.context import DestinationContext
from app.agents.tourist_agent import run_agent
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


class PreviewRequest(BaseModel):
    """Peticion de prueba del agente."""

    message: str = Field(..., min_length=1, max_length=2000)
    country_code: str | None = Field(default=None, max_length=2)
    country: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=160)
    city: str | None = Field(default=None, max_length=160)


class PreviewResponse(BaseModel):
    """Respuesta de la vista previa."""

    content: str
    tool_calls: list[dict[str, object]]
    sources: list[dict[str, object]]
    destination: str
    used_tools: bool


@router.post("", response_model=PreviewResponse)
async def preview_agent(payload: PreviewRequest) -> PreviewResponse:
    """Ejecuta una peticion contra el agente turistico.

    **Desactivado por defecto.** Devuelve 404 mientras
    `ENABLE_AGENT_PREVIEW` no este en `true`.
    """
    if not settings.enable_agent_preview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La vista previa del agente esta desactivada.",
        )

    destino = DestinationContext(
        country_code=payload.country_code,
        country=payload.country,
        region=payload.region,
        city=payload.city,
    )

    logger.info("Vista previa del agente: destino=%s", destino.location_label)
    resultado = run_agent(message=payload.message, destination=destino)

    return PreviewResponse(
        content=resultado.content,
        tool_calls=[t.to_dict() for t in resultado.tool_calls],
        sources=resultado.to_sources(),
        destination=destino.location_label,
        used_tools=resultado.used_tools,
    )
