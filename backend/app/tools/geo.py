"""Geocodificacion: convierte nombre de ciudad en coordenadas.

Usa la API de geocodificacion de Open-Meteo (mismo proveedor que el clima,
mismo limite gratuito de 10.000 llamadas/dia, sin clave de API).

Nominatim (OpenStreetMap) se integra en la FASE 7 como segunda opcion: su
limite de 1 peticion por segundo lo hace unsuitable como fuente principal.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.logging import get_logger
from app.tools.http_client import ExternalClient

logger = get_logger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


@dataclass(frozen=True)
class GeoPlace:
    """Un lugar geolocalizado."""

    name: str
    country: str
    country_code: str
    region: str | None
    latitude: float
    longitude: float

    def describe(self) -> str:
        """Descripcion legible del lugar."""
        partes = [self.name]
        if self.region:
            partes.append(self.region)
        if self.country:
            partes.append(self.country)
        return ", ".join(partes)


def geocode(
    name: str,
    country_code: str | None = None,
    count: int = 1,
) -> list[GeoPlace]:
    """Busca las coordenadas de un lugar.

    `country_code` acota la busqueda a un pais (codigo ISO de 2 letras),
    lo que evita que "Valencia" acabe en Venezuela cuando el usuario
    queria la ciudad de Espana.
    """
    if not name or not name.strip():
        return []

    params: dict[str, object] = {
        "name": name.strip(),
        "count": count,
        "language": "es",
        "format": "json",
    }
    if country_code:
        params["country_code"] = country_code.upper()

    with ExternalClient() as client:
        payload = client.get_json(GEOCODING_URL, params)

    results = payload.get("results") or []
    lugares: list[GeoPlace] = []

    for item in results:
        try:
            lugares.append(
                GeoPlace(
                    name=item.get("name", name),
                    country=item.get("country", ""),
                    country_code=item.get("country_code", ""),
                    region=item.get("admin1"),
                    latitude=float(item["latitude"]),
                    longitude=float(item["longitude"]),
                )
            )
        except (KeyError, TypeError, ValueError):
            logger.warning("Resultado de geocodificacion incompleto, se omite: %s", item)
            continue

    return lugares


def geocode_one(
    name: str,
    country_code: str | None = None,
) -> GeoPlace | None:
    """Devuelve el primer resultado o `None` si no hay ninguno."""
    resultados = geocode(name, country_code, count=1)
    return resultados[0] if resultados else None
