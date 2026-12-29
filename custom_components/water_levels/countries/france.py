"""France: how a station of Hub'Eau appears. The service reads it."""

from __future__ import annotations

from ..const import (
    SOURCE_FR,
)
from ..coordinator import StationCoordinator
from ..country import CountryProvider


class FranceCoordinator(StationCoordinator):
    """How one French station appears."""

    source = SOURCE_FR
    manufacturer = "Hub'Eau (Eaufrance)"
    # Levels are on each station's own zero, which can be large
    threshold_limits = (-50.0, 1000.0)


class FranceProvider(CountryProvider):
    """France, from Hub'Eau."""

    source = SOURCE_FR
    country_name = "France"
    country_code = "FR"
    publisher = "Hub'Eau (Eaufrance)"
    attribution = (
        "Source: Hub'Eau, Eaufrance and the Service central d'hydrométéorologie Vigicrues."
    )
    licence = "Licence Ouverte 2.0"
    bounds = (
        (41.1, -5.2, 51.4, 10.0),
        # The Antilles, Guiana, Réunion and Mayotte
        (14.0, -62.3, 16.8, -60.4),
        (1.8, -55.0, 6.0, -51.4),
        (-21.9, 54.7, -20.4, 56.2),
        (-13.5, 44.6, -12.2, 45.7),
    )
    coordinator_class = FranceCoordinator
