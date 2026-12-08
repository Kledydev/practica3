"""Seguridad: validacion de archivos y configuracion de CORS."""
from __future__ import annotations

import hashlib
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import ValidationError

# Formatos de documento aceptados en la base de conocimientos.
ALLOWED_DOCUMENT_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".txt"})

# Firmas binarias que delatan un archivo que no es lo que dice ser.
FILE_SIGNATURES: dict[str, bytes] = {
    ".pdf": b"%PDF",
}

MAX_FILENAME_LENGTH = 255


def validate_document_filename(filename: str | None) -> Path:
    """Comprueba la extension del archivo y devuelve su nombre seguro.

    Lanza `ValidationError` si la extension no esta permitida o el nombre
    es invalido.
    """
    if not filename:
        raise ValidationError("No se recibio ningun archivo.", "missing_file")

    name = Path(filename).name
    if not name or name in {".", ".."}:
        raise ValidationError("El nombre del archivo no es valido.", "invalid_filename")

    if len(name) > MAX_FILENAME_LENGTH:
        raise ValidationError(
            f"El nombre del archivo supera los {MAX_FILENAME_LENGTH} caracteres.",
            "filename_too_long",
        )

    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_DOCUMENT_EXTENSIONS:
        permitidos = ", ".join(sorted(ALLOWED_DOCUMENT_EXTENSIONS))
        raise ValidationError(
            f"Formato no permitido: '{suffix or 'sin extension'}'. Se admiten: {permitidos}.",
            "unsupported_format",
        )

    return Path(name)


def validate_document_size(size_bytes: int) -> None:
    """Comprueba que el archivo no supere el limite configurado."""
    if size_bytes <= 0:
        raise ValidationError("El archivo esta vacio.", "empty_file")

    if size_bytes > settings.max_upload_bytes:
        limite_mb = settings.max_upload_bytes / (1024 * 1024)
        raise ValidationError(
            f"El archivo supera el limite de {limite_mb:.0f} MB.",
            "file_too_large",
        )


def validate_document_signature(filename: str, content: bytes) -> None:
    """Comprueba la firma binaria del archivo cuando el formato la define.

    Para PDF se comprueba la cabecera `%PDF`. Para TXT se comprueba que el
    contenido sea texto decodificable y no contenga bytes nulos, que delatan
    un binario renombrado.
    """
    suffix = Path(filename).suffix.lower()
    signature = FILE_SIGNATURES.get(suffix)
    if signature is not None:
        if not content.startswith(signature):
            raise ValidationError(
                "El contenido del archivo no coincide con su formato declarado.",
                "signature_mismatch",
            )
        return

    if suffix == ".txt":
        if b"\x00" in content[:4096]:
            raise ValidationError(
                "El archivo no parece texto plano.", "not_plain_text"
            )
        try:
            content[:4096].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationError(
                "El archivo no esta codificado en UTF-8.", "invalid_encoding"
            ) from exc


def compute_sha256(content: bytes) -> str:
    """Huella SHA-256 del contenido, para detectar documentos duplicados."""
    return hashlib.sha256(content).hexdigest()


def sanitize_filename(filename: str) -> str:
    """Devuelve un nombre de archivo seguro para guardar en disco."""
    name = Path(filename).name
    cleaned = "".join(ch for ch in name if ch.isalnum() or ch in "._- ")
    return cleaned.strip() or "documento"
