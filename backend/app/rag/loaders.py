"""Extraccion y limpieza del texto de los documentos cargados.

Soporta PDF, TXT y Markdown. El texto se limpia antes de partirlo en
fragmentos: se eliminan caracteres de control, se normalizan los saltos de
linea y se colapsan los espacios repetidos. Un PDF con columnas o tablas
puede extraerse con ruido; los documentos de ejemplo del proyecto son texto
plano precisamente para que la prueba sea reproducible.
"""
from __future__ import annotations

import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from app.core.exceptions import ValidationError

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown"}

# Caracteres de control que no aportan nada al texto y ensucian los
# embeddings. Se conservan los saltos de linea y los tabuladores (que luego
# se convierten en espacios).
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTIPLE_BLANKS = re.compile(r"[ \t]+")
_MULTIPLE_NEWLINES = re.compile(r"\n{3,}")


@dataclass(frozen=True)
class ExtractedDocument:
    """Texto extraido de un archivo, listo para fragmentar."""

    text: str
    extension: str
    page_count: int | None = None

    @property
    def char_count(self) -> int:
        return len(self.text)


def sha256_hex(data: bytes) -> str:
    """Hash SHA-256 del contenido original."""
    return hashlib.sha256(data).hexdigest()


def file_extension(filename: str | None) -> str:
    """Extension en minusculas, incluido el punto."""
    if not filename:
        return ""
    return Path(filename).suffix.lower()


def is_supported(filename: str | None) -> bool:
    """True si la extension del archivo esta soportada."""
    return file_extension(filename) in ALLOWED_EXTENSIONS


def clean_text(raw: str) -> str:
    """Normaliza el texto sin destruir la estructura de parrafos."""
    if not raw:
        return ""

    texto = raw.replace("\r\n", "\n").replace("\r", "\n")
    texto = texto.replace("\u00a0", " ").replace("\t", " ")
    texto = _CONTROL_CHARS.sub("", texto)
    # Normaliza comillas y guiones tipograficos, pero conserva las tildes:
    # los documentos estan en espanol y las tildes son parte del contenido.
    texto = unicodedata.normalize("NFC", texto)

    lineas = [linea.strip() for linea in texto.split("\n")]
    texto = "\n".join(lineas)
    texto = _MULTIPLE_BLANKS.sub(" ", texto)
    texto = _MULTIPLE_NEWLINES.sub("\n\n", texto)
    return texto.strip()


def _decode_text(data: bytes) -> str:
    """Decodifica TXT/MD probando UTF-8 y luego los juegos de Windows."""
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    # latin-1 siempre decodifica, asi que este punto es inalcanzable.
    raise ValidationError("No se pudo leer el archivo de texto.", "unsupported_encoding")


def _extract_pdf(data: bytes) -> tuple[str, int]:
    """Extrae el texto de todas las paginas de un PDF."""
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # pragma: no cover - depende del PDF
                raise ValidationError(
                    "El PDF esta protegido con contrasena.", "encrypted_pdf"
                ) from exc

        paginas = [pagina.extract_text() or "" for pagina in reader.pages]
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(
            f"No se pudo extraer el texto del PDF: {type(exc).__name__}.",
            "invalid_pdf",
        ) from exc

    return "\n\n".join(paginas), len(paginas)


def extract_text(filename: str | None, data: bytes) -> ExtractedDocument:
    """Extrae y limpia el texto de un archivo.

    Lanza `ValidationError` si la extension no esta soportada, si el archivo
    esta vacio o si el PDF no se puede leer.
    """
    extension = file_extension(filename)
    if extension not in ALLOWED_EXTENSIONS:
        permitidas = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ValidationError(
            f"Formato no soportado. Sube un archivo con extension: {permitidas}.",
            "unsupported_file_type",
        )
    if not data:
        raise ValidationError("El archivo esta vacio.", "empty_file")

    if extension == ".pdf":
        if b"%PDF-" not in data[:1024]:
            raise ValidationError(
                "El archivo tiene extension .pdf pero no es un PDF valido.",
                "invalid_pdf_signature",
            )
        raw, page_count = _extract_pdf(data)
    else:
        raw, page_count = _decode_text(data), None

    texto = clean_text(raw)
    if not texto:
        raise ValidationError(
            "El archivo no contiene texto extraible. "
            "Si es un PDF escaneado, necesita OCR antes de subirlo.",
            "empty_document",
        )
    return ExtractedDocument(text=texto, extension=extension, page_count=page_count)
