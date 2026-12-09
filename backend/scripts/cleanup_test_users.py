"""Limpia las cuentas de prueba creadas durante el desarrollo.

Borra los usuarios cuyo correo empieza por el prefijo indicado, y con ello
sus conversaciones, mensajes y checkpoints asociados.

Uso:  python scripts/cleanup_test_users.py [prefijo]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, func, select  # noqa: E402

from app.database.session import session_scope  # noqa: E402
from app.models.conversation import Conversation  # noqa: E402
from app.models.message import Message  # noqa: E402
from app.models.user import User  # noqa: E402

PREFIJO_POR_DEFECTO = "prueba-"


def main() -> int:
    prefijo = sys.argv[1] if len(sys.argv) > 1 else PREFIJO_POR_DEFECTO

    with session_scope() as db:
        usuarios = db.execute(
            select(User).where(User.email.like(f"{prefijo}%"))
        ).scalars().all()

        if not usuarios:
            print(f"No hay usuarios con el prefijo '{prefijo}'.")
            return 0

        ids = [u.id for u in usuarios]
        print(f"Usuarios a borrar: {len(usuarios)}")

        mensajes = db.execute(
            select(func.count(Message.id)).where(Message.user_id.in_(ids))
        ).scalar_one()
        conversaciones = db.execute(
            select(func.count(Conversation.id)).where(Conversation.user_id.in_(ids))
        ).scalar_one()

        for usuario in usuarios:
            print(f"  - {usuario.email} ({usuario.username})")

        # El borrado en cascada de las tablas ya limpia conversaciones y
        # mensajes; se hace explicito para no depender del orden de la BD.
        db.execute(delete(Message).where(Message.user_id.in_(ids)))
        db.execute(delete(Conversation).where(Conversation.user_id.in_(ids)))
        db.execute(delete(User).where(User.id.in_(ids)))

    print(f"\nBorrados {mensajes} mensajes y {conversaciones} conversaciones.")
    print("OK: base de datos limpia de cuentas de prueba")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
