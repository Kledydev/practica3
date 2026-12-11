"""Cliente HTTP compartido por las herramientas externas.

Centraliza el timeout, el User-Agent obligatorio de Nominatim y el manejo
de errores, de modo que ninguna herramienta tenga que reinventarlos.

Los servicios gratuitos (Open-Meteo, Wikipedia, Nominatim) devuelven 429 o
5xx de forma esporadica. En lugar de fallar al primer intento se reintenta
con una espera creciente; si aun asi falla, se lanza una excepcion de
negocio que el agente puede explicar al usuario sin inventar datos.
"""
from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)

# User-Agent identificable: Nominatim lo exige en su politica de uso y
# rechaza dominios de ejemplo. Incluye nombre de la aplicacion y contacto.
USER_AGENT = (
    "GlobeGuideAI/0.1 (proyecto academico; contacto: globeguide-ai@proton.me)"
)

DEFAULT_TIMEOUT = 15.0
MAX_RETRIES = 2
RETRY_BACKOFF = 1.5


class ExternalClient:
    """Cliente HTTP con manejo uniforme de errores de APIs externas."""

    def __init__(self, timeout: float = DEFAULT_TIMEOUT) -> None:
        self._client = httpx.Client(
            timeout=timeout,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "Accept-Language": "es",
            },
            follow_redirects=True,
        )

    def get_json(self, url: str, params: dict[str, object] | None = None) -> Any:
        """Realiza un GET y devuelve el JSON.

        Lanza `ExternalServiceError` con un mensaje util si la API falla,
        agota el tiempo o devuelve algo que no es JSON.
        """
        response = self._get_with_retries(url, params)

        try:
            return response.json()
        except ValueError as exc:
            raise ExternalServiceError(
                "La fuente externa devolvio una respuesta ilegible.",
                "external_bad_payload",
            ) from exc

    def _get_with_retries(
        self, url: str, params: dict[str, object] | None
    ) -> httpx.Response:
        ultimo_error: Exception | None = None

        for intento in range(MAX_RETRIES + 1):
            try:
                response = self._client.get(url, params=params)
            except httpx.TimeoutException as exc:
                ultimo_error = exc
                if intento < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF * (intento + 1))
                    continue
                raise ExternalServiceError(
                    "La fuente externa no respondio a tiempo. "
                    "Intenta de nuevo en unos segundos.",
                    "external_timeout",
                ) from exc
            except httpx.HTTPError as exc:
                ultimo_error = exc
                if intento < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF * (intento + 1))
                    continue
                raise ExternalServiceError(
                    f"No se pudo contactar con la fuente externa: {type(exc).__name__}.",
                    "external_unreachable",
                ) from exc

            # Reintenta solo errores transitorios.
            if response.status_code == 429 or response.status_code >= 500:
                if intento < MAX_RETRIES:
                    logger.warning(
                        "La fuente externa devolvio HTTP %s; reintento %s/%s",
                        response.status_code,
                        intento + 1,
                        MAX_RETRIES,
                    )
                    time.sleep(RETRY_BACKOFF * (intento + 1))
                    continue
                if response.status_code == 429:
                    raise ExternalServiceError(
                        "La fuente externa alcanzo su limite de uso. "
                        "Intenta de nuevo mas tarde.",
                        "external_rate_limited",
                    )
                raise ExternalServiceError(
                    "La fuente externa no esta disponible en este momento.",
                    "external_unavailable",
                )

            if response.status_code >= 400:
                raise ExternalServiceError(
                    f"La fuente externa devolvio un error (HTTP {response.status_code}).",
                    "external_error",
                )

            return response

        # Inalcanzable: el bucle siempre retorna o lanza. Se deja por claridad.
        raise ExternalServiceError(
            f"No se pudo contactar con la fuente externa: {ultimo_error}.",
            "external_unreachable",
        )

    def close(self) -> None:
        """Cierra las conexiones abiertas."""
        self._client.close()

    def __enter__(self) -> "ExternalClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
