"""The sources of Water Levels, one provider per country.

A country is a `CountryProvider` and a coordinator class. The coordinator reads its own
API, says how its station appears as a device, and may add its own sensors and options by
overriding the hooks on `StationCoordinator`. Everything else (the setup steps, platforms,
entities, thresholds, stale tracking) is shared. To add a country, write its provider and
coordinator and register the provider here.
"""

from __future__ import annotations

from .age_coordinator import LuxembourgProvider
from .arpal_coordinator import LombardyProvider
from .arso_coordinator import SloveniaProvider
from .chmi_coordinator import CzechiaProvider
from .const import SOURCE_EA, SOURCE_OPW, SOURCE_SEPA
from .coordinator import StationCoordinator
from .country import COUNTRY_PROVIDERS
from .ea_coordinator import EnvironmentAgencyCoordinator
from .eccc_coordinator import CanadaProvider
from .existenz_coordinator import SwitzerlandProvider
from .first_countries import EnglandProvider, IrelandProvider, ScotlandProvider
from .hubeau_coordinator import FranceProvider
from .ideam_coordinator import ColombiaProvider
from .imgw_coordinator import PolandProvider
from .lhmt_coordinator import LithuaniaProvider
from .nrw_coordinator import WalesProvider
from .nve_coordinator import NorwayProvider
from .opw_coordinator import WaterlevelCoordinator
from .pegelonline_coordinator import GermanyProvider
from .rws_coordinator import NetherlandsProvider
from .sepa_coordinator import SepaCoordinator
from .smhi_coordinator import SwedenProvider
from .spw_coordinator import WalloniaProvider
from .syke_coordinator import FinlandProvider
from .usgs_coordinator import UsaProvider
from .vandah_coordinator import DenmarkProvider
from .waterinfo_coordinator import FlandersProvider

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
