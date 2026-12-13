"""The sources of Water Levels, one provider per country.

A provider is a coordinator class. It reads its own API, says how its station appears as a
device, and may add its own sensors and options by overriding the hooks on
`StationCoordinator`. Everything else (platforms, entities, thresholds, stale tracking) is
shared. To add a country, subclass `StationCoordinator`, add its source key here and give
it config flow steps.
"""

from __future__ import annotations

from .age_coordinator import LuxembourgProvider
from .chmi_coordinator import CzechiaProvider
from .const import (
    SOURCE_EA,
    SOURCE_ECCC,
    SOURCE_IMGW,
    SOURCE_OPW,
    SOURCE_PEGELONLINE,
    SOURCE_SEPA,
)
from .coordinator import StationCoordinator, WaterlevelCoordinator
from .country import COUNTRY_PROVIDERS
from .ea_coordinator import EnvironmentAgencyCoordinator
from .eccc_coordinator import EcccCoordinator
from .hubeau_coordinator import FranceProvider
from .imgw_coordinator import ImgwCoordinator
from .pegelonline_coordinator import PegelonlineCoordinator
from .sepa_coordinator import SepaCoordinator
from .usgs_coordinator import UsaProvider

# An entry with no source is OPW (Ireland), as every entry made before other countries was
PROVIDERS: dict[str, type[StationCoordinator]] = {
    SOURCE_OPW: WaterlevelCoordinator,
    SOURCE_EA: EnvironmentAgencyCoordinator,
    SOURCE_SEPA: SepaCoordinator,
    SOURCE_PEGELONLINE: PegelonlineCoordinator,
    SOURCE_IMGW: ImgwCoordinator,
    SOURCE_ECCC: EcccCoordinator,
}

# The countries that have a country entry, one shared client each
COUNTRY_PROVIDERS[FranceProvider.source] = FranceProvider
COUNTRY_PROVIDERS[UsaProvider.source] = UsaProvider
COUNTRY_PROVIDERS[CzechiaProvider.source] = CzechiaProvider
COUNTRY_PROVIDERS[LuxembourgProvider.source] = LuxembourgProvider


def provider_for(source: str | None) -> type[StationCoordinator]:
    """The coordinator class for an entry's source.

    A country entry's source gives its stations' coordinator class, for the options.
    """
    if source in COUNTRY_PROVIDERS:
        return COUNTRY_PROVIDERS[source].coordinator_class
    return PROVIDERS.get(source or SOURCE_OPW, WaterlevelCoordinator)
