"""Hash y verificacion de contrasenas con bcrypt.

Las contrasenas nunca se guardan en texto plano: se almacenan como hash bcrypt
con sal aleatoria. `passlib` aporta la interfaz; `bcrypt` hace el trabajo real.
"""
from __future__ import annotations

from passlib.context import CryptContext

# `bcrypt` con rounds por defecto de passlib (12). El contexto se crea una
# sola vez: construirlo en cada llamada es trabajo inutil.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Devuelve el hash bcrypt de una contrasena.

    Args:
        password: Contrasena en texto plano.

    Returns:
        Hash con el formato `$2b$12$...`, que incluye la sal aleatoria.
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Comprueba una contrasena contra su hash.

    Devuelve `False` en lugar de propagar la excepcion: un hash corrupto en
    la base de datos no debe tumbar el endpoint de inicio de sesion.
    """
    try:
        return pwd_context.verify(plain_password, password_hash)
    except Exception:
        return False
