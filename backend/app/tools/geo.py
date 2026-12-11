"""Geocodificacion: convierte un nombre de lugar en coordenadas.

Se usan dos proveedores gratuitos y complementarios:

1. **Open-Meteo Geocoding** como fuente principal: misma cuota que el clima
   (10.000 llamadas/dia), sin clave y sin limite estricto de frecuencia.
2. **Nominatim (OpenStreetMap)** como respaldo y para busquedas de lugares
   concretos (direcciones, monumentos): su politica exige un User-Agent
   identificable y **como maximo 1 peticion por segundo**. Por eso las
   llamadas se serializan con un limitador y se cachean durante una hora.

El agente nunca debe quedarse sin coordenadas por un fallo de una de las dos
fuentes: si la principal devuelve vacio o falla, se intenta la otra.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from app.core.logging import get_logger
from app.tools.http_client import ExternalClient

logger = get_logger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

# Politica de uso de Nominatim: 1 peticion por segundo como maximo absoluto.
# Se deja un margen para no rozar el limite.
NOMINATIM_MIN_INTERVAL = 1.1
CACHE_TTL_SECONDS = 3600.0

_rate_lock = threading.Lock()
_last_nominatim_call = 0.0

# Cache en memoria: (proveedor, consulta normalizada, pais, limite) -> (instante, lugares)
_cache: dict[tuple[str, str, str, int], tuple[float, list["GeoPlace"]]] = {}


@dataclass(frozen=True)
class GeoPlace:
    """Un lugar geolocalizado."""

    name: str
    country: str
    country_code: str
    region: str | None
    latitude: float
    longitude: float
    source: str = "open-meteo"

    def describe(self) -> str:
        """Descripcion legible del lugar."""
        partes = [self.name]
        if self.region:
            partes.append(self.region)
        if self.country:
            partes.append(self.country)
        return ", ".join(partes)

    def to_dict(self) -> dict[str, object]:
        """Representacion JSON para la API de destinos."""
        return {
            "label": self.describe(),
            "name": self.name,
            "country": self.country,
            "country_code": self.country_code,
            "region": self.region,
            "lat": self.latitude,
            "lon": self.longitude,
            "source": self.source,
        }


def clear_geo_cache() -> None:
    """Vacia la cache (util en pruebas y en scripts de verificacion)."""
    _cache.clear()


def _cache_get(key: tuple[str, str, str, int]) -> list[GeoPlace] | None:
    entrada = _cache.get(key)
    if entrada is None:
        return None
    creada, lugares = entrada
    if time.monotonic() - creada > CACHE_TTL_SECONDS:
        _cache.pop(key, None)
        return None
    return lugares


def _cache_put(key: tuple[str, str, str, int], lugares: list[GeoPlace]) -> list[GeoPlace]:
    _cache[key] = (time.monotonic(), lugares)
    return lugares


def _wait_for_nominatim_slot() -> None:
    """Serializa las llamadas a Nominatim respetando 1 req/s."""
    global _last_nominatim_call
    with _rate_lock:
        ahora = time.monotonic()
        espera = NOMINATIM_MIN_INTERVAL - (ahora - _last_nominatim_call)
        if espera > 0:
            time.sleep(espera)
        _last_nominatim_call = time.monotonic()


def _geocode_open_meteo(
    name: str,
    country_code: str | None,
    count: int,
) -> list[GeoPlace]:
    """Busca en la API de geocodificacion de Open-Meteo."""
    params: dict[str, object] = {
        "name": name,
        "count": count,
        "language": "es",
        "format": "json",
    }
    if country_code:
        params["country_code"] = country_code.upper()

    with ExternalClient() as client:
        payload = client.get_json(GEOCODING_URL, params)

    resultados = payload.get("results") or []
    lugares: list[GeoPlace] = []

    for item in resultados:
        try:
            lugares.append(
                GeoPlace(
                    name=item.get("name", name),
                    country=item.get("country", ""),
                    country_code=item.get("country_code", ""),
                    region=item.get("admin1"),
                    latitude=float(item["latitude"]),
                    longitude=float(item["longitude"]),
                    source="open-meteo",
                )
            )
        except (KeyError, TypeError, ValueError):
            logger.warning("Resultado de Open-Meteo incompleto, se omite: %s", item)
    return lugares


def _geocode_nominatim(
    name: str,
    country_code: str | None,
    count: int,
) -> list[GeoPlace]:
    """Busca en Nominatim (OpenStreetMap), con cache y rate limit."""
    params: dict[str, object] = {
        "q": name,
        "format": "jsonv2",
        "limit": count,
        "addressdetails": 1,
        "accept-language": "es",
    }
    if country_code:
        params["countrycodes"] = country_code.lower()

    _wait_for_nominatim_slot()
    with ExternalClient() as client:
        payload = client.get_json(NOMINATIM_URL, params)

    if not isinstance(payload, list):
        logger.warning("Nominatim devolvio un formato inesperado para %r", name)
        return []

    lugares: list[GeoPlace] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        direccion = item.get("address") or {}
        try:
            lugares.append(
                GeoPlace(
                    name=item.get("name")
                    or direccion.get("city")
                    or direccion.get("town")
                    or direccion.get("village")
                    or item.get("display_name", name).split(",")[0],
                    country=direccion.get("country", ""),
                    country_code=(direccion.get("country_code") or "").upper(),
                    region=direccion.get("state")
                    or direccion.get("province")
                    or direccion.get("county"),
                    latitude=float(item["lat"]),
                    longitude=float(item["lon"]),
                    source="nominatim",
                )
            )
        except (KeyError, TypeError, ValueError):
            logger.warning("Resultado de Nominatim incompleto, se omite: %s", item)
    return lugares


def geocode(
    name: str,
    country_code: str | None = None,
    count: int = 1,
    *,
    prefer: str = "auto",
) -> list[GeoPlace]:
    """Busca las coordenadas de un lugar.

    `country_code` acota la busqueda a un pais (codigo ISO de 2 letras), lo
    que evita que "Valencia" acabe en Venezuela cuando el usuario queria la
    ciudad de Espana.

    `prefer` elige el proveedor:
      - `"auto"` (por defecto): Open-Meteo y, si no hay resultados, Nominatim.
      - `"nominatim"`: primero Nominatim (mejor para direcciones y lugares
        concretos) y Open-Meteo como respaldo.
    """
    if not name or not name.strip():
        return []

    limpio = name.strip()
    clave = (
        "nominatim" if prefer == "nominatim" else "open-meteo",
        limpio.lower(),
        (country_code or "").upper(),
        count,
    )
    cacheado = _cache_get(clave)
    if cacheado is not None:
        return cacheado

    proveedores = (
        (_geocode_nominatim, _geocode_open_meteo)
        if prefer == "nominatim"
        else (_geocode_open_meteo, _geocode_nominatim)
    )

    lugares: list[GeoPlace] = []
    for proveedor in proveedores:
        try:
            lugares = proveedor(limpio, country_code, count)
        except Exception as exc:  # una fuente caida no debe tumbar la otra
            logger.warning(
                "Fallo la geocodificacion con %s: %s: %s",
                proveedor.__name__,
                type(exc).__name__,
                exc,
            )
            continue

        if lugares and country_code:
            # Open-Meteo puede devolver una ciudad homonima de otro pais
            # aunque se envie `country_code` (p. ej. "Montanita" -> Colombia).
            # Si el pais no coincide, se descarta y se prueba el siguiente
            # proveedor en lugar de dar coordenadas equivocadas al clima.
            esperado = country_code.strip().upper()
            lugares = [
                lugar
                for lugar in lugares
                if not lugar.country_code or lugar.country_code.upper() == esperado
            ]

        if lugares:
            break

    return _cache_put(clave, lugares)


def geocode_one(
    name: str,
    country_code: str | None = None,
    *,
    prefer: str = "auto",
) -> GeoPlace | None:
    """Devuelve el primer resultado o `None` si no hay ninguno."""
    resultados = geocode(name, country_code, count=1, prefer=prefer)
    return resultados[0] if resultados else None


def search_destinations(
    query: str,
    country_code: str | None = None,
    limit: int = 5,
) -> list[GeoPlace]:
    """Busca candidatos de destino para el buscador de la interfaz.

    Usa Nominatim primero porque entiende consultas como "Museo de la
    Cultura, Quito"; Open-Meteo queda como respaldo.
    """
    limite = max(1, min(limit, 10))
    return geocode(query, country_code, count=limite, prefer="nominatim")
