"""Endpoints de conversaciones.

Todos exigen un usuario autenticado y devuelven **solo** los recursos de ese
usuario. `conversation_service` aplica el filtro por `user_id` en cada
operacion, de modo que un identificador adivinado no abre nada.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Response, status

from app.agents.context import DestinationContext
from app.agents.tourist_agent import run_agent
from app.auth.dependencies import CurrentUser, DbSession
from app.core.logging import get_logger
from app.memory.checkpointer import checkpointer_session, delete_thread
from app.schemas.conversation import (
    ChatResponse,
    ConversationDetail,
    ConversationRead,
    CreateConversationRequest,
    MessageRead,
    RenameConversationRequest,
    SendMessageRequest,
)
from app.services import conversation_service

logger = get_logger(__name__)

router = APIRouter()


@router.get("", response_model=list[ConversationRead])
def list_conversations(current_user: CurrentUser, db: DbSession) -> list[ConversationRead]:
    """Lista las conversaciones del usuario autenticado."""
    conversaciones = conversation_service.list_conversations(db, current_user.id)
    return [ConversationRead.model_validate(c) for c in conversaciones]


@router.post("", response_model=ConversationRead, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: CreateConversationRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> ConversationRead:
    """Crea una conversacion con su contexto geografico."""
    conversacion = conversation_service.create_conversation(db, current_user.id, payload)
    logger.info(
        "Conversacion creada: %s (thread %s)", conversacion.id, conversacion.thread_id
    )
    return ConversationRead.model_validate(conversacion)


@router.get("/{conversation_id}", response_model=ConversationDetail)
def read_conversation(
    conversation_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> ConversationDetail:
    """Devuelve una conversacion con su historial completo."""
    conversacion = conversation_service.get_conversation(db, conversation_id, current_user.id)
    mensajes = conversation_service.list_messages(db, conversation_id, current_user.id)

    conversacion.message_count = len(mensajes)  # type: ignore[attr-defined]
    return ConversationDetail(
        conversation=ConversationRead.model_validate(conversacion),
        messages=[MessageRead.model_validate(m) for m in mensajes],
    )


@router.patch("/{conversation_id}", response_model=ConversationRead)
def rename_conversation(
    conversation_id: uuid.UUID,
    payload: RenameConversationRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> ConversationRead:
    """Renombra una conversacion del usuario."""
    conversacion = conversation_service.rename_conversation(
        db, conversation_id, current_user.id, payload.title
    )
    return ConversationRead.model_validate(conversacion)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> Response:
    """Borra una conversacion del usuario y todos sus mensajes."""
    conversacion = conversation_service.get_conversation(
        db, conversation_id, current_user.id
    )
    delete_thread(str(conversacion.thread_id))
    conversation_service.delete_conversation(db, conversation_id, current_user.id)
    logger.info("Conversacion borrada: %s", conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{conversation_id}/messages", response_model=ChatResponse)
def send_message(
    conversation_id: uuid.UUID,
    payload: SendMessageRequest,
    current_user: CurrentUser,
    db: DbSession,
) -> ChatResponse:
    """Envia un mensaje al agente dentro de una conversacion persistente.

    El historial visible se guarda en la tabla `messages`; la memoria de
    trabajo del agente vive en el checkpoint de LangGraph, ligado al
    `thread_id` de la conversacion. Ambos sobreviven a un reinicio.
    """
    conversacion = conversation_service.get_conversation(
        db, conversation_id, current_user.id
    )

    mensaje_usuario = conversation_service.add_message(
        db,
        conversation_id,
        current_user.id,
        role="user",
        content=payload.content.strip(),
    )

    destino = DestinationContext(
        country_code=conversacion.country_code,
        country=conversacion.country,
        region=conversacion.region,
        city=conversacion.city,
    )

    logger.info(
        "Chat: conversacion=%s thread=%s destino=%s",
        conversacion.id,
        conversacion.thread_id,
        destino.location_label,
    )

    with checkpointer_session() as saver:
        resultado = run_agent(
            message=payload.content.strip(),
            destination=destino,
            thread_id=str(conversacion.thread_id),
            checkpointer=saver,
        )

    fuentes = resultado.to_sources()
    rastro = {
        "tool_calls": [llamada.to_dict() for llamada in resultado.tool_calls],
        "scope": resultado.scope,
        "scope_label": resultado.scope_label,
    }

    mensaje_agente = conversation_service.add_message(
        db,
        conversation_id,
        current_user.id,
        role="assistant",
        content=resultado.content,
        sources=fuentes,
        tool_trace=rastro,
    )

    # La primera pregunta da titulo a la conversacion; el usuario puede
    # renombrarla despues con PATCH.
    if conversacion.title in {"Nueva conversacion", "Nueva conversación"}:
        titulo = payload.content.strip().replace("\n", " ")[:60]
        conversacion.title = titulo + ("..." if len(payload.content.strip()) > 60 else "")
        db.commit()

    return ChatResponse(
        user_message=MessageRead.model_validate(mensaje_usuario),
        message=MessageRead.model_validate(mensaje_agente),
        sources=fuentes,
        tool_calls=rastro["tool_calls"],
        scope=resultado.scope,
        scope_label=resultado.scope_label,
        thread_id=conversacion.thread_id,
    )


@router.get("/{conversation_id}/messages", response_model=list[MessageRead])
def list_messages(
    conversation_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> list[MessageRead]:
    """Devuelve el historial de mensajes de una conversacion."""
    mensajes = conversation_service.list_messages(db, conversation_id, current_user.id)
    return [MessageRead.model_validate(m) for m in mensajes]
