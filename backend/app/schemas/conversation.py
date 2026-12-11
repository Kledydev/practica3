"""Esquemas Pydantic de conversaciones y mensajes."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DestinationPayload(BaseModel):
    """Contexto geografico de una conversacion."""

    country_code: str | None = Field(default=None, max_length=2)
    country: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=160)
    city: str | None = Field(default=None, max_length=160)


class CreateConversationRequest(BaseModel):
    """Datos para crear una conversacion."""

    title: str | None = Field(default=None, max_length=200)
    country_code: str | None = Field(default=None, max_length=2)
    country: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=160)
    city: str | None = Field(default=None, max_length=160)


class RenameConversationRequest(BaseModel):
    """Datos para renombrar una conversacion."""

    title: str = Field(..., min_length=1, max_length=200)

    @classmethod
    def strip(cls, valor: str) -> str:
        return valor.strip()


class ConversationRead(BaseModel):
    """Conversacion tal y como la ve el frontend."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    thread_id: uuid.UUID
    title: str
    country_code: str | None
    country: str | None
    region: str | None
    city: str | None
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None
    message_count: int = 0


class MessageRead(BaseModel):
    """Mensaje de una conversacion."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    sources: list[dict[str, Any]]
    tool_trace: dict[str, Any] | None
    created_at: datetime


class ConversationDetail(BaseModel):
    """Conversacion con su historial completo."""

    conversation: ConversationRead
    messages: list[MessageRead]


class SendMessageRequest(BaseModel):
    """Mensaje del usuario dentro de una conversacion."""

    content: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    """Respuesta del agente a un mensaje del usuario."""

    user_message: MessageRead
    message: MessageRead
    sources: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]
    scope: str | None = None
    scope_label: str | None = None
    thread_id: uuid.UUID
