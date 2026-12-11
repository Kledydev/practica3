"""Pruebas de autenticacion y de aislamiento entre usuarios.

Se prueba contra la base de datos real de Neon: los usuarios creados se
limpian al final de cada prueba para no dejar basura.
"""
from __future__ import annotations

import secrets
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.database.session import SessionLocal
from app.main import app
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User

client = TestClient(app)


def _contrasena_aleatoria() -> str:
    """Genera una contrasena valida y distinta en cada prueba.

    No se escribe ninguna contrasena fija en el repositorio: la cuenta de
    prueba se borra al terminar, pero una credencial en el codigo puede
    terminar en un tutorial o en un README sin querer.
    """
    return f"Clave{secrets.token_hex(8)}9"


def _limpiar_usuario(user_id: uuid.UUID) -> None:
    """Borra el usuario y todo lo que le pertenece."""
    with SessionLocal() as db:
        db.execute(
            delete(Message).where(Message.user_id == user_id)
        )
        db.execute(
            delete(Conversation).where(Conversation.user_id == user_id)
        )
        db.execute(delete(User).where(User.id == user_id))
        db.commit()


@pytest.fixture
def usuario_a():
    """Registra un usuario y lo borra al terminar."""
    email = f"prueba-a-{uuid.uuid4().hex[:8]}@example.com"
    contrasena = _contrasena_aleatoria()
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "username": f"prueba_a_{uuid.uuid4().hex[:8]}",
            "password": contrasena,
            "full_name": "Usuario de Prueba A",
        },
    )
    assert response.status_code == 201, response.text
    datos = response.json()
    yield {**datos, "password": contrasena}
    _limpiar_usuario(uuid.UUID(datos["user"]["id"]))


@pytest.fixture
def usuario_b():
    """Registra un segundo usuario, independiente del primero."""
    email = f"prueba-b-{uuid.uuid4().hex[:8]}@example.com"
    contrasena = _contrasena_aleatoria()
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "username": f"prueba_b_{uuid.uuid4().hex[:8]}",
            "password": contrasena,
            "full_name": "Usuario de Prueba B",
        },
    )
    assert response.status_code == 201, response.text
    datos = response.json()
    yield {**datos, "password": contrasena}
    _limpiar_usuario(uuid.UUID(datos["user"]["id"]))


# --- Registro -------------------------------------------------------------

def test_registro_devuelve_token_y_usuario(usuario_a) -> None:
    """El registro devuelve el usuario y un token de acceso."""
    assert "access_token" in usuario_a
    assert usuario_a["token_type"] == "bearer"
    assert usuario_a["user"]["email"].endswith("@example.com")
    assert "password" not in usuario_a["user"]
    assert "password_hash" not in usuario_a["user"]


def test_registro_rechaza_email_duplicado(usuario_a) -> None:
    """No se puede registrar dos veces el mismo correo."""
    response = client.post(
        "/api/auth/register",
        json={
            "email": usuario_a["user"]["email"],
            "username": f"otro_{uuid.uuid4().hex[:8]}",
            "password": _contrasena_aleatoria(),
        },
    )
    assert response.status_code == 409
    assert response.json()["code"] == "user_exists"


def test_registro_rechaza_correo_invalido() -> None:
    """Un correo con formato invalido se rechaza antes de tocar la base."""
    response = client.post(
        "/api/auth/register",
        json={
            "email": "esto-no-es-un-correo",
            "username": f"x_{uuid.uuid4().hex[:8]}",
            "password": _contrasena_aleatoria(),
        },
    )
    assert response.status_code == 422


def test_registro_rechaza_contrasena_corta() -> None:
    """La contrasena debe tener al menos 8 caracteres."""
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"corto-{uuid.uuid4().hex[:8]}@example.com",
            "username": f"c_{uuid.uuid4().hex[:8]}",
            "password": "corta1",
        },
    )
    assert response.status_code == 422


def test_registro_normaliza_el_correo() -> None:
    """El correo se guarda en minusculas, sin espacios."""
    sufijo = uuid.uuid4().hex[:8]
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"  MAYUSCULAS-{sufijo}@Example.COM  ",
            "username": f"mayu_{sufijo}",
            "password": _contrasena_aleatoria(),
        },
    )
    assert response.status_code == 201
    assert response.json()["user"]["email"] == f"mayusculas-{sufijo}@example.com"

    _limpiar_usuario(uuid.UUID(response.json()["user"]["id"]))


# --- Login ---------------------------------------------------------------

