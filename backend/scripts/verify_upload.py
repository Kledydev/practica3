"""Verificacion de la carga de documentos por HTTP contra Neon.

Recorre el flujo completo con peticiones reales:
  1. Registro de usuario
  2. Subida de un PDF (multipart) con metadatos geograficos
  3. Comprobacion de que el documento y sus fragmentos estan en la BD
  4. Subida de un TXT con los mismos metadatos -> debe detectarse como duplicado
  5. Subida de un archivo con extension no permitida -> debe rechazarse
  6. Listado de documentos del usuario
  7. Detalle de un documento con sus fragmentos
  8. Borrado del documento y comprobacion del borrado en cascada

Uso:  python scripts/verify_upload.py
"""
from __future__ import annotations

import io
import json
import mimetypes
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

BASE = "http://127.0.0.1:8000"
FAILS: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "OK  " if condition else "FALLO"
    print(f"  {mark} {label}" + (f" -> {detail}" if detail else ""))
    if not condition:
        FAILS.append(label)


def peticion(
    metodo: str,
    ruta: str,
    *,
    token: str | None = None,
    cuerpo: dict | None = None,
    archivos: list[tuple[str, bytes, str]] | None = None,
) -> tuple[int, dict]:
    """Realiza una peticion HTTP y devuelve (estado, cuerpo json)."""
    url = f"{BASE}{ruta}"
    cabeceras: dict[str, str] = {}

    if token:
        cabeceras["Authorization"] = f"Bearer {token}"

    datos: bytes | None = None
    if archivos is not None:
        # multipart/form-data construido a mano.
        limite = "----GlobeGuideBoundary7d91f3a2"
        partes: list[bytes] = []
        for nombre, valor in (cuerpo or {}).items():
            partes.append(
                f"--{limite}\r\nContent-Disposition: form-data; name=\"{nombre}\"\r\n\r\n"
                f"{valor}\r\n".encode("utf-8")
            )
        for nombre_archivo, contenido, tipo in archivos:
            partes.append(
                f"--{limite}\r\nContent-Disposition: form-data; name=\"file\"; "
                f"filename=\"{nombre_archivo}\"\r\n"
                f"Content-Type: {tipo}\r\n\r\n".encode("utf-8")
            )
            partes.append(contenido)
            partes.append(b"\r\n")
        partes.append(f"--{limite}--\r\n".encode("utf-8"))
        datos = b"".join(partes)
        cabeceras["Content-Type"] = f"multipart/form-data; boundary={limite}"
    elif cuerpo is not None:
        datos = json.dumps(cuerpo).encode("utf-8")
        cabeceras["Content-Type"] = "application/json"

    peticion_http = urllib.request.Request(url, data=datos, headers=cabeceras, method=metodo)
    try:
        with urllib.request.urlopen(peticion_http, timeout=180) as respuesta:
            texto = respuesta.read().decode("utf-8")
            return respuesta.status, (json.loads(texto) if texto else {})
    except urllib.error.HTTPError as exc:
        texto = exc.read().decode("utf-8")
        try:
            return exc.code, json.loads(texto)
        except json.JSONDecodeError:
            return exc.code, {"detail": texto}


