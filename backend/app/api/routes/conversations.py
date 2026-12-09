"""Endpoints de conversaciones.

Todos exigen un usuario autenticado y devuelven **solo** los recursos de ese
usuario. `conversation_service` aplica el filtro por `user_id` en cada
operacion, de modo que un identificador adivinado no abre nada.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Response, status

from app.auth.dependencies import CurrentUser, DbSession
from app.core.logging import get_logger
from app.schemas.conversation import (
    ConversationDetail,
    ConversationRead,
    CreateConversationRequest,
    MessageRead,
    RenameConversationRequest,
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
    conversation_service.delete_conversation(db, conversation_id, current_user.id)
    logger.info("Conversacion borrada: %s", conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{conversation_id}/messages", response_model=list[MessageRead])
def list_messages(
    conversation_id: uuid.UUID,
    current_user: CurrentUser,
    db: DbSession,
) -> list[MessageRead]:
    """Devuelve el historial de mensajes de una conversacion."""
    mensajes = conversation_service.list_messages(db, conversation_id, current_user.id)
    return [MessageRead.model_validate(m) for m in mensajes]