def test_login_correcto(usuario_a) -> None:
    """El inicio de sesion con credenciales validas devuelve token."""
    response = client.post(
        "/api/auth/login",
        json={
            "email": usuario_a["user"]["email"],
            "password": usuario_a["password"],
        },
    )
    assert response.status_code == 200
    assert response.json()["user"]["id"] == usuario_a["user"]["id"]
    assert response.json()["access_token"]


def test_login_con_contrasena_incorrecta(usuario_a) -> None:
    """Una contrasena incorrecta devuelve 401 con mensaje generico."""
    response = client.post(
        "/api/auth/login",
        json={
            "email": usuario_a["user"]["email"],
            "password": f"{usuario_a['password']}X",
        },
    )
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_login_con_correo_inexistente() -> None:
    """Un correo inexistente devuelve el mismo 401 que una contrasena mala.

    No debe poder distinguirse un caso del otro: si no, se podrian enumerar
    las cuentas registradas.
    """
    response = client.post(
        "/api/auth/login",
        json={
            "email": f"nadie-{uuid.uuid4().hex[:8]}@example.com",
            "password": _contrasena_aleatoria(),
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Correo electronico o contrasena incorrectos."


# --- Token y rutas protegidas ---------------------------------------------

def test_me_sin_token_devuelve_401() -> None:
    """Sin cabecera Authorization, la ruta protegida devuelve 401."""
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_me_con_token_invalido_devuelve_401() -> None:
    """Un token manipulado se rechaza."""
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer token.inventado.aqui"},
    )
    assert response.status_code == 401


def test_me_devuelve_el_usuario_autenticado(usuario_a) -> None:
    """Con token valido devuelve el perfil del usuario."""
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == usuario_a["user"]["email"]


# --- Perfil y seguridad ---------------------------------------------------

def test_actualizar_nombre_del_perfil(usuario_a) -> None:
    """El propietario puede cambiar su nombre visible."""
    response = client.patch(
        "/api/auth/me",
        json={"full_name": "  Ada   Lovelace  "},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Ada Lovelace"

    perfil = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert perfil.json()["full_name"] == "Ada Lovelace"


def test_actualizar_perfil_vacio_deja_none(usuario_a) -> None:
    """Un nombre vacio se normaliza a `None`, no a cadena vacia."""
    response = client.patch(
        "/api/auth/me",
        json={"full_name": "   "},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["full_name"] is None


def test_perfil_exige_autenticacion() -> None:
    """Sin token no se puede modificar el perfil ni la contrasena."""
    assert client.patch("/api/auth/me", json={"full_name": "Anon"}).status_code == 401
    assert (
        client.post(
            "/api/auth/me/password",
            json={"current_password": "x1234567", "new_password": "y1234567"},
        ).status_code
        == 401
    )


def test_cambiar_contrasena_permite_login_con_la_nueva(usuario_a) -> None:
    """Tras el cambio, la nueva contrasena funciona y la anterior no."""
    nueva = _contrasena_aleatoria()

    response = client.post(
        "/api/auth/me/password",
        json={
            "current_password": usuario_a["password"],
            "new_password": nueva,
        },
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True

    con_nueva = client.post(
        "/api/auth/login",
        json={"email": usuario_a["user"]["email"], "password": nueva},
    )
    assert con_nueva.status_code == 200

    con_anterior = client.post(
        "/api/auth/login",
        json={"email": usuario_a["user"]["email"], "password": usuario_a["password"]},
    )
    assert con_anterior.status_code == 401


def test_cambiar_contrasena_rechaza_actual_incorrecta(usuario_a) -> None:
    """La contrasena actual incorrecta devuelve 422, no un 401 de sesion."""
    response = client.post(
        "/api/auth/me/password",
        json={
            "current_password": f"{usuario_a['password']}X",
            "new_password": _contrasena_aleatoria(),
        },
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_current_password"

    # La sesion y la contrasena original siguen siendo validas
    assert (
        client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
        ).status_code
        == 200
    )


def test_cambiar_contrasena_valida_las_reglas(usuario_a) -> None:
    """Se rechazan contrasenas debiles o identicas a la actual."""
    debil = client.post(
        "/api/auth/me/password",
        json={"current_password": usuario_a["password"], "new_password": "sololetras"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert debil.status_code == 422

    igual = client.post(
        "/api/auth/me/password",
        json={
            "current_password": usuario_a["password"],
            "new_password": usuario_a["password"],
        },
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert igual.status_code == 422
    assert igual.json()["code"] == "same_password"


def test_conversaciones_exigen_autenticacion() -> None:
    """Las conversaciones son privadas: sin token no hay acceso."""
    response = client.get("/api/conversations")
    assert response.status_code == 401


# --- Aislamiento entre usuarios ------------------------------------------

def test_usuario_b_no_ve_las_conversaciones_de_a(usuario_a, usuario_b) -> None:
    """Cada usuario solo ve sus propias conversaciones."""
    # A crea una conversacion
    creada = client.post(
        "/api/conversations",
        json={"title": "Conversacion privada de A", "city": "Portoviejo"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert creada.status_code == 201
    conversation_id = creada.json()["id"]

    # A la ve
    lista_a = client.get(
        "/api/conversations",
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert creada.json()["id"] in [c["id"] for c in lista_a.json()]

    # B no la ve
    lista_b = client.get(
        "/api/conversations",
        headers={"Authorization": f"Bearer {usuario_b['access_token']}"},
    )
    assert conversation_id not in [c["id"] for c in lista_b.json()]
    assert lista_b.json() == []


def test_usuario_b_no_puede_abrir_la_conversacion_de_a(usuario_a, usuario_b) -> None:
    """Con el identificador adivinado, B recibe 404."""
    creada = client.post(
        "/api/conversations",
        json={"title": "Conversacion privada de A"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    conversation_id = creada.json()["id"]

    response = client.get(
        f"/api/conversations/{conversation_id}",
        headers={"Authorization": f"Bearer {usuario_b['access_token']}"},
    )
    assert response.status_code == 404


def test_usuario_b_no_puede_renombrar_ni_borrar_la_conversacion_de_a(
    usuario_a, usuario_b
) -> None:
    """B no puede modificar ni borrar recursos de A."""
    creada = client.post(
        "/api/conversations",
        json={"title": "Conversacion privada de A"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    conversation_id = creada.json()["id"]

    renombrar = client.patch(
        f"/api/conversations/{conversation_id}",
        json={"title": "Renombrada por B"},
        headers={"Authorization": f"Bearer {usuario_b['access_token']}"},
    )
    assert renombrar.status_code == 404

    borrar = client.delete(
        f"/api/conversations/{conversation_id}",
        headers={"Authorization": f"Bearer {usuario_b['access_token']}"},
    )
    assert borrar.status_code == 404

    # La conversacion sigue existiendo con su titulo original
    sigue = client.get(
        f"/api/conversations/{conversation_id}",
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert sigue.status_code == 200
    assert sigue.json()["conversation"]["title"] == "Conversacion privada de A"


# --- Conversaciones ------------------------------------------------------

def test_crear_conversacion_asigna_thread_id_unico(usuario_a) -> None:
    """Cada conversacion recibe su propio thread_id."""
    primera = client.post(
        "/api/conversations",
        json={"title": "Primera"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    segunda = client.post(
        "/api/conversations",
        json={"title": "Segunda"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )

    assert primera.status_code == 201
    assert primera.json()["thread_id"] != segunda.json()["thread_id"]
    assert primera.json()["id"] != primera.json()["thread_id"]


def test_renombrar_conversacion(usuario_a) -> None:
    """El propietario puede renombrar su conversacion."""
    creada = client.post(
        "/api/conversations",
        json={"title": "Nombre antiguo"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    conversation_id = creada.json()["id"]

    respuesta = client.patch(
        f"/api/conversations/{conversation_id}",
        json={"title": "Nombre nuevo"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["title"] == "Nombre nuevo"


def test_borrar_conversacion(usuario_a) -> None:
    """Al borrar, la conversacion deja de existir."""
    creada = client.post(
        "/api/conversations",
        json={"title": "Temporal"},
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    conversation_id = creada.json()["id"]

    borrar = client.delete(
        f"/api/conversations/{conversation_id}",
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert borrar.status_code == 204

    leer = client.get(
        f"/api/conversations/{conversation_id}",
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert leer.status_code == 404


def test_contrasena_se_guarda_hasheada(usuario_a) -> None:
    """La contrasena nunca se guarda en texto plano."""
    contrasena = usuario_a["password"]

    with SessionLocal() as db:
        usuario = db.execute(
            select(User).where(User.id == uuid.UUID(usuario_a["user"]["id"]))
        ).scalar_one()

    assert usuario is not None
    assert usuario.password_hash != contrasena
    assert usuario.password_hash.startswith("$2b$")
    assert contrasena not in usuario.password_hash


def test_logout_requiere_autenticacion(usuario_a) -> None:
    """El cierre de sesion exige un token valido."""
    response = client.post("/api/auth/logout")
    assert response.status_code == 401

    response = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {usuario_a['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True
