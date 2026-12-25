"""The sources of Water Levels, one provider per country.

A country is a `CountryProvider` and a coordinator class. The coordinator reads its own
API, says how its station appears as a device, and may add its own sensors and options by
overriding the hooks on `StationCoordinator`. Everything else (the setup steps, platforms,
entities, thresholds, stale tracking) is shared. To add a country, write its provider and
coordinator and register the provider here.
"""

from __future__ import annotations

from .const import SOURCE_EA, SOURCE_OPW, SOURCE_SEPA
from .coordinator import StationCoordinator
from .countries.canada.coordinator import CanadaProvider
from .countries.colombia.coordinator import ColombiaProvider
from .countries.czechia.coordinator import CzechiaProvider
from .countries.denmark.coordinator import DenmarkProvider
from .countries.england.coordinator import EnvironmentAgencyCoordinator
from .countries.finland.coordinator import FinlandProvider
from .countries.flanders.coordinator import FlandersProvider
from .countries.france.coordinator import FranceProvider
from .countries.germany.coordinator import GermanyProvider
from .countries.ireland.coordinator import WaterlevelCoordinator
from .countries.lithuania.coordinator import LithuaniaProvider
from .countries.lombardy.coordinator import LombardyProvider
from .countries.luxembourg.coordinator import LuxembourgProvider
from .countries.netherlands.coordinator import NetherlandsProvider
from .countries.norway.coordinator import NorwayProvider
from .countries.poland.coordinator import PolandProvider
from .countries.scotland.coordinator import SepaCoordinator
from .countries.slovenia.coordinator import SloveniaProvider
from .countries.sweden.coordinator import SwedenProvider
from .countries.switzerland.coordinator import SwitzerlandProvider
from .countries.usa.coordinator import UsaProvider
from .countries.wales.coordinator import WalesProvider
from .countries.wallonia.coordinator import WalloniaProvider
from .country import COUNTRY_PROVIDERS
from .first_countries import EnglandProvider, IrelandProvider, ScotlandProvider

# The coordinator of a station that is still its own entry, because it could not be moved
# under its country. An entry with no source is OPW (Ireland).
PROVIDERS: dict[str, type[StationCoordinator]] = {
    SOURCE_OPW: WaterlevelCoordinator,
    SOURCE_EA: EnvironmentAgencyCoordinator,
    SOURCE_SEPA: SepaCoordinator,
}

# Every country, one entry and one shared client each
COUNTRY_PROVIDERS[IrelandProvider.source] = IrelandProvider
COUNTRY_PROVIDERS[EnglandProvider.source] = EnglandProvider
COUNTRY_PROVIDERS[ScotlandProvider.source] = ScotlandProvider
COUNTRY_PROVIDERS[GermanyProvider.source] = GermanyProvider
COUNTRY_PROVIDERS[PolandProvider.source] = PolandProvider
COUNTRY_PROVIDERS[CanadaProvider.source] = CanadaProvider
COUNTRY_PROVIDERS[FranceProvider.source] = FranceProvider
COUNTRY_PROVIDERS[UsaProvider.source] = UsaProvider
COUNTRY_PROVIDERS[CzechiaProvider.source] = CzechiaProvider
COUNTRY_PROVIDERS[LuxembourgProvider.source] = LuxembourgProvider
COUNTRY_PROVIDERS[LithuaniaProvider.source] = LithuaniaProvider
COUNTRY_PROVIDERS[FinlandProvider.source] = FinlandProvider
COUNTRY_PROVIDERS[NetherlandsProvider.source] = NetherlandsProvider
COUNTRY_PROVIDERS[SwedenProvider.source] = SwedenProvider
COUNTRY_PROVIDERS[SwitzerlandProvider.source] = SwitzerlandProvider
COUNTRY_PROVIDERS[DenmarkProvider.source] = DenmarkProvider
COUNTRY_PROVIDERS[NorwayProvider.source] = NorwayProvider
COUNTRY_PROVIDERS[WalesProvider.source] = WalesProvider
COUNTRY_PROVIDERS[FlandersProvider.source] = FlandersProvider
COUNTRY_PROVIDERS[WalloniaProvider.source] = WalloniaProvider
COUNTRY_PROVIDERS[SloveniaProvider.source] = SloveniaProvider
COUNTRY_PROVIDERS[LombardyProvider.source] = LombardyProvider
COUNTRY_PROVIDERS[ColombiaProvider.source] = ColombiaProvider


def provider_for(source: str | None) -> type[StationCoordinator]:
    """The coordinator class for an entry's source.

    A country entry's source gives its stations' coordinator class, for the options.
    """
    if source in COUNTRY_PROVIDERS:
        return COUNTRY_PROVIDERS[source].coordinator_class
    return PROVIDERS.get(source or SOURCE_OPW, WaterlevelCoordinator)
