"""Endpoints del catalogo geografico.

El catalogo son las jerarquia pais > region > ciudad disponibles para
seleccionar destino. Vive en la tabla `destinations`, no en codigo, para que
se pueda ampliar sin tocar la aplicacion.
"""
from __future__ import annotations

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.auth.dependencies import CurrentUser, DbSession
from app.core.logging import get_logger
from app.database.session import session_scope
from app.models.destination import Destination
from app.tools.geo import search_destinations

logger = get_logger(__name__)

router = APIRouter()


@router.get("/countries")
def list_countries() -> list[dict[str, str]]:
    """Paises disponibles en el catalogo."""
    with session_scope() as db:
        statement = (
            select(Destination.country_code, func.min(Destination.country))
            .group_by(Destination.country_code)
            .order_by(func.min(Destination.country))
        )
        filas = db.execute(statement).all()
        return [{"code": codigo, "name": nombre} for codigo, nombre in filas]


@router.get("/regions")
def list_regions(country: str = Query(..., min_length=2, max_length=2)) -> list[str]:
    """Regiones o provincias de un pais."""
    with session_scope() as db:
        statement = (
            select(Destination.region)
            .where(
                Destination.country_code == country.upper(),
                Destination.region.is_not(None),
            )
            .distinct()
            .order_by(Destination.region)
        )
        return [fila[0] for fila in db.execute(statement).all()]


@router.get("/search")
def search(
    current_user: CurrentUser,
    q: str = Query(..., min_length=2, max_length=120),
    country_code: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=5, ge=1, le=10),
) -> list[dict[str, object]]:
    """Busca destinos por nombre contra OpenStreetMap / Open-Meteo.

    Requiere sesion: cada busqueda puede consumir cuota de Nominatim, asi que
    no se expone como endpoint publico.
    """
    logger.info("Busqueda de destino: %r (pais=%s)", q, country_code)
    return [lugar.to_dict() for lugar in search_destinations(q, country_code, limit)]


@router.get("/cities")
def list_cities(
    country: str = Query(..., min_length=2, max_length=2),
    region: str | None = Query(default=None, max_length=160),
) -> list[dict[str, object]]:
    """Ciudades de un pais, opcionalmente acotadas a una region."""
    with session_scope() as db:
        statement = select(
            Destination.city,
            Destination.lat,
            Destination.lon,
        ).where(
            Destination.country_code == country.upper(),
            Destination.city.is_not(None),
        )
        if region:
            statement = statement.where(Destination.region == region)

        statement = statement.order_by(Destination.city).distinct()

        ciudades: list[dict[str, object]] = []
        vistos: set[str] = set()
        for ciudad, lat, lon in db.execute(statement).all():
            if ciudad in vistos:
                continue
            vistos.add(ciudad)
            ciudades.append(
                {"name": ciudad, "lat": lat, "lon": lon, "country_code": country.upper()}
            )
        return ciudades
