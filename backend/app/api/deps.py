"""Dependencias compartidas por los routers de la API."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database.session import get_db

__all__ = ["get_db", "get_pagination"]


def get_pagination(
    limit: int = 20,
    offset: int = 0,
) -> dict[str, int]:
    """Parametros de paginacion con limites seguros.

    Se expone como dependencia para que todos los listados usen el mismo
    criterio y no puedan pedir paginas gigantes.
    """
    limit = max(1, min(limit, 100))
    offset = max(0, offset)
    return {"limit": limit, "offset": offset}


def db_dependency() -> Iterator[Session]:
    """Alias explicito de `get_db` para usar en `Depends`."""
    yield from get_db()
