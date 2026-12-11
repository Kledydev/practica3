"""Verificacion E2E real del chat persistente (FASE 8 y 10).

Recorre el flujo completo contra el backend real, la base Neon y Gemini:
registro -> conversacion -> dos turnos con memoria -> historial -> borrado.

Uso:  python scripts/verify_chat.py
"""
from __future__ import annotations

import secrets
import sys
import unicodedata
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete, text  # noqa: E402

from app.database.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402

FAILS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


def normalizar(texto: str) -> str:
    """Minusculas y sin tildes, para comparar respuestas del modelo."""
    descompuesto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def contar_mensajes(conversation_id: str) -> int:
    with engine.connect() as conn:
        fila = conn.execute(
            text(
                "SELECT count(*) AS total FROM messages "
                "WHERE conversation_id = :id"
            ),
            {"id": conversation_id},
        ).fetchone()
    return int(fila.total)


def contar_checkpoints(thread_id: str) -> int:
    with engine.connect() as conn:
        fila = conn.execute(
            text("SELECT count(*) AS total FROM checkpoints WHERE thread_id = :id"),
            {"id": thread_id},
        ).fetchone()
    return int(fila.total)


def main() -> int:
    cliente = TestClient(app)
    email = f"e2e-{uuid.uuid4().hex[:8]}@example.com"
    contrasena = f"Clave{secrets.token_hex(8)}9"
    usuario_id: str | None = None

    try:
        print("[1] Registro e inicio de sesion")
        respuesta = cliente.post(
            "/api/auth/register",
            json={
                "email": email,
                "username": f"e2e_{uuid.uuid4().hex[:8]}",
                "password": contrasena,
                "full_name": "Usuaria E2E",
            },
        )
        check("registro 201", respuesta.status_code == 201, respuesta.text[:120])
        if respuesta.status_code != 201:
            return 1
        datos = respuesta.json()
        usuario_id = datos["user"]["id"]
        cabeceras = {"Authorization": f"Bearer {datos['access_token']}"}
        check("token recibido", bool(datos["access_token"]), datos["access_token"][:24] + "...")

        print("\n[2] Crear conversacion con destino")
        respuesta = cliente.post(
            "/api/conversations",
            headers=cabeceras,
            json={
                "country_code": "EC",
                "country": "Ecuador",
                "region": "Manabi",
                "city": "Portoviejo",
            },
        )
        check("conversacion 201", respuesta.status_code == 201, respuesta.text[:120])
        if respuesta.status_code != 201:
            return 1
        conversacion = respuesta.json()
        thread_id = conversacion["thread_id"]
        check("thread_id propio", bool(thread_id), thread_id[:8] + "...")
        check(
            "titulo inicial",
            conversacion["title"].startswith("Nueva conversacion"),
            conversacion["title"],
        )

        print("\n[3] Primer turno: el agente usa herramientas y responde")
        respuesta = cliente.post(
            f"/api/conversations/{conversacion['id']}/messages",
            headers=cabeceras,
            json={"content": "Me llamo Lucia y viajo a Portoviejo. Que clima hace hoy?"},
        )
        check("turno 1 -> 200", respuesta.status_code == 200, respuesta.text[:160])
        if respuesta.status_code != 200:
            return 1
        turno1 = respuesta.json()
        check("respuesta con texto", bool(turno1["message"]["content"].strip()),
              turno1["message"]["content"][:110].replace("\n", " "))
        check("herramientas usadas", bool(turno1["tool_calls"]),
              ", ".join(c["name"] for c in turno1["tool_calls"]) or "ninguna")
        check("fuentes visibles", bool(turno1["sources"]),
              f"{len(turno1['sources'])} fuente(s)")
        nombres_herramientas = {c["name"] for c in turno1["tool_calls"]}
        if "buscar_documentos" in nombres_herramientas:
            check("alcance declarado al usar RAG", bool(turno1["scope"]),
                  f"{turno1['scope']} / {turno1['scope_label']}")
        else:
            check(
                "sin RAG no se inventa alcance",
                turno1["scope"] is None,
                f"herramientas: {', '.join(sorted(nombres_herramientas))}",
            )

        print("\n[4] Segundo turno: la memoria persiste")
        respuesta = cliente.post(
            f"/api/conversations/{conversacion['id']}/messages",
            headers=cabeceras,
            json={"content": "Como me llamo y a que ciudad dije que viajaba?"},
        )
        check("turno 2 -> 200", respuesta.status_code == 200, respuesta.text[:160])
        if respuesta.status_code != 200:
            return 1
        turno2 = respuesta.json()
        contenido = normalizar(turno2["message"]["content"])
        check("recuerda el nombre", "lucia" in contenido,
              turno2["message"]["content"][:130].replace("\n", " "))
        check("recuerda la ciudad", "portoviejo" in contenido, "si")

        print("\n[5] Historial persistido")
        detalle = cliente.get(
            f"/api/conversations/{conversacion['id']}", headers=cabeceras
        )
        check("detalle 200", detalle.status_code == 200, detalle.text[:120])
        cuerpo = detalle.json()
        roles = [m["role"] for m in cuerpo["messages"]]
        check("cuatro mensajes en orden", roles == ["user", "assistant", "user", "assistant"],
              str(roles))
        check("titulo automatico", cuerpo["conversation"]["title"].startswith("Me llamo Lucia"),
              cuerpo["conversation"]["title"])
        check("mensajes en la base", contar_mensajes(conversacion["id"]) == 4,
              f"{contar_mensajes(conversacion['id'])} fila(s)")
        check("checkpoints del hilo", contar_checkpoints(thread_id) > 0,
              f"{contar_checkpoints(thread_id)} fila(s)")

        print("\n[6] Aislamiento: otro usuario no puede leer la conversacion")
        otro = cliente.post(
            "/api/auth/register",
            json={
                "email": f"e2e-{uuid.uuid4().hex[:8]}@example.com",
                "username": f"e2e_{uuid.uuid4().hex[:8]}",
                "password": contrasena,
                "full_name": "Intruso E2E",
            },
        ).json()
        intruso = {"Authorization": f"Bearer {otro['access_token']}"}
        ajeno = cliente.get(
            f"/api/conversations/{conversacion['id']}", headers=intruso
        )
        check("404 para el intruso", ajeno.status_code == 404, ajeno.text[:100])
        with SessionLocal() as db:
            db.execute(delete(User).where(User.id == uuid.UUID(otro["user"]["id"])))
            db.commit()

        print("\n[7] Borrado coherente")
        borrado = cliente.delete(
            f"/api/conversations/{conversacion['id']}", headers=cabeceras
        )
        check("delete 204", borrado.status_code == 204, borrado.text[:100])
        check("mensajes borrados", contar_mensajes(conversacion["id"]) == 0,
              f"{contar_mensajes(conversacion['id'])} fila(s)")
        check("checkpoints borrados", contar_checkpoints(thread_id) == 0,
              f"{contar_checkpoints(thread_id)} fila(s)")
    finally:
        if usuario_id:
            with SessionLocal() as db:
                db.execute(delete(User).where(User.id == uuid.UUID(usuario_id)))
                db.commit()

    print(
        "\nRESULTADO: todas las comprobaciones pasaron"
        if not FAILS
        else f"\nRESULTADO: {len(FAILS)} fallo(s): {FAILS}"
    )
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
