"""Dependencias de autenticacion para FastAPI.

`get_current_user` resuelve el token de la cabecera `Authorization` y devuelve
el usuario. Todos los endpoints privados dependen de ella.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.tokens import decode_access_token
from app.core.exceptions import AuthenticationError
from app.database.session import get_db
from app.models.user import User

# `auto_error=False` para poder devolver un error propio (JSON con codigo)
# en lugar del 403 generico de FastAPI.
bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> User:
    """Devuelve el usuario autenticado a partir del token Bearer.

    Lanza `AuthenticationError` (401) si falta la cabecera, si el token es
    invalido o si el usuario ya no existe o esta desactivado.
    """
    if credentials is None or not credentials.credentials:
        raise AuthenticationError(
            "Falta la cabecera Authorization con el token de acceso.",
            "missing_credentials",
        )

    if credentials.scheme.lower() != "bearer":
        raise AuthenticationError(
            "El esquema de autorizacion debe ser 'Bearer'.", "invalid_scheme"
        )

    user_id = decode_access_token(credentials.credentials)

    user = db.get(User, user_id)
    if user is None:
        raise AuthenticationError(
            "El usuario de este token ya no existe.", "user_not_found"
        )

    if not user.is_active:
        raise AuthenticationError(
            "Esta cuenta esta desactivada.", "user_inactive"
        )

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
