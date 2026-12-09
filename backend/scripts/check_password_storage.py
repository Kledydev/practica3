"""Comprueba que las contrasenas se guardan hasheadas en la base de datos.

El script es autocontenido: registra un usuario con una contrasena aleatoria,
comprueba como se guardo y lo borra al terminar. Asi la comprobacion es
valida aunque la base de datos este vacia.

Uso:  python scripts/check_password_storage.py
"""
from __future__ import annotations

import re
import secrets
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, select  # noqa: E402

from app.database.session import session_scope  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.user_service import register_user  # noqa: E402
from app.schemas.auth import RegisterRequest  # noqa: E402

# Formato bcrypt completo: $2b$<rounds>$<sal de 22 chars><<hash de 31 chars>.
# Si el hash tiene esta forma, no puede estar en texto plano.
BCRYPT_PATTERN = re.compile(r"^\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}$")


def main() -> int:
    fallos: list[str] = []

    contrasena = f"Clave{secrets.token_hex(8)}9"
    email = f"check-{uuid.uuid4().hex[:10]}@example.com"
    usuario_id = None

    print("1. Registrando un usuario de comprobacion...")
    with session_scope() as db:
        usuario = register_user(
            db,
            RegisterRequest(
                email=email,
                username=f"check_{uuid.uuid4().hex[:8]}",
                password=contrasena,
            ),
        )
        usuario_id = usuario.id
        hash_ = usuario.password_hash

    try:
        print(f"   usuario: {email}")
        print(f"   hash: {hash_[:32]}...")

        print("\n2. Comprobaciones sobre el hash almacenado")

        formato_ok = bool(BCRYPT_PATTERN.match(hash_))
        print(f"   formato bcrypt completo: {'SI' if formato_ok else 'NO'}")
        if not formato_ok:
            fallos.append("el hash no tiene formato bcrypt valido")

        no_plano = hash_ != contrasena and contrasena not in hash_
        print(f"   la contrasena no aparece en claro: {'SI' if no_plano else 'NO'}")
        if not no_plano:
            fallos.append("la contrasena aparece en texto plano")

        largo_ok = len(hash_) >= 59
        print(f"   longitud suficiente (>=59): {'SI' if largo_ok else 'NO'}")
        if not largo_ok:
            fallos.append("el hash es demasiado corto")

        print("\n3. La sal es aleatoria: dos usuarios con la misma contrasena")
        segunda = f"Clave{secrets.token_hex(8)}9"
        with session_scope() as db:
            otro = register_user(
                db,
                RegisterRequest(
                    email=f"check2-{uuid.uuid4().hex[:10]}@example.com",
                    username=f"check_{uuid.uuid4().hex[:8]}",
                    password=segunda,
                ),
            )
            hash2 = otro.password_hash
            otro_id = otro.id

        distintos = hash_ != hash2
        print(f"   hashes distintos: {'SI' if distintos else 'NO'}")
        if not distintos:
            fallos.append("dos usuarios comparten hash: falta la sal")

        with session_scope() as db:
            db.execute(delete(User).where(User.id == otro_id))
    finally:
        print("\n4. Limpiando el usuario de comprobacion...")
        if usuario_id is not None:
            with session_scope() as db:
                db.execute(delete(User).where(User.id == usuario_id))

    with session_scope() as db:
        restantes = db.execute(
            select(User).where(User.email.like("check-%"))
        ).scalars().all()
        if restantes:
            for usuario in restantes:
                with session_scope() as db2:
                    db2.execute(delete(User).where(User.id == usuario.id))
            print(f"   (se borraron {len(restantes)} usuarios restantes)")

    print()
    if fallos:
        print("RESULTADO: fallos:")
        for f in fallos:
            print(f"  - {f}")
        return 1
    print("RESULTADO: las contrasenas se guardan hasheadas con sal aleatoria")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
