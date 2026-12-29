"""Luxembourg: how a station of the Administration de la gestion de l'eau appears."""

from __future__ import annotations

from ..const import (
    SOURCE_LU,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider


class LuxembourgCoordinator(StationCoordinator):
    """How one Luxembourg station appears."""

    source = SOURCE_LU
    manufacturer = "Administration de la gestion de l'eau"
    # Gauge readings run from about -5 m to +10 m on a station's own zero
    threshold_limits = (-50.0, 100.0)


class LuxembourgProvider(CountryProvider):
    """Luxembourg, from the AGE's levels file."""

    bounds = ((49.4, 5.7, 50.2, 6.6),)
    source = SOURCE_LU
    country_name = "Luxembourg"
    country_code = "LU"
    publisher = "Administration de la gestion de l'eau"
    attribution = "Source: Administration de la gestion de l'eau, Luxembourg (data.public.lu)."
    licence = "CC0"
    coordinator_class = LuxembourgCoordinator
