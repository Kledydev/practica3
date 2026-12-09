"""Endpoints de autenticacion.

- `POST /api/auth/register` — registra un usuario y devuelve su token.
- `POST /api/auth/login` — inicia sesion.
- `POST /api/auth/logout` — cierra sesion.
- `GET  /api/auth/me` — perfil del usuario autenticado.

El cierre de sesion es del lado del cliente (el navegador borra el token): el
JWT es stateless y no hay lista de revocacion. El endpoint existe para que el
frontend tenga un contrato claro y para poder anadir invalidacion de tokens
mas adelante sin cambiar la interfaz.
"""
from __future__ import annotations

from fastapi import APIRouter, status

from app.auth.dependencies import CurrentUser, DbSession
from app.auth.tokens import create_access_token, token_expiration_seconds
from app.core.logging import get_logger
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    UserRead,
)
from app.services.user_service import authenticate_user, register_user

logger = get_logger(__name__)

router = APIRouter()


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> AuthResponse:
    """Registra un usuario nuevo y devuelve su token de acceso."""
    usuario = register_user(db, payload)
    token = create_access_token(usuario.id)
    logger.info("Usuario registrado: %s", usuario.username)

    return AuthResponse(
        user=UserRead.model_validate(usuario),
        access_token=token,
        expires_in=token_expiration_seconds(),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: DbSession) -> AuthResponse:
    """Inicia sesion y devuelve el token de acceso."""
    usuario = authenticate_user(db, payload.email, payload.password)
    token = create_access_token(usuario.id)
    logger.info("Inicio de sesion: %s", usuario.username)

    return AuthResponse(
        user=UserRead.model_validate(usuario),
        access_token=token,
        expires_in=token_expiration_seconds(),
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(current_user: CurrentUser) -> LogoutResponse:
    """Cierra la sesion del usuario autenticado."""
    logger.info("Cierre de sesion: %s", current_user.username)
    return LogoutResponse(ok=True, detail="Sesion cerrada correctamente.")


@router.get("/me", response_model=UserRead)
def read_profile(current_user: CurrentUser) -> UserRead:
    """Devuelve el perfil del usuario autenticado."""
    return UserRead.model_validate(current_user)
