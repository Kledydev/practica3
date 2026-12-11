"""Esquemas Pydantic de autenticacion (contrato HTTP)."""
from __future__ import annotations

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Reglas de contrasena. No se imponen con una libreria externa: son
# explicitas y ajustables.
PASSWORD_MIN_LENGTH = 8
USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{3,64}$")


class UserRead(BaseModel):
    """Datos publicos de un usuario. Nunca incluye el hash."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    username: str
    full_name: str | None
    is_active: bool
    created_at: datetime


class RegisterRequest(BaseModel):
    """Datos para registrar un usuario nuevo."""

    email: str = Field(..., max_length=255)
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=PASSWORD_MIN_LENGTH, max_length=128)
    full_name: str | None = Field(default=None, max_length=160)

    @field_validator("email")
    @classmethod
    def email_valido(cls, valor: str) -> str:
        """Normaliza y valida el correo."""
        normalizado = valor.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", normalizado):
            raise ValueError("El correo electronico no tiene un formato valido.")
        return normalizado

    @field_validator("username")
    @classmethod
    def username_valido(cls, valor: str) -> str:
        """Valida el nombre de usuario."""
        limpio = valor.strip()
        if not USERNAME_PATTERN.match(limpio):
            raise ValueError(
                "El nombre de usuario solo puede llevar letras, numeros, "
                "punto, guion y guion bajo (3 a 64 caracteres)."
            )
        return limpio

    @field_validator("password")
    @classmethod
    def password_valido(cls, valor: str) -> str:
        """Comprueba que la contrasena tenga una letra y un numero."""
        if not any(c.isalpha() for c in valor):
            raise ValueError("La contrasena debe incluir al menos una letra.")
        if not any(c.isdigit() for c in valor):
            raise ValueError("La contrasena debe incluir al menos un numero.")
        return valor


class LoginRequest(BaseModel):
    """Datos para iniciar sesion."""

    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def email_normalizado(cls, valor: str) -> str:
        return valor.strip().lower()


class AuthResponse(BaseModel):
    """Respuesta de registro o inicio de sesion."""

    user: UserRead
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class ProfileUpdateRequest(BaseModel):
    """Cambios permitidos en el perfil propio.

    El correo y el nombre de usuario son identificadores estables: no se
    editan desde la interfaz. Solo se actualiza el nombre visible.
    """

    full_name: str | None = Field(default=None, max_length=160)

    @field_validator("full_name")
    @classmethod
    def nombre_normalizado(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        # Se colapsan espacios y se guarda `None` si el campo queda vacio:
        # el frontend muestra entonces el nombre de usuario.
        limpio = " ".join(valor.split())
        return limpio or None


class PasswordChangeRequest(BaseModel):
    """Cambio de contrasena con verificacion de la actual."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=PASSWORD_MIN_LENGTH, max_length=128)

    @field_validator("new_password")
    @classmethod
    def nueva_contrasena_valida(cls, valor: str) -> str:
        if not any(c.isalpha() for c in valor):
            raise ValueError("La contrasena debe incluir al menos una letra.")
        if not any(c.isdigit() for c in valor):
            raise ValueError("La contrasena debe incluir al menos un numero.")
        return valor


class PasswordChangeResponse(BaseModel):
    """Confirmacion del cambio de contrasena."""

    ok: bool = True
    detail: str = "Contrasena actualizada correctamente."


class LogoutResponse(BaseModel):
    """Respuesta del cierre de sesion."""

    ok: bool = True
    detail: str = "Sesion cerrada correctamente."
