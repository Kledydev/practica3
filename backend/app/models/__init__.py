"""Modelos ORM de la aplicacion.

Se importan todos aqui para que `Base.metadata.create_all()` los conozca y
`app.database.init_db` pueda crear las tablas.
"""
from __future__ import annotations

from app.models.conversation import Conversation
from app.models.destination import Destination
from app.models.document import Document
from app.models.message import Message
from app.models.tourism_chunk import TourismChunk
from app.models.user import User

__all__ = [
    "User",
    "Conversation",
    "Message",
    "Destination",
    "Document",
    "TourismChunk",
]
