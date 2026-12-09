"""Construccion del contexto geografico que se inyecta en el prompt.

El contexto se compone a partir del pais, la region y la ciudad que el
usuario ha seleccionado. Es lo que permite que el agente oriente sus
respuestas al destino activo.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class DestinationContext:
    """Destino activo en una conversacion."""

    country_code: str | None = None
    country: str | None = None
    region: str | None = None
    city: str | None = None

    @property
    def is_empty(self) -> bool:
        """True si no hay ningun dato geografico definido."""
        return not any((self.country_code, self.country, self.region, self.city))

    @property
    def location_label(self) -> str:
        """Etiqueta legible del destino (ciudad > region > pais)."""
        if self.city:
            partes = [self.city]
            if self.region and self.region != self.city:
                partes.append(self.region)
            if self.country:
                partes.append(self.country)
            return ", ".join(partes)
        if self.region:
            partes = [self.region]
            if self.country:
                partes.append(self.country)
            return ", ".join(partes)
        return self.country or "destino no especificado"


# Destino activo de la ejecucion actual. Las herramientas del agente no
# reciben el contexto geografico como argumento, asi que lo leen de aqui.
# Asi `buscar_documentos` filtra por el destino elegido incluso cuando el
# modelo omite los argumentos opcionales.
_ACTIVE_DESTINATION: ContextVar[DestinationContext | None] = ContextVar(
    "active_destination", default=None
)


def set_active_destination(destination: DestinationContext | None) -> None:
    """Fija el destino que veran las herramientas durante esta ejecucion."""
    _ACTIVE_DESTINATION.set(destination)


def get_active_destination() -> DestinationContext | None:
    """Destino activo de la ejecucion actual (o None)."""
    return _ACTIVE_DESTINATION.get()


def clear_active_destination() -> None:
    _ACTIVE_DESTINATION.set(None)


def build_destination_context(destination: DestinationContext | None) -> str:
    """Genera el bloque de contexto que se anade al prompt de sistema.

    Cuando no hay destino elegido, se indica explicitamente para que el
    agente pida al usuario que lo seleccione, en vez de asumir uno.
    """
    if destination is None or destination.is_empty:
        return (
            "El usuario todavia no ha seleccionado ningun destino. "
            "Pide que elija pais, region y ciudad antes de dar informacion "
            "especifica sobre un lugar. Puedes responder preguntas generales "
            "de viaje mientras tanto."
        )

    lineas = [
        "El usuario esta consultando sobre el siguiente destino:",
        f"- Destino: {destination.location_label}",
    ]

    if destination.country:
        lineas.append(f"- Pais: {destination.country}")
    if destination.country_code:
        lineas.append(f"- Codigo ISO del pais: {destination.country_code.upper()}")
    if destination.region:
        lineas.append(f"- Region / provincia / estado: {destination.region}")
    if destination.city:
        lineas.append(f"- Ciudad: {destination.city}")

    lineas.append(
        "La base de conocimientos puede no cubrir este destino con el mismo "
        "nivel de detalle. Si los documentos recuperados son de un ambito mas "
        "general (region o pais), indicalo al usuario con claridad."
    )

    return "\n".join(lineas)
