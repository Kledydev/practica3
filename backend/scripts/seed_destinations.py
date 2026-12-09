"""Carga el catalogo geografico de destinos.

Las coordenadas se obtienen de la API de geocodificacion de Open-Meteo, asi
que no son inventadas: son las que devuelve el servicio real.

Uso:  python scripts/seed_destinations.py
Es idempotente: se puede ejecutar varias veces sin duplicar filas.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.database.session import SessionLocal, session_scope  # noqa: E402
from app.models.destination import Destination  # noqa: E402
from app.tools.geo import geocode  # noqa: E402

setup_logging()
logger = get_logger(__name__)

# Catalogo base: paises con sus regiones y ciudades principales.
# Se amplia en las fases siguientes con la carga de documentos, que anade
# las ciudades que aparecen en la base de conocimientos.
CATALOGO: dict[str, dict[str, list[str]]] = {
    "EC": {
        "Ecuador": [
            "Portoviejo",
            "Manta",
            "Bahia de Carquez",
            "Guayaquil",
            "Cuenca",
            "Quito",
            "Banos de Agua Santa",
            "Otavalo",
            "Loja",
            "Puerto Lopez",
            "Santa Elena",
            "Atacames",
            "Tena",
            "Canoa",
            "Pedernales",
        ]
    },
    "ES": {
        "Espana": [
            "Madrid",
            "Barcelona",
            "Sevilla",
            "Granada",
            "Valencia",
            "Toledo",
            "Santiago de Compostela",
            "Palma",
            "Málaga",
            "Bilbao",
            "San Sebastian",
            "Cordoba",
        ]
    },
    "FR": {
        "Francia": [
            "Paris",
            "Lyon",
            "Marseille",
            "Niza",
            "Bordeaux",
            "Strasbourg",
            "Montpellier",
            "Toulouse",
        ]
    },
    "IT": {
        "Italia": [
            "Roma",
            "Florencia",
            "Venecia",
            "Milan",
            "Napoles",
            "Turin",
            "Bologna",
            "Verona",
        ]
    },
    "MX": {
        "Mexico": [
            "Ciudad de Mexico",
            "Cancun",
            "Guadalajara",
            "Oaxaca",
            "Tulum",
            "Mérida",
            "San Miguel de Allende",
            "Puebla",
        ]
    },
    "AR": {
        "Argentina": [
            "Buenos Aires",
            "Córdoba",
            "Mendoza",
            "Bariloche",
            "Salta",
            "Ushuaia",
            "Mar del Plata",
        ]
    },
    "PE": {
        "Peru": [
            "Lima",
            "Cusco",
            "Arequipa",
            "Puno",
            "Iquitos",
            "Machu Picchu",
            "Huaraz",
        ]
    },
    "CO": {
        "Colombia": [
            "Bogota",
            "Medellin",
            "Cartagena",
            "Cali",
            "Santa Marta",
            "Pereira",
            "Guatape",
        ]
    },
    "US": {
        "Estados Unidos": [
            "Nueva York",
            "Los Angeles",
            "Chicago",
            "San Francisco",
            "Miami",
            "Boston",
            "Washington",
            "Orlando",
            "Las Vegas",
            "Seattle",
        ]
    },
    "JP": {
        "Japon": [
            "Tokio",
            "Kyoto",
            "Osaka",
            "Hiroshima",
            "Nara",
            "Sapporo",
            "Fukuoka",
        ]
    },
}


def sembrar() -> int:
    """Inserta el catalogo en la base de datos. Devuelve el numero de filas."""
    total = 0
    nuevas = 0

    with session_scope() as db:
        for codigo, paises in CATALOGO.items():
            for nombre_pais, ciudades in paises.items():
                # Region por defecto: el nombre del pais. Las regiones
                # especificas se anaden mas adelante con el catalogo real.
                for ciudad in ciudades:
                    existente = db.execute(
                        select(Destination).where(
                            Destination.country_code == codigo,
                            Destination.city == ciudad,
                        )
                    ).scalar_one_or_none()

                    if existente is not None:
                        total += 1
                        continue

                    lugar = geocode(ciudad, codigo, count=1)
                    coordenadas = (lugar[0].latitude, lugar[0].longitude) if lugar else (None, None)

                    db.add(
                        Destination(
                            country_code=codigo,
                            country=nombre_pais,
                            region=None,
                            city=ciudad,
                            lat=coordenadas[0],
                            lon=coordenadas[1],
                            source="catalogo",
                        )
                    )
                    nuevas += 1
                    total += 1

    logger.info("Catalogo procesado: %d lugares (%d nuevos)", total, nuevas)
    return nuevas


def resumen() -> None:
    """Muestra un resumen de lo cargado."""
    with SessionLocal() as db:
        paises = db.execute(
            select(Destination.country_code, Destination.country, Destination.city)
        ).all()
        por_pais: dict[str, int] = {}
        con_coordenadas = 0
        for codigo, _, ciudad in paises:
            por_pais[codigo] = por_pais.get(codigo, 0) + 1
        con_coordenadas = sum(
            1 for d in db.execute(select(Destination.lat, Destination.lon)).all()
            if d[0] is not None and d[1] is not None
        )

        print(f"Lugares en el catalogo: {len(paises)}")
        print(f"Con coordenadas: {con_coordenadas}")
        print("Por pais:")
        for codigo, total in sorted(por_pais.items()):
            print(f"  {codigo}: {total}")


if __name__ == "__main__":
    sembrar()
    resumen()
