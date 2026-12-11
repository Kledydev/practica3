"""Servicio de usuarios: registro, autenticacion y perfil.

Toda la logica de negocio vive aqui; los routers solo validan y serializan.
"""
from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth.password import hash_password, verify_password
from app.core.exceptions import AuthenticationError, ConflictError, ValidationError
from app.models.user import User
from app.schemas.auth import RegisterRequest


def get_user_by_email(db: Session, email: str) -> User | None:
    """Busca un usuario por correo (normalizado a minusculas)."""
    statement = select(User).where(User.email == email.strip().lower())
    return db.execute(statement).scalar_one_or_none()


def get_user_by_username(db: Session, username: str) -> User | None:
    """Busca un usuario por nombre de usuario."""
    statement = select(User).where(User.username == username.strip())
    return db.execute(statement).scalar_one_or_none()


def get_user_by_id(db: Session, user_id: object) -> User | None:
    """Busca un usuario por identificador."""
    return db.get(User, user_id)


def email_or_username_taken(db: Session, email: str, username: str) -> bool:
    """Comprueba si el correo o el nombre de usuario ya estan en uso."""
    statement = select(User).where(
        or_(User.email == email.strip().lower(), User.username == username.strip())
    )
    return db.execute(statement).scalar_one_or_none() is not None


def register_user(db: Session, payload: RegisterRequest) -> User:
    """Registra un usuario nuevo.

    Lanza `ConflictError` si el correo o el nombre de usuario ya existen.
    """
    if email_or_username_taken(db, payload.email, payload.username):
        raise ConflictError(
            "El correo electronico o el nombre de usuario ya estan registrados.",
            "user_exists",
        )

    usuario = User(
        email=payload.email.strip().lower(),
        username=payload.username.strip(),
        password_hash=hash_password(payload.password),
        full_name=(payload.full_name or "").strip() or None,
        is_active=True,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


def update_profile(db: Session, usuario: User, full_name: str | None) -> User:
    """Actualiza el nombre visible del usuario autenticado."""
    usuario.full_name = full_name
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


def change_password(
    db: Session, usuario: User, current_password: str, new_password: str
) -> User:
    """Cambia la contrasena tras verificar la actual.

    Se usa `ValidationError` (422) y no `AuthenticationError` (401) a
    proposito: un 401 haria que el cliente interpretase que la sesion caduco
    y cerrase la sesion del usuario.
    """
    if not verify_password(current_password, usuario.password_hash):
        raise ValidationError(
            "La contrasena actual no es correcta.", "invalid_current_password"
        )
    if verify_password(new_password, usuario.password_hash):
        raise ValidationError(
            "La nueva contrasena debe ser distinta de la actual.",
            "same_password",
        )

    usuario.password_hash = hash_password(new_password)
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Comprueba las credenciales y devuelve el usuario.

    Lanza `AuthenticationError` con un mensaje generico cuando falla: no se
    revela si el correo existe o no, para no permitir enumerar cuentas.
    """
    usuario = get_user_by_email(db, email)

    if usuario is None:
        # Se verifica igualmente contra un hash ficticio para que el tiempo
        # de respuesta no revele si el correo existe.
        verify_password(password, hash_password("dummy-password-for-timing"))
        raise AuthenticationError(
            "Correo electronico o contrasena incorrectos.", "invalid_credentials"
        )

    if not verify_password(password, usuario.password_hash):
        raise AuthenticationError(
            "Correo electronico o contrasena incorrectos.", "invalid_credentials"
        )

    if not usuario.is_active:
        raise AuthenticationError(
            "Esta cuenta esta desactivada.", "user_inactive"
        )

    return usuario
