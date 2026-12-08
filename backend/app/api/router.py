"""Router raiz de la API.

Agrupa los modulos de rutas bajo el prefijo `/api`. Cada router de dominio
se registra aqui, de modo que anadir un modulo nuevo es una sola linea.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import agent_preview, health

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["salud"])

# Vista previa del agente (solo desarrollo, desactivada por defecto).
api_router.include_router(
    agent_preview.router,
    prefix="/agent-preview",
    tags=["agente"],
)
