"""Router raiz de la API.

Agrupa los modulos de rutas bajo el prefijo `/api`. Cada router de dominio
se registra aqui, de modo que anadir un modulo nuevo es una sola linea.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import agent_preview, auth, conversations, destinations, documents, health

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["salud"])
api_router.include_router(auth.router, prefix="/auth", tags=["autenticacion"])
api_router.include_router(
    conversations.router,
    prefix="/conversations",
    tags=["conversaciones"],
)
api_router.include_router(
    destinations.router,
    prefix="/destinations",
    tags=["destinos"],
)
api_router.include_router(
    documents.router,
    prefix="/documents",
    tags=["documentos"],
)

# Vista previa del agente (solo desarrollo, desactivada por defecto).
api_router.include_router(
    agent_preview.router,
    prefix="/agent-preview",
    tags=["agente"],
)
