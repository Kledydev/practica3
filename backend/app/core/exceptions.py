"""Excepciones propias de la aplicacion y su traduccion a respuestas HTTP.

Todas las excepciones de negocio heredan de `GlobeGuideError` y llevan un
codigo estable que el frontend puede usar para mostrar un mensaje adecuado.
"""
from __future__ import annotations

from fastapi import Request, status
from fastapi.responses import JSONResponse


class GlobeGuideError(Exception):
    """Excepcion base de la aplicacion."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "error"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class ValidationError(GlobeGuideError):
    """Los datos de entrada no son validos."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "validation_error"


class AuthenticationError(GlobeGuideError):
    """Las credenciales son invalidas o el token no es valido."""

    status_code = status.HTTP_401_UNAUTHORIZED
    code = "authentication_error"


class PermissionDeniedError(GlobeGuideError):
    """El usuario esta autenticado pero no tiene permiso sobre el recurso."""

    status_code = status.HTTP_403_FORBIDDEN
    code = "permission_denied"


class NotFoundError(GlobeGuideError):
    """El recurso solicitado no existe o no pertenece al usuario."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(GlobeGuideError):
    """El recurso ya existe (email duplicado, documento repetido)."""

    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class ExternalServiceError(GlobeGuideError):
    """Una API externa fallo, excedio su cuota o devolvio una respuesta vacia."""

    status_code = status.HTTP_502_BAD_GATEWAY
    code = "external_service_error"


class ModelError(GlobeGuideError):
    """El proveedor de IA fallo o agoto su cuota."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "model_error"


def register_exception_handlers(app) -> None:
    """Registra los manejadores de excepciones en la aplicacion FastAPI."""

    @app.exception_handler(GlobeGuideError)
    async def globe_guide_error_handler(request: Request, exc: GlobeGuideError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc), "code": "invalid_value"},
        )
