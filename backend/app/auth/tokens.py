"""Emision y validacion de los tokens JWT.

El token lleva el identificador del usuario (`sub`) y su expiracion. Se firma
con `SECRET_KEY`, que vive en las variables de entorno y nunca en el codigo.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt

from app.core.config import settings
from app.core.exceptions import AuthenticationError

ALGORITHM = "HS256"


def create_access_token(
    user_id: uuid.UUID | str,
    expires_minutes: int | None = None,
) -> str:
    """Crea un token de acceso firmado para un usuario.

    Args:
        user_id: Identificador del usuario, que queda en el claim `sub`.
        expires_minutes: Minutos de validez; por defecto el valor configurado.

    Returns:
        Token JWT en formato compacto.
    """
    minutos = expires_minutes if expires_minutes is not None else settings.access_token_expire_minutes
    ahora = datetime.now(timezone.utc)
    expiracion = ahora + timedelta(minutes=minutos)

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iat": int(ahora.timestamp()),
        "exp": int(expiracion.timestamp()),
        "type": "access",
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> uuid.UUID:
    """Decodifica un token y devuelve el identificador del usuario.

    Lanza `AuthenticationError` si el token es invalido, esta manipulado o ha
    expirado. Los tres casos se reportan igual para no filtrar informacion
    sobre por que fallo.
    """
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise AuthenticationError(
            "Token invalido o expirado. Vuelve a iniciar sesion.", "invalid_token"
        ) from exc

    subject = payload.get("sub")
    if not subject:
        raise AuthenticationError(
            "El token no identifica a ningun usuario.", "invalid_token"
        )

    try:
        return uuid.UUID(str(subject))
    except ValueError as exc:
        raise AuthenticationError(
            "El token contiene un identificador de usuario invalido.", "invalid_token"
        ) from exc


def token_expiration_seconds() -> int:
    """Segundos de validez de un token recien creado."""
    return settings.access_token_expire_minutes * 60
