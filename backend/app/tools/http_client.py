"""Cliente HTTP compartido por las herramientas externas.

Centraliza el timeout, el User-Agent obligatorio de Nominatim y el manejo
de errores, de modo que ninguna herramienta tenga que reinventarlos.
"""
from __future__ import annotations

import httpx
from app.core.exceptions import ExternalServiceError

# User-Agent identificable: Nominatim lo exige en su politica de uso.
# Sin un User-Agent valido, el servidor puede bloquear las peticiones.
USER_AGENT = "GlobeGuideAI/0.1 (proyecto academico; contacto: kledy@example.com)"

DEFAULT_TIMEOUT = 15.0


class ExternalClient:
    """Cliente HTTP con manejo uniforme de errores de APIs externas."""

    def __init__(self, timeout: float = DEFAULT_TIMEOUT) -> None:
        self._client = httpx.Client(
            timeout=timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )

    def get_json(self, url: str, params: dict[str, object] | None = None) -> dict:
        """Realiza un GET y devuelve el JSON.

        Lanza `ExternalServiceError` con un mensaje util si la API falla,
        agota el tiempo o devuelve algo que no es JSON.
        """
        try:
            response = self._client.get(url, params=params)
        except httpx.TimeoutException as exc:
            raise ExternalServiceError(
                "La fuente externa no respondio a tiempo. Intenta de nuevo en unos segundos.",
                "external_timeout",
            ) from exc
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                f"No se pudo contactar con la fuente externa: {type(exc).__name__}.",
                "external_unreachable",
            ) from exc

        if response.status_code == 429:
            raise ExternalServiceError(
                "La fuente externa alcanzo su limite de uso. Intenta de nuevo mas tarde.",
                "external_rate_limited",
            )
        if response.status_code >= 400:
            raise ExternalServiceError(
                f"La fuente externa devolvio un error (HTTP {response.status_code}).",
                "external_error",
            )

        try:
            return response.json()
        except ValueError as exc:
            raise ExternalServiceError(
                "La fuente externa devolvio una respuesta ilegible.",
                "external_bad_payload",
            ) from exc

    def close(self) -> None:
        """Cierra las conexiones abiertas."""
        self._client.close()

    def __enter__(self) -> "ExternalClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
