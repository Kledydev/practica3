"""Servicio de conversaciones.

**Regla de aislamiento:** toda consulta filtra por `user_id`. Un usuario
nunca ve, lee, renombra ni borra conversaciones de otro, aunque adivine el
identificador. Cuando el recurso no existe **o no es del usuario**, se
devuelve el mismo error (404): no se confirma que el recurso exista.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.conversation import Conversation
from app.models.message import Message
from app.schemas.conversation import CreateConversationRequest


def list_conversations(db: Session, user_id: uuid.UUID) -> list[Conversation]:
    """Devuelve las conversaciones del usuario, de la mas reciente a la mas antigua.

    El recuento de mensajes se incluye para que la barra lateral no necesite
    una consulta extra por conversacion.
    """
    conteo = (
        select(func.count(Message.id))
        .where(Message.conversation_id == Conversation.id)
        .correlate(Conversation)
        .scalar_subquery()
    )

    statement = (
        select(Conversation, conteo.label("message_count"))
        .where(Conversation.user_id == user_id)
        .order_by(
            func.coalesce(Conversation.last_message_at, Conversation.created_at).desc()
        )
    )
    filas = db.execute(statement).all()

    resultado: list[Conversation] = []
    for conversacion, total in filas:
        conversacion.message_count = total  # type: ignore[attr-defined]
        resultado.append(conversacion)
    return resultado


def get_conversation(
    db: Session, conversation_id: uuid.UUID, user_id: uuid.UUID
) -> Conversation:
    """Devuelve una conversacion del usuario.

    Lanza `NotFoundError` si no existe o si pertenece a otro usuario. El
    mismo error para ambos casos evita confirmar la existencia de recursos
    ajenos.
    """
    conversacion = db.get(Conversation, conversation_id)
    if conversacion is None or conversacion.user_id != user_id:
        raise NotFoundError("La conversacion no existe.", "conversation_not_found")
    return conversacion


def create_conversation(
    db: Session, user_id: uuid.UUID, payload: CreateConversationRequest
) -> Conversation:
    """Crea una conversacion con su `thread_id` unico.

    El `thread_id` es la clave de hilo de LangGraph: ahi se guardara la
    memoria del agente. Es un UUID distinto del `id` de la conversacion para
    que los identificadores internos del agente no se expongan.
    """
    titulo = (payload.title or "").strip() or "Nueva conversacion"

    conversacion = Conversation(
        user_id=user_id,
        thread_id=uuid.uuid4(),
        title=titulo,
        country_code=payload.country_code,
        country=payload.country,
        region=payload.region,
        city=payload.city,
    )
    db.add(conversacion)
    db.commit()
    db.refresh(conversacion)
    return conversacion


def rename_conversation(
    db: Session,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    title: str,
) -> Conversation:
    """Renombra una conversacion del usuario."""
    conversacion = get_conversation(db, conversation_id, user_id)
    conversacion.title = title.strip() or conversacion.title
    db.commit()
    db.refresh(conversacion)
    return conversacion


def delete_conversation(
    db: Session, conversation_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    """Borra una conversacion del usuario y todos sus mensajes."""
    conversacion = get_conversation(db, conversation_id, user_id)
    db.delete(conversacion)
    db.commit()


def list_messages(
    db: Session, conversation_id: uuid.UUID, user_id: uuid.UUID
) -> list[Message]:
    """Devuelve el historial de una conversacion del usuario."""
    get_conversation(db, conversation_id, user_id)

    statement = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.seq, Message.created_at)
    )
    return list(db.execute(statement).scalars().all())


def next_message_seq(db: Session, conversation_id: uuid.UUID) -> int:
    """Numero de secuencia del siguiente mensaje de una conversacion."""
    statement = select(func.max(Message.seq)).where(Message.conversation_id == conversation_id)
    maximo = db.execute(statement).scalar()
    return (maximo or 0) + 1


def add_message(
    db: Session,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    role: str,
    content: str,
    sources: list[dict] | None = None,
    tool_trace: dict | None = None,
) -> Message:
    """Guarda un mensaje en el historial y actualiza la conversacion."""
    mensaje = Message(
        conversation_id=conversation_id,
        user_id=user_id,
        role=role,
        content=content,
        sources=sources or [],
        tool_trace=tool_trace,
        seq=next_message_seq(db, conversation_id),
    )
    db.add(mensaje)

    conversacion = db.get(Conversation, conversation_id)
    if conversacion is not None:
        conversacion.last_message_at = datetime.now(timezone.utc)
        conversacion.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(mensaje)
    return mensaje