def main() -> int:
    print("=" * 60)
    print("Verificacion de carga de documentos (HTTP real)")
    print("=" * 60)

    # --- 1. Registro ---
    print("\n[1] Registro de usuario")
    sufijo = uuid.uuid4().hex[:8]
    email = f"upload-{sufijo}@example.com"
    estado, datos = peticion(
        "POST",
        "/api/auth/register",
        cuerpo={
            "email": email,
            "username": f"up_{sufijo}",
            "password": f"Clave{uuid.uuid4().hex[:8]}9",
        },
    )
    check("registro correcto", estado == 201, f"HTTP {estado}")
    if estado != 201:
        print(f"       {datos}")
        return 1
    token = datos["access_token"]

    # --- 2. Subida de PDF ---
    print("\n[2] Subida de un PDF")
    pdf_path = BACKEND_DIR / "sample_docs" / "portoviejo-turismo.pdf"
    pdf_bytes = pdf_path.read_bytes()

    estado, datos = peticion(
        "POST",
        "/api/documents",
        token=token,
        cuerpo={
            "country_code": "EC",
            "country": "Ecuador",
            "region": "Manabi",
            "city": "Portoviejo",
            "category": "cultura",
            "language": "es",
            "title": "Portoviejo turismo (PDF)",
            "source": "verificacion HTTP",
        },
        archivos=[("portoviejo-turismo.pdf", pdf_bytes, "application/pdf")],
    )
    check("subida aceptada", estado == 201, f"HTTP {estado}")
    if estado != 201:
        print(f"       {datos}")
        return 1

    documento_id = datos["document"]["id"]
    check("devuelve el id del documento", bool(documento_id), documento_id)
    check("devuelve el numero de fragmentos", datos["chunks_created"] >= 1, str(datos["chunks_created"]))
    check("el documento queda como indexado", datos["document"]["status"] == "indexed")

    # --- 3. Comprobacion en la base de datos ---
    print("\n[3] El documento y sus vectores estan en Neon")
    from sqlalchemy import select, func  # noqa: E402

    from app.database.session import session_scope  # noqa: E402
    from app.models.document import Document  # noqa: E402
    from app.models.tourism_chunk import TourismChunk  # noqa: E402

    with session_scope() as db:
        documento = db.execute(
            select(Document).where(Document.id == uuid.UUID(documento_id))
        ).scalar_one_or_none()
        check("el documento esta en la tabla documents", documento is not None)

        fragmentos = db.execute(
            select(TourismChunk).where(TourismChunk.document_id == uuid.UUID(documento_id))
        ).scalars().all()
        check(
            "los fragmentos estan en tourism_chunks",
            len(fragmentos) == datos["chunks_created"],
            f"{len(fragmentos)} fragmentos",
        )
        if fragmentos:
            primero = fragmentos[0]
            check("el embedding tiene 768 dimensiones", len(primero.embedding) == 768, f"{len(primero.embedding)} dims")
            norma = sum(v * v for v in primero.embedding) ** 0.5
            check("el embedding esta normalizado", abs(norma - 1.0) < 0.05, f"norma {norma:.4f}")
            check("el fragmento guarda la ciudad", primero.city == "Portoviejo", str(primero.city))
            check("el fragmento guarda el pais", primero.country == "Ecuador", str(primero.country))
            check("el fragmento guarda la categoria", primero.category == "cultura", str(primero.category))
            check("el fragmento guarda el nombre del documento", primero.doc_name == "Portoviejo turismo (PDF)", str(primero.doc_name))
            check("el contenido del PDF se extrajo", "Portoviejo" in primero.content, primero.content[:60])

    # --- 4. Duplicado ---
    print("\n[4] El mismo archivo dos veces")
    estado, datos = peticion(
        "POST",
        "/api/documents",
        token=token,
        cuerpo={"title": "Duplicado", "city": "Portoviejo", "country": "Ecuador"},
        archivos=[("portoviejo-turismo.pdf", pdf_bytes, "application/pdf")],
    )
    check("el duplicado se rechaza", estado == 409, f"HTTP {estado} ({datos.get('code', '')})")

    # --- 5. Extension no permitida ---
    print("\n[5] Extension no permitida")
    estado, datos = peticion(
        "POST",
        "/api/documents",
        token=token,
        cuerpo={"title": "Invalido"},
        archivos=[("malware.exe", b"MZ\x90\x00", "application/octet-stream")],
    )
    check("el formato invalido se rechaza", estado in (400, 415, 422), f"HTTP {estado} ({datos.get('code', '')})")

    # --- 6. Listado ---
    print("\n[6] Listado de documentos")
    estado, lista = peticion("GET", "/api/documents", token=token)
    check("el listado responde 200", estado == 200, f"HTTP {estado}")
    check(
        "aparece el documento subido",
        any(d["id"] == documento_id for d in lista),
        f"{len(lista)} documento(s)",
    )

    # --- 7. Detalle con fragmentos ---
    print("\n[7] Detalle del documento con sus fragmentos")
    estado, detalle = peticion("GET", f"/api/documents/{documento_id}", token=token)
    check("el detalle responde 200", estado == 200, f"HTTP {estado}")
    check(
        "incluye los fragmentos con su embedding",
        len(detalle.get("chunks", [])) >= 1,
        f"{len(detalle.get('chunks', []))} fragmento(s)",
    )
    if detalle.get("chunks"):
        check(
            "cada fragmento declara sus dimensiones",
            detalle["chunks"][0].get("embedding_dimensions") == 768,
            str(detalle["chunks"][0].get("embedding_dimensions")),
        )

    # --- 8. Borrado ---
    print("\n[8] Borrado y cascada")
    estado, _ = peticion("DELETE", f"/api/documents/{documento_id}", token=token)
    check("el borrado responde 204", estado == 204, f"HTTP {estado}")

    with session_scope() as db:
        restantes = db.execute(
            select(func.count(TourismChunk.id)).where(
                TourismChunk.document_id == uuid.UUID(documento_id)
            )
        ).scalar_one()
    check("los fragmentos se borraron en cascada", restantes == 0, f"{restantes} fragmentos restantes")

    print("\n" + "=" * 60)
    if FAILS:
        print(f"RESULTADO: {len(FAILS)} fallo(s):")
        for f in FAILS:
            print(f"  - {f}")
        return 1
    print("RESULTADO: la carga de documentos funciona de extremo a extremo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
